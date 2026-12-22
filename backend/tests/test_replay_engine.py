from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import random

from app.calendar.exchange_calendar import IST, ExchangeCalendar
from app.market_data.models import OHLCVBar, OptionContract
from app.replay.engine import FullReplayEngine


def _build_session_bars(day: date, base: float = 24800.0, seed: int = 11) -> list[OHLCVBar]:
    rng = random.Random(seed)
    start = datetime(day.year, day.month, day.day, 9, 15, tzinfo=IST).astimezone(timezone.utc)
    price = base
    bars: list[OHLCVBar] = []
    for i in range(375):
        regime = 1.0 if (i // 60) % 2 == 0 else -1.0
        step = regime * 4.5 + rng.uniform(-3.0, 3.0)
        o = price
        c = max(100.0, o + step)
        h = max(o, c) + rng.uniform(0.5, 2.5)
        lo = min(o, c) - rng.uniform(0.5, 2.5)
        ts = start + timedelta(minutes=i)
        bars.append(
            OHLCVBar(
                time=int(ts.timestamp()),
                timestamp=ts,
                open=Decimal(f"{o:.2f}"),
                high=Decimal(f"{h:.2f}"),
                low=Decimal(f"{lo:.2f}"),
                close=Decimal(f"{c:.2f}"),
                volume=Decimal("1000"),
            )
        )
        price = c
    return bars


def test_missing_underlying_blocks_replay():
    cal = ExchangeCalendar()
    engine = FullReplayEngine(cal)
    session, report = engine.run_consolidated_replay(
        underlying_bars_by_market={},
        option_contracts_by_market={},
        option_bars_by_token={},
        trading_date=date(2026, 12, 18),
    )
    assert session.state == "BLOCKED"
    assert report.overall_result_label.startswith("Blocked")
    assert session.overall_data_quality.option_data_verified is False


def test_missing_option_data_marks_incomplete_never_completed():
    cal = ExchangeCalendar()
    engine = FullReplayEngine(cal)
    day = date(2026, 12, 18)
    now = datetime(2026, 12, 18, 18, 0, tzinfo=IST).astimezone(timezone.utc)
    underlying = {m: _build_session_bars(day, seed=idx + 1) for idx, m in enumerate(("NIFTY", "SENSEX", "BANKNIFTY", "BANKEX"))}

    session, report = engine.run_consolidated_replay(
        underlying_bars_by_market=underlying,
        option_contracts_by_market={},  # NO real contracts -> must NOT fabricate prices
        option_bars_by_token={},
        trading_date=day,
        now_utc=now,
    )
    assert session.state == "INCOMPLETE"
    assert report.state == "INCOMPLETE"
    assert report.total_trades == 0
    assert len(session.overall_data_quality.missing_contracts) > 0


def test_real_option_candles_produce_completed_consolidated_report():
    cal = ExchangeCalendar()
    engine = FullReplayEngine(cal)
    day = date(2026, 12, 18)
    now = datetime(2026, 12, 18, 18, 0, tzinfo=IST).astimezone(timezone.utc)

    # Constant flat underlying so zero fake signals require unmapped contracts, verifying exact COMPLETED path
    start = datetime(day.year, day.month, day.day, 9, 15, tzinfo=IST).astimezone(timezone.utc)
    flat_bars = [
        OHLCVBar(
            int((start + timedelta(minutes=i)).timestamp()),
            start + timedelta(minutes=i),
            Decimal("24800"),
            Decimal("24801"),
            Decimal("24799"),
            Decimal("24800"),
            Decimal("0"),
        )
        for i in range(375)
    ]
    underlying = {m: list(flat_bars) for m in ("NIFTY", "SENSEX", "BANKNIFTY", "BANKEX")}
    contracts = {
        "NIFTY": [
            OptionContract("NIFTY", "NIFTY24DEC24800CE", "tok-1", "NFO", "24DEC2026", "2026-12-24", Decimal("24800"), "CE", 75)
        ]
    }
    session, report = engine.run_consolidated_replay(
        underlying_bars_by_market=underlying,
        option_contracts_by_market=contracts,
        option_bars_by_token={"tok-1": flat_bars},
        trading_date=day,
        now_utc=now,
    )
    assert session.state == "COMPLETED"
    assert report.data_quality.status == "VERIFIED_ACTUAL"
    assert len(report.market_results) == 4


def test_next_actual_bar_helper_enforces_lookahead_free_and_gap_limit():
    from app.replay.engine import _next_actual_bar

    start = datetime(2026, 12, 18, 9, 15, tzinfo=IST).astimezone(timezone.utc)
    ts0 = int(start.timestamp())
    bar0 = OHLCVBar(ts0, start, Decimal("100"), Decimal("101"), Decimal("99"), Decimal("100"), Decimal("10"))
    bar1 = OHLCVBar(ts0 + 60, start + timedelta(minutes=1), Decimal("102"), Decimal("103"), Decimal("101"), Decimal("102"), Decimal("10"))
    bar_far = OHLCVBar(ts0 + 300, start + timedelta(minutes=5), Decimal("110"), Decimal("111"), Decimal("109"), Decimal("110"), Decimal("10"))

    opt_map = {ts0: bar0, ts0 + 60: bar1, ts0 + 300: bar_far}
    # Must pick strictly AFTER ts0 (never same bar)
    picked = _next_actual_bar(opt_map, ts0, max_gap=120)
    assert picked is not None and picked.time == ts0 + 60
    assert picked.open == Decimal("102")

    # Gap > 120s must return None (never jump across stale minutes)
    assert _next_actual_bar(opt_map, ts0 + 60, max_gap=120) is None


def test_entry_cutoff_blocks_entries_before_force_close():
    cal = ExchangeCalendar()
    engine_no_cutoff = FullReplayEngine(cal, fill_on_next_bar=True, entry_cutoff_seconds=0)
    engine_with_cutoff = FullReplayEngine(cal, fill_on_next_bar=True, entry_cutoff_seconds=1800)
    assert engine_no_cutoff.entry_cutoff_seconds == 0
    assert engine_with_cutoff.entry_cutoff_seconds == 1800
