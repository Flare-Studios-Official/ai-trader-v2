"""Automated tests for Phase 22 loss-reduction controls and Dec 22 separation."""
from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "research" / "phase22"))

from phase22_research_lab import DAYS_5, EXPIRY_DIAG, P22Cfg


def test_dec22_strictly_separated_from_primary_window() -> None:
    assert DAYS_5 == ["2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18", "2026-12-21"]
    assert EXPIRY_DIAG == ["2026-12-22"]
    assert set(DAYS_5).isdisjoint(set(EXPIRY_DIAG))


def test_loss_reduction_cfg_defaults_safe() -> None:
    c = P22Cfg("t", "F", "10m", "k")
    assert c.sl_pct == Decimal("0.12")
    assert c.reserve >= Decimal("0.00")
    assert c.lock_act == Decimal("0.18")
    assert c.lock_gain == Decimal("0.08")
