"""Automated tests for APEX_NOVA_NIFTY_V1 (final NIFTY brain)."""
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
    APEX_NOVA_NIFTY_V1_CONFIG,
    PRODUCTION_ENABLED,
    REAL_TRADING_ENABLED,
    STRATEGY_NAME,
    BrainConfig,
    CapitalManager,
    NiftyQuantBrain,
)


def _synth_bars(n: int = 36, step_m: int = 10, base_px: float = 25900.0) -> list[OHLCVBar]:
    base = datetime(2026, 12, 16, 9, 24, tzinfo=IST)
    bars: list[OHLCVBar] = []
    px = base_px
    for i in range(n):
        dt = base + timedelta(minutes=step_m * i)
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


def test_safety_and_apex_nova_params() -> None:
    assert STRATEGY_NAME == "APEX_NOVA_NIFTY_V1"
    assert PRODUCTION_ENABLED is False
    assert REAL_TRADING_ENABLED is False
    assert APEX_NOVA_NIFTY_V1_CONFIG.brain_id == "APEX_NOVA_NIFTY_V1"
    assert APEX_NOVA_NIFTY_V1_CONFIG.mtf_ema_fast == 8
    assert APEX_NOVA_NIFTY_V1_CONFIG.mtf_ema_slow == 21
    assert APEX_NOVA_NIFTY_V1_CONFIG.strike_offset == 0
    assert APEX_NOVA_NIFTY_V1_CONFIG.sl_pct == Decimal("0.12")
    assert APEX_NOVA_NIFTY_V1_CONFIG.tp_pct == Decimal("0.35")
    assert APEX_NOVA_NIFTY_V1_CONFIG.trail_activate_pct == Decimal("0.14")
    assert APEX_NOVA_NIFTY_V1_CONFIG.trail_pct == Decimal("0.05")
    with pytest.raises(ValueError):
        NiftyQuantBrain(BrainConfig("BAD", "SENSEX", "BFO", 20, 10))


def test_decision_and_no_negative_balance() -> None:
    cap = CapitalManager(starting_capital=Decimal("30000.00"))
    nb = NiftyQuantBrain()
    d = nb.decide("BUY", "NIFTY29DEC2625800CE", Decimal("200.00"), cap)
    assert d.action == "BUY_CE" and d.lots == 2 and d.target == Decimal("270.00")
    assert cap.lock.try_acquire("NIFTY", d.instrument)
    d_locked = nb.decide("SELL", "NIFTY29DEC2625800PE", Decimal("200.00"), cap)
    assert d_locked.action == "NO_TRADE" and d_locked.reason == "CAPITAL_LOCKED_BY_OTHER_POSITION"
    with pytest.raises(ValueError):
        cap.apply_realized_pnl(Decimal("-35000.00"))


def test_apex_nova_signals_strictly_causal() -> None:
    b10 = _synth_bars(36, 10)
    b15 = _synth_bars(24, 15)
    cut_ts = b10[22].time
    p10 = [
        OHLCVBar(time=b.time, timestamp=b.timestamp, open=b.open + 900, high=b.high + 1000, low=b.low + 800, close=b.close + 950, volume=b.volume, exchange=b.exchange, token=b.token)
        if b.time > cut_ts else b
        for b in b10
    ]
    p15 = [
        OHLCVBar(time=b.time, timestamp=b.timestamp, open=b.open + 900, high=b.high + 1000, low=b.low + 800, close=b.close + 950, volume=b.volume, exchange=b.exchange, token=b.token)
        if b.time > cut_ts else b
        for b in b15
    ]
    nb = NiftyQuantBrain()
    assert {t: v for t, v in nb.generate_signals(b10, b15).items() if t <= cut_ts} == {
        t: v for t, v in nb.generate_signals(p10, p15).items() if t <= cut_ts
    }
