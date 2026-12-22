from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from app.calendar.exchange_calendar import IST, ExchangeCalendar
from app.market_data.models import OHLCVBar, OptionContract
from app.replay.diagnostics import excursions
from app.replay.metrics import summarize, walk_forward_windows
from scripts.sensitivity import SLIPPAGE_GRID_BPS, run_cost_grid


def test_summarize_metrics_empty_and_mixed():
    empty = summarize([])
    assert empty.trades == 0
    assert empty.profit_factor is None
    assert empty.expectancy is None
    assert empty.max_drawdown == Decimal("0")

    s = summarize([Decimal("500.00"), Decimal("-200.00"), Decimal("300.00")])
    assert s.trades == 3
    assert s.net_pnl == Decimal("600.00")
    assert s.profit_factor == Decimal("4.00")
    assert s.expectancy == Decimal("200.00")
    assert s.max_drawdown == Decimal("-200.00")
    assert s.avg_win == Decimal("400.00")
    assert s.avg_loss == Decimal("-200.00")


def test_walk_forward_windows_produces_non_overlapping_test_slices():
    days = [f"2026-12-{d:02d}" for d in range(1, 21)]
    wins = list(walk_forward_windows(days, window=5))
    assert len(wins) >= 2
    seen_test: set[str] = set()
    for hist, test in wins:
        assert len(test) == 5
        assert set(hist).isdisjoint(set(test))
        assert seen_test.isdisjoint(set(test))
        seen_test.update(test)


def test_excursions_mae_mfe_for_long_option():
    ts = datetime(2026, 12, 21, 4, 0, tzinfo=timezone.utc)
    bars = [
        OHLCVBar(int(ts.timestamp()), ts, Decimal("100"), Decimal("115"), Decimal("92"), Decimal("110"), Decimal("10")),
        OHLCVBar(int(ts.timestamp()) + 60, ts, Decimal("110"), Decimal("125"), Decimal("95"), Decimal("120"), Decimal("10")),
    ]
    mae, mfe = excursions(Decimal("100.00"), bars)
    assert mae == Decimal("-8.00")
    assert mfe == Decimal("25.00")
    assert excursions(Decimal("100.00"), []) == (Decimal("0"), Decimal("0"))


def test_cost_grid_returns_all_slippage_levels():
    cal = ExchangeCalendar()
    day = date(2026, 12, 18)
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
    grid = run_cost_grid(
        calendar=cal,
        bars=underlying,
        contracts=contracts,
        option_bars={"tok-1": flat_bars},
        trading_date=day,
    )
    assert list(grid.keys()) == list(SLIPPAGE_GRID_BPS)
    for bps in SLIPPAGE_GRID_BPS:
        assert grid[bps].net_pnl == Decimal("0.00")
