"""Unit, causality, dynamic-stop, and full-balance compounding tests for Phase 18 winner."""
from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.calendar.exchange_calendar import IST
from app.market_data.models import OHLCVBar
from emabb_10m_b16_fullbal_r2k_sl13_trl10_20_v1 import (
    PRODUCTION_ENABLED,
    STRATEGY_ID,
    EMABBTrailConfig,
    calc_full_balance_lots,
    generate_signals,
    update_dynamic_stop,
)


def _synth_10m(n: int = 40) -> list[OHLCVBar]:
    base = datetime(2026, 12, 10, 9, 24, tzinfo=IST)
    bars: list[OHLCVBar] = []
    px = 25900.0
    for i in range(n):
        dt = base + timedelta(minutes=10 * i)
        d = 28.0 if (i % 10 < 6) else -25.0
        o, c = px, px + d
        ts_utc = dt.astimezone(timezone.utc)
        bars.append(OHLCVBar(
            time=int(ts_utc.timestamp()),
            timestamp=ts_utc,
            open=Decimal(f"{o:.2f}"),
            high=Decimal(f"{max(o, c) + 6:.2f}"),
            low=Decimal(f"{min(o, c) - 6:.2f}"),
            close=Decimal(f"{c:.2f}"),
            volume=Decimal("0"),
            exchange="NSE",
            token="99926000",
        ))
        px = c
    return bars


def test_metadata_stays_research_only() -> None:
    assert STRATEGY_ID == "EMABB_10M_B16_FULLBAL_R2K_SL13_LCK18_08_TRL10_20_V1"
    assert PRODUCTION_ENABLED is False


def test_signals_strictly_causal() -> None:
    bars = _synth_10m(40)
    cut_ts = bars[26].time
    perturbed = list(bars)
    for i in range(27, len(perturbed)):
        b = perturbed[i]
        perturbed[i] = OHLCVBar(time=b.time, timestamp=b.timestamp, open=b.open + 900, high=b.high + 1000, low=b.low + 800, close=b.close + 950, volume=b.volume, exchange=b.exchange, token=b.token)
    assert {t: v for t, v in generate_signals(bars).items() if t <= cut_ts} == {t: v for t, v in generate_signals(perturbed).items() if t <= cut_ts}


def test_lock_and_trailing_stop_ratchet_up_only() -> None:
    cfg = EMABBTrailConfig()
    # +18% triggers +8% lock (216)
    s1, d1 = update_dynamic_stop(Decimal("200"), Decimal("236"), Decimal("174"), False, cfg)
    assert s1 == Decimal("216.00") and d1 is True
    # +50% (300) triggers 10% trail -> 270
    s2, d2 = update_dynamic_stop(Decimal("200"), Decimal("300"), s1, d1, cfg)
    assert s2 == Decimal("270.00") and d2 is True
    # Pullback to 280 never lowers stop below 270
    s3, _ = update_dynamic_stop(Decimal("200"), Decimal("280"), s2, d2, cfg)
    assert s3 == Decimal("270.00")


def test_full_balance_compounding_safety() -> None:
    cfg = EMABBTrailConfig()
    # Growth above ₹30K is used (4 lots @ ₹200*65 = ₹52,000 <= ₹53,000 avail)
    l_up, chg = calc_full_balance_lots(Decimal("200"), 65, "NFO", Decimal("55000"), cfg)
    assert l_up == 4 and Decimal(4 * 65 * 200) + chg <= Decimal("53000")
    # Loss below ₹30K immediately reduces sizing (₹27K -> 1 lot)
    l_dn, _ = calc_full_balance_lots(Decimal("200"), 65, "NFO", Decimal("27000"), cfg)
    assert l_dn == 1
    # Unaffordable -> 0 lots (no borrowing)
    l_zero, _ = calc_full_balance_lots(Decimal("250"), 65, "NFO", Decimal("14000"), cfg)
    assert l_zero == 0
