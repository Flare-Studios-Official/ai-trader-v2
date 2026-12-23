"""Automated tests for Phase 21 exact Dec 15–21 window (Dec 22 excluded) and compounding."""
from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "research" / "phase18"))
sys.path.insert(0, str(ROOT / "research" / "phase19"))
sys.path.insert(0, str(ROOT / "research" / "phase21"))

from phase18_research_lab import calc_full_balance_lots
from phase21_research_lab import DAYS_5_P21
from rolling_window import largest_winner_haircut


def test_exact_p21_window_includes_dec15_and_excludes_dec22() -> None:
    assert DAYS_5_P21 == ["2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18", "2026-12-21"]
    assert len(DAYS_5_P21) == 5
    assert "2026-12-15" in DAYS_5_P21
    assert "2026-12-22" not in DAYS_5_P21
    assert DAYS_5_P21 == sorted(DAYS_5_P21)
    assert len(set(DAYS_5_P21)) == 5


def test_full_balance_compounding_invariants() -> None:
    l1, c1, a1 = calc_full_balance_lots(Decimal("200"), 65, "NFO", Decimal("30000"), Decimal("0"))
    l2, c2, a2 = calc_full_balance_lots(Decimal("200"), 65, "NFO", Decimal("45000"), Decimal("0"))
    l3, c3, a3 = calc_full_balance_lots(Decimal("200"), 65, "NFO", Decimal("22000"), Decimal("0"))
    l0, _, _ = calc_full_balance_lots(Decimal("250"), 65, "NFO", Decimal("12000"), Decimal("0"))
    assert l1 == 2 and Decimal(l1 * 65 * 200) + c1 <= a1
    assert l2 == 3 and Decimal(l2 * 65 * 200) + c2 <= a2
    assert l3 == 1 and Decimal(l3 * 65 * 200) + c3 <= a3
    assert l0 == 0


def test_largest_winner_haircuts() -> None:
    assert largest_winner_haircut([8000.0, 2000.0, -1000.0], 0.25) == 7000.0
    assert largest_winner_haircut([8000.0, 2000.0, -1000.0], 1.00) == 1000.0
