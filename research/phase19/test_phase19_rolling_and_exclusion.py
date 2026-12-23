"""Automated tests for Phase 19 rolling 9-day window, Dec 22 exclusion, and winner haircuts."""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.calendar.exchange_calendar import IST
from rolling_window import largest_winner_haircut, update_rolling_window


def test_rolling_window_drops_oldest_and_adds_newest() -> None:
    initial = [
        "2026-12-10", "2026-12-11", "2026-12-14", "2026-12-15",
        "2026-12-16", "2026-12-17", "2026-12-18", "2026-12-21", "2026-12-22",
    ]
    # Add Dec 23 (completed as of Dec 24) -> must drop Dec 10 and keep 9 chronologically
    updated = update_rolling_window(
        initial,
        ["2026-12-23", "2026-12-22"],  # duplicate Dec 22 must be ignored
        window_size=9,
        as_of_ist=datetime(2026, 12, 24, 9, 0, tzinfo=IST),
    )
    assert len(updated) == 9
    assert "2026-12-10" not in updated
    assert updated[-1] == "2026-12-23"
    assert updated == sorted(updated)
    assert len(set(updated)) == 9


def test_rolling_window_skips_weekends_and_incomplete_today() -> None:
    res = update_rolling_window(
        ["2026-12-18", "2026-12-19", "2026-12-20", "2026-12-21", "2026-12-22"],
        ["2026-12-23"],  # today -> incomplete, must NOT be included
        window_size=9,
        as_of_ist=datetime(2026, 12, 23, 12, 0, tzinfo=IST),
        include_as_of_day=False,
    )
    assert "2026-12-19" not in res  # Saturday
    assert "2026-12-20" not in res  # Sunday
    assert "2026-12-23" not in res  # Incomplete current session
    assert res == ["2026-12-18", "2026-12-21", "2026-12-22"]


def test_largest_winner_haircut_math() -> None:
    pnls = [1000.0, -500.0, 4000.0, 500.0]  # total 5000, max win 4000
    assert largest_winner_haircut(pnls, 0.25) == 4000.0
    assert largest_winner_haircut(pnls, 0.50) == 3000.0
    assert largest_winner_haircut(pnls, 0.75) == 2000.0
    assert largest_winner_haircut(pnls, 1.00) == 1000.0
    assert largest_winner_haircut([-100.0, -200.0], 1.00) == -300.0
