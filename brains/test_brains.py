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
    assert APEX_NOVA_NIFTY_V1_CONFIG.orb_minutes == 10
    assert APEX_NOVA_NIFTY_V1_CONFIG.mtf_ema_fast == 9
    assert APEX_NOVA_NIFTY_V1_CONFIG.mtf_ema_slow == 21
    assert APEX_NOVA_NIFTY_V1_CONFIG.strike_offset == 0
    assert APEX_NOVA_NIFTY_V1_CONFIG.sl_pct == Decimal("0.12")
    assert APEX_NOVA_NIFTY_V1_CONFIG.tp_pct == Decimal("0.35")
    assert APEX_NOVA_NIFTY_V1_CONFIG.lock_activate_pct is None
    assert APEX_NOVA_NIFTY_V1_CONFIG.reserve_pct == Decimal("0.00")
    assert APEX_NOVA_NIFTY_V1_CONFIG.trail_activate_pct == Decimal("0.16")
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


def test_orb_15m_covers_full_opening_range() -> None:
    """On end-stamped 10m bars (09:24, 09:34, 09:44), 15m ORB must include both 09:24 and 09:34."""
    base = datetime(2026, 12, 16, 9, 24, tzinfo=IST)
    bars_10m = []
    # 09:24: range 25000..25100, close 25050
    # 09:34: high 25150 (must be included in 15m ORB, NOT trigger BUY breakout!)
    # 09:44: close 25200 (first bar allowed to break out above 25150)
    specs = [(25050, 25100, 25000, 25050), (25050, 25150, 25040, 25120), (25120, 25220, 25110, 25200)]
    for i, (o, h, lo, c) in enumerate(specs):
        ts_utc = (base + timedelta(minutes=10 * i)).astimezone(UTC)
        bars_10m.append(OHLCVBar(
            time=int(ts_utc.timestamp()), timestamp=ts_utc,
            open=Decimal(o), high=Decimal(h), low=Decimal(lo), close=Decimal(c),
            volume=Decimal(0), exchange="NSE", token="99926000",
        ))
    sigs = NiftyQuantBrain(BrainConfig("TEST_ORB15", "NIFTY", "NFO", 65, 10, orb_minutes=15)).generate_signals(bars_10m, [])
    assert bars_10m[0].time not in sigs
    assert bars_10m[1].time not in sigs  # 09:34 (09:25-09:34) is inside 15m ORB
    assert sigs.get(bars_10m[2].time) == ("BUY", Decimal("25200"))


def test_capital_reserve_and_profit_lock_and_contract_selection() -> None:
    """Verify optional reserve + sell-charge buffer, active profit-lock before trail, and expiry-agnostic contract selection."""
    import sys
    sys.path.insert(0, str(ROOT / "close-brains"))
    from app.market_data.models import OptionContract
    import nifty_mtf_orb_eb_o1_sl12_a15_d6 as cb

    # 1. Explicit 5% reserve prevents 100% allocation and accounts for sell-side charges
    cap = CapitalManager(starting_capital=Decimal("30000.00"), reserve_pct=Decimal("0.05"))
    assert cap.available_capital() == Decimal("28500.00")
    # 1 lot @ 450 = 29250 > 28500 -> must NOT allocate even though 29250 < 30000
    lots, _ = cap.calculate_whole_lots(Decimal("450.00"), 65, "NFO")
    assert lots == 0

    # 2. Default 0% reserve still includes sell-side charges in lot sizing
    cap0 = CapitalManager(starting_capital=Decimal("30000.00"))
    assert cap0.available_capital() == Decimal("30000.00")
    lots0, _ = cap0.calculate_whole_lots(Decimal("461.50"), 65, "NFO")  # 29997.50 + buy/sell charges > 30000
    assert lots0 == 0

    # 2. Profit-lock activates at +10% (locks +5%) BEFORE trailing activates at +14%
    cfg = cb.CloseBrainConfig(
        lock_activate_pct=Decimal("0.10"), lock_gain_pct=Decimal("0.05"),
        trail_activate_pct=Decimal("0.14"), trail_pct=Decimal("0.05"),
    )
    sl, locked, rsn = cb.update_stop(Decimal("100.00"), Decimal("110.00"), Decimal("88.00"), False, cfg)
    assert sl == Decimal("105.00") and locked is True and rsn == "PROFIT_LOCK_SL"
    sl2, locked2, rsn2 = cb.update_stop(Decimal("100.00"), Decimal("115.00"), sl, locked, cfg)
    assert sl2 == Decimal("109.25") and locked2 is True and rsn2 == "TRAILING_SL"

    # 3. Contract selection works without hardcoded 29DEC26 and skips ATM with missing token
    c_no_data = OptionContract(token="111", symbol="NIFTY26JAN2725000CE", exchange="NFO", underlying="NIFTY", expiry_raw="26JAN2027", expiry_date="2027-01-26", strike=Decimal("25000"), option_type="CE", lot_size=65)
    c_ok = OptionContract(token="222", symbol="NIFTY26JAN2725050CE", exchange="NFO", underlying="NIFTY", expiry_raw="26JAN2027", expiry_date="2027-01-26", strike=Decimal("25050"), option_type="CE", lot_size=65)
    picked = cb.select_contract([c_no_data, c_ok], "CE", Decimal("25000"), "2027-01-10", {"222"}, cb.CloseBrainConfig(strike_offset=0))
    assert picked is not None and picked.token == "222"


def test_sensex_brain_reexport() -> None:
    """Ensure SensexQuantBrain is importable from brains without touching SENSEX strategy logic."""
    from brains import SENSEX_DEFAULT_CONFIG, SensexQuantBrain
    assert SensexQuantBrain is not None
    assert SENSEX_DEFAULT_CONFIG.market == "SENSEX"
    assert SENSEX_DEFAULT_CONFIG.production_enabled is False
    assert SENSEX_DEFAULT_CONFIG.real_trading_enabled is False
