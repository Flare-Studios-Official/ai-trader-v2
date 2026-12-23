"""Unit, causality, and sizing-safety tests for ST1020_10M_RC_RES2K_SL15_TP18_V1."""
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
from st1020_10m_rc_res2k_sl15_tp18_v1 import (
    PRODUCTION_ENABLED,
    STRATEGY_ID,
    ST1020ReferenceConfig,
    calculate_realized_compound_lots,
    generate_supertrend_signals,
)


def _synth_10m(n: int = 36) -> list[OHLCVBar]:
    base = datetime(2026, 12, 10, 9, 24, tzinfo=IST)
    bars: list[OHLCVBar] = []
    px = 25900.0
    for i in range(n):
        dt = base + timedelta(minutes=10 * i)
        d = 35.0 if (i % 12 < 6) else -32.0
        o, c = px, px + d
        ts_utc = dt.astimezone(timezone.utc)
        bars.append(OHLCVBar(
            time=int(ts_utc.timestamp()),
            timestamp=ts_utc,
            open=Decimal(f"{o:.2f}"),
            high=Decimal(f"{max(o, c) + 8:.2f}"),
            low=Decimal(f"{min(o, c) - 8:.2f}"),
            close=Decimal(f"{c:.2f}"),
            volume=Decimal("0"),
            exchange="NSE",
            token="99926000",
        ))
        px = c
    return bars


def test_reference_metadata_stays_disabled_for_production() -> None:
    assert STRATEGY_ID == "ST1020_10M_RC_RES2K_SL15_TP18_V1"
    assert PRODUCTION_ENABLED is False
    cfg = ST1020ReferenceConfig()
    assert cfg.starting_capital == Decimal("30000.00")
    assert cfg.protected_reserve == Decimal("2000.00")
    assert cfg.stop_loss_pct == Decimal("0.15")
    assert cfg.take_profit_pct == Decimal("0.18")
    assert cfg.daily_state_reset is True


def test_supertrend_signals_are_strictly_causal() -> None:
    bars = _synth_10m(36)
    cut_ts = bars[22].time
    perturbed = list(bars)
    for i in range(23, len(perturbed)):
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
    s1 = {t: v for t, v in generate_supertrend_signals(bars, 10, 2.0).items() if t <= cut_ts}
    s2 = {t: v for t, v in generate_supertrend_signals(perturbed, 10, 2.0).items() if t <= cut_ts}
    assert s1 == s2


def test_realized_compound_sizing_respects_reserve_and_charges() -> None:
    cfg = ST1020ReferenceConfig()
    # Start: ₹30,000 balance, ₹2,000 reserve -> ₹28,000 available -> 1 lot at ₹287.49 fits, 2 does not
    lots, chg = calculate_realized_compound_lots(Decimal("287.49"), 65, "NFO", Decimal("30000.00"), Decimal("0.00"), cfg)
    assert lots == 1
    assert Decimal(lots * 65) * Decimal("287.49") + chg <= Decimal("28000.00")

    # Unrealised gain must NOT increase lots when cum_realized is still 0
    lots_u, _ = calculate_realized_compound_lots(Decimal("200.00"), 65, "NFO", Decimal("45000.00"), Decimal("0.00"), cfg)
    assert lots_u == 2  # bounded by base_rc = 28,000 -> 2*13,000 = 26,000 (+charges <= 28,000)

    # Low balance below lot cost + reserve -> 0 lots (no borrowing)
    lots_z, _ = calculate_realized_compound_lots(Decimal("250.00"), 65, "NFO", Decimal("15000.00"), Decimal("-15000.00"), cfg)
    assert lots_z == 0
