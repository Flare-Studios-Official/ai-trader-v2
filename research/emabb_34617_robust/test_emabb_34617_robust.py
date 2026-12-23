"""Unit, causality, profit-lock, and sizing tests for EMABB_10M_RC_RES2K_SL15_LCK18_08_TP40_V1."""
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
from emabb_10m_rc_res2k_lck18_08_tp40_v1 import (
    PRODUCTION_ENABLED,
    STRATEGY_ID,
    EMABBImprovedConfig,
    calculate_realized_compound_lots,
    generate_ema_bb_signals,
    updated_stop_with_profit_lock,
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
    assert STRATEGY_ID == "EMABB_10M_RC_RES2K_SL15_LCK18_08_TP40_V1"
    assert PRODUCTION_ENABLED is False
    cfg = EMABBImprovedConfig()
    assert cfg.profit_lock_activate_pct == Decimal("0.18")
    assert cfg.profit_lock_gain_pct == Decimal("0.08")
    assert cfg.take_profit_pct == Decimal("0.40")


def test_ema_bb_signals_strictly_causal() -> None:
    bars = _synth_10m(40)
    cut_ts = bars[26].time
    perturbed = list(bars)
    for i in range(27, len(perturbed)):
        b = perturbed[i]
        perturbed[i] = OHLCVBar(
            time=b.time,
            timestamp=b.timestamp,
            open=b.open + Decimal("1000"),
            high=b.high + Decimal("1100"),
            low=b.low + Decimal("900"),
            close=b.close + Decimal("1050"),
            volume=b.volume,
            exchange=b.exchange,
            token=b.token,
        )
    s1 = {t: v for t, v in generate_ema_bb_signals(bars).items() if t <= cut_ts}
    s2 = {t: v for t, v in generate_ema_bb_signals(perturbed).items() if t <= cut_ts}
    assert s1 == s2


def test_profit_lock_ratchets_up_only() -> None:
    cfg = EMABBImprovedConfig()
    # Below +18% -> unchanged
    stop, done = updated_stop_with_profit_lock(Decimal("200"), Decimal("235"), Decimal("170"), False, cfg)
    assert stop == Decimal("170") and done is False
    # At +18% (236) -> locks at +8% (216)
    stop2, done2 = updated_stop_with_profit_lock(Decimal("200"), Decimal("236"), Decimal("170"), False, cfg)
    assert stop2 == Decimal("216.00") and done2 is True
    # Already locked higher -> never lowers
    stop3, done3 = updated_stop_with_profit_lock(Decimal("200"), Decimal("250"), Decimal("225"), True, cfg)
    assert stop3 == Decimal("225") and done3 is True


def test_sizing_respects_reserve_and_no_borrowing() -> None:
    lots, chg = calculate_realized_compound_lots(Decimal("250"), 65, "NFO", Decimal("30000"), Decimal("0"))
    assert lots == 1 and Decimal(65 * 250) + chg <= Decimal("28000")
    lots0, _ = calculate_realized_compound_lots(Decimal("250"), 65, "NFO", Decimal("14000"), Decimal("-16000"))
    assert lots0 == 0
