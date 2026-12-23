"""Automated tests for independent NIFTY & SENSEX Quant Brains and shared capital lock."""
from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from app.calendar.exchange_calendar import IST
from app.market_data.models import OHLCVBar

from brains import (
    NIFTY_DEFAULT_CONFIG,
    PRODUCTION_ENABLED,
    REAL_TRADING_ENABLED,
    SENSEX_DEFAULT_CONFIG,
    CapitalManager,
    NiftyQuantBrain,
    SensexQuantBrain,
)


def _synth_10m(n: int = 36, base_px: float = 25900.0) -> list[OHLCVBar]:
    base = datetime(2026, 12, 16, 9, 24, tzinfo=IST)
    bars: list[OHLCVBar] = []
    px = base_px
    for i in range(n):
        dt = base + timedelta(minutes=10 * i)
        d = 35.0 if (i % 10 < 6) else -28.0
        o, c = px, px + d
        ts_utc = dt.astimezone(UTC)
        bars.append(OHLCVBar(
            time=int(ts_utc.timestamp()),
            timestamp=ts_utc,
            open=Decimal(f"{o:.2f}"),
            high=Decimal(f"{max(o, c) + 8:.2f}"),
            low=Decimal(f"{min(o, c) - 8:.2f}"),
            close=Decimal(f"{c:.2f}"),
            volume=Decimal(0),
            exchange="NSE",
            token="99926000",
        ))
        px = c
    return bars


def test_safety_flags_and_market_isolation() -> None:
    assert PRODUCTION_ENABLED is False
    assert REAL_TRADING_ENABLED is False
    with pytest.raises(ValueError):
        NiftyQuantBrain(SENSEX_DEFAULT_CONFIG)
    with pytest.raises(ValueError):
        SensexQuantBrain(NIFTY_DEFAULT_CONFIG)


def test_shared_capital_lock_prevents_double_allocation() -> None:
    cap = CapitalManager(starting_capital=Decimal("30000.00"))
    nb = NiftyQuantBrain()
    sb = SensexQuantBrain()

    d_n = nb.decide("BUY", "NIFTY29DEC2625800CE", Decimal("200.00"), cap)
    assert d_n.action == "BUY_CE" and d_n.lots == 2
    assert cap.lock.try_acquire("NIFTY", d_n.instrument)

    # SENSEX MUST return NO_TRADE while NIFTY holds the shared capital lock!
    d_s = sb.decide("SELL", "SENSEX26D2484100PE", Decimal("400.00"), cap)
    assert d_s.action == "NO_TRADE" and d_s.reason == "CAPITAL_LOCKED_BY_OTHER_POSITION"

    cap.lock.release("NIFTY")
    d_s2 = sb.decide("SELL", "SENSEX26D2484100PE", Decimal("400.00"), cap)
    assert d_s2.action == "BUY_PE" and d_s2.lots == 3


def test_no_trade_and_no_negative_balance() -> None:
    cap = CapitalManager(starting_capital=Decimal("10000.00"))
    nb = NiftyQuantBrain()
    d = nb.decide("BUY", "NIFTY29DEC2625800CE", Decimal("200.00"), cap)
    assert d.action == "NO_TRADE" and d.reason == "INSUFFICIENT_CAPITAL"
    with pytest.raises(ValueError):
        cap.apply_realized_pnl(Decimal("-15000.00"))


def test_nifty_and_sensex_signals_strictly_causal() -> None:
    bars = _synth_10m(36)
    cut_ts = bars[22].time
    pert = list(bars)
    for i in range(23, len(pert)):
        b = pert[i]
        pert[i] = OHLCVBar(time=b.time, timestamp=b.timestamp, open=b.open + 900, high=b.high + 1000, low=b.low + 800, close=b.close + 950, volume=b.volume, exchange=b.exchange, token=b.token)
    nb = NiftyQuantBrain()
    sb = SensexQuantBrain()
    assert {t: v for t, v in nb.generate_signals(bars).items() if t <= cut_ts} == {t: v for t, v in nb.generate_signals(pert).items() if t <= cut_ts}
    assert {t: v for t, v in sb.generate_signals(bars).items() if t <= cut_ts} == {t: v for t, v in sb.generate_signals(pert).items() if t <= cut_ts}
