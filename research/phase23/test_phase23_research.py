"""Automated tests for Phase 23 NIFTY+SENSEX window separation and compounding."""
from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "research" / "phase18"))
sys.path.insert(0, str(ROOT / "research" / "phase23"))

from phase18_research_lab import calc_full_balance_lots
from phase23_research_lab import DAYS_5


def test_p23_excludes_dec22() -> None:
    assert DAYS_5 == ["2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18", "2026-12-21"]
    assert "2026-12-22" not in DAYS_5


def test_sensex_and_nifty_lot_affordability() -> None:
    # NIFTY lot_size=65
    l_n, c_n, a_n = calc_full_balance_lots(Decimal("200"), 65, "NFO", Decimal("30000"), Decimal("0"))
    assert l_n == 2 and Decimal(l_n * 65 * 200) + c_n <= a_n
    # SENSEX lot_size=20
    l_s, c_s, a_s = calc_full_balance_lots(Decimal("400"), 20, "BFO", Decimal("30000"), Decimal("0"))
    assert l_s == 3 and Decimal(l_s * 20 * 400) + c_s <= a_s
    # Unaffordable -> 0 lots
    l_z, _, _ = calc_full_balance_lots(Decimal("800"), 65, "NFO", Decimal("30000"), Decimal("0"))
    assert l_z == 0
