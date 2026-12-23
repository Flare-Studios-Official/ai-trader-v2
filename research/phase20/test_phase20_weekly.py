"""Automated tests for Phase 20 weekly 5-trading-day rolling window and compounding."""
from __future__ import annotations

import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "research" / "phase18"))
sys.path.insert(0, str(ROOT / "research" / "phase19"))

from app.calendar.exchange_calendar import IST
from phase18_research_lab import calc_full_balance_lots
from rolling_window import largest_winner_haircut, update_rolling_window


def test_weekly_5_session_window_skips_weekends_and_rolls() -> None:
    pool = [
        "2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18",
        "2026-12-19", "2026-12-20", "2026-12-21", "2026-12-22", "2026-12-22",
    ]
    w = update_rolling_window(pool, ["2026-12-23"], window_size=5, as_of_ist=datetime(2026, 12, 23, 12, 0, tzinfo=IST))
    assert w == ["2026-12-16", "2026-12-17", "2026-12-18", "2026-12-21", "2026-12-22"]
    assert len(w) == 5 and len(set(w)) == 5

    # Next completed session arrives (Dec 23) -> Dec 16 leaves, Dec 23 enters!
    w_next = update_rolling_window(w, ["2026-12-23"], window_size=5, as_of_ist=datetime(2026, 12, 24, 9, 0, tzinfo=IST))
    assert w_next == ["2026-12-17", "2026-12-18", "2026-12-21", "2026-12-22", "2026-12-23"]


def test_full_balance_compounding_never_resets_or_borrows() -> None:
    l1, c1, a1 = calc_full_balance_lots(Decimal("200"), 65, "NFO", Decimal("30000"), Decimal("2000"))
    l2, c2, a2 = calc_full_balance_lots(Decimal("200"), 65, "NFO", Decimal("45000"), Decimal("2000"))
    l3, c3, a3 = calc_full_balance_lots(Decimal("200"), 65, "NFO", Decimal("26000"), Decimal("2000"))
    l0, _, _ = calc_full_balance_lots(Decimal("250"), 65, "NFO", Decimal("12000"), Decimal("2000"))
    assert l1 == 2 and Decimal(l1 * 65 * 200) + c1 <= a1
    assert l2 == 3 and Decimal(l2 * 65 * 200) + c2 <= a2
    assert l3 == 1 and Decimal(l3 * 65 * 200) + c3 <= a3
    assert l0 == 0


def test_winner_haircut_sensitivity() -> None:
    assert largest_winner_haircut([5000.0, -1000.0, 2000.0], 0.50) == 3500.0
    assert largest_winner_haircut([5000.0, -1000.0, 2000.0], 1.00) == 1000.0
