"""Automated validation tests for Phase 25 exact strategy comparison."""
from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "research" / "emabb_43649_trail_v1"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from phase25_evaluation import DAYS_15_EXCL, DAYS_15_INCL, NIFTY_CFG, SENSEX_BRAIN

from brains import PRODUCTION_ENABLED, REAL_TRADING_ENABLED


def test_safety_and_exact_strategy_params() -> None:
    assert PRODUCTION_ENABLED is False
    assert REAL_TRADING_ENABLED is False
    # Exact NIFTY: TRL_B16_r0_SL13_T10_20
    assert NIFTY_CFG.strategy_id == "TRL_B16_r0_SL13_T10_20"
    assert NIFTY_CFG.bb_period == 16
    assert NIFTY_CFG.protected_reserve == Decimal("0.00")
    assert NIFTY_CFG.stop_loss_pct == Decimal("0.13")
    assert NIFTY_CFG.profit_lock_activate_pct == Decimal("0.18")
    assert NIFTY_CFG.profit_lock_gain_pct == Decimal("0.08")
    assert NIFTY_CFG.trail_activate_pct == Decimal("0.20")
    assert NIFTY_CFG.trail_pct == Decimal("0.10")
    # Exact SENSEX: SENSEX_ORB_10m_SL12_A15_D6
    assert SENSEX_BRAIN.config.market == "SENSEX"
    assert SENSEX_BRAIN.config.exchange == "BFO"
    assert SENSEX_BRAIN.config.lot_size == 20
    assert SENSEX_BRAIN.config.sl_pct == Decimal("0.12")
    assert SENSEX_BRAIN.config.trail_activate_pct == Decimal("0.15")
    assert SENSEX_BRAIN.config.trail_pct == Decimal("0.06")


def test_exact_15_trading_session_windows() -> None:
    assert len(DAYS_15_INCL) == 15
    assert len(DAYS_15_EXCL) == 15
    assert "2026-12-22" in DAYS_15_INCL
    assert "2026-12-22" not in DAYS_15_EXCL
    assert DAYS_15_INCL[-1] == "2026-12-22"
    assert DAYS_15_EXCL[-1] == "2026-12-21"
    # Verify no weekends in either window
    from datetime import date
    for d in set(DAYS_15_INCL) | set(DAYS_15_EXCL):
        assert date.fromisoformat(d).weekday() < 5, f"Weekend included: {d}"


def test_phase25_results_ledger_integrity() -> None:
    p = Path(__file__).resolve().parent / "phase25_results.json"
    assert p.exists(), "phase25_results.json missing"
    data = json.loads(p.read_text(encoding="utf-8"))
    assert data["production_enabled"] is False
    assert data["real_trading_enabled"] is False
    for win in ("incl_dec22", "excl_dec22"):
        for mkt in ("NIFTY", "SENSEX", "COMBINED"):
            b = data[win][mkt]["base_10bps"]
            assert round(b["initial_capital"] + b["net_profit"], 2) == round(b["final_bal"], 2)
            assert b["wins"] + b["losses"] == b["trades"]
            assert b["days_tested"] == 15
            if win == "excl_dec22":
                assert b["dec22_contribution"] == 0.0
