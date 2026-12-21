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
