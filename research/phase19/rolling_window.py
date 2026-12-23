"""
Rolling 9-Trading-Day Research Window Manager for AI Trader V2 (Phase 19+).

Rules:
- Always holds EXACTLY the latest `window_size` (default 9) COMPLETED exchange trading sessions.
- Uses `ExchangeCalendar` to skip weekends and NSE/BSE exchange holidays.
- Never includes an incomplete current trading day (`d >= today_ist` unless `today_completed=True`).
- Never duplicates a session; always sorted strictly chronologically (oldest -> newest).
- When a new completed trading session arrives, appends it and drops the oldest session.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Iterable, List, Optional

from app.calendar.exchange_calendar import IST, ExchangeCalendar


def update_rolling_window(
    existing_sessions: Iterable[str],
    candidate_new_sessions: Iterable[str] = (),
    *,
    window_size: int = 9,
    as_of_ist: Optional[datetime] = None,
    include_as_of_day: bool = False,
    calendar: Optional[ExchangeCalendar] = None,
) -> List[str]:
    """
    Merge existing and newly completed session ISO dates (`YYYY-MM-DD`),
    filter to valid completed exchange trading sessions, deduplicate,
    sort chronologically, and return the latest `window_size` sessions.
    """
    if window_size <= 0:
        raise ValueError("window_size must be positive")
    cal = calendar or ExchangeCalendar()
    ref_dt = (as_of_ist or datetime.now(tz=IST)).astimezone(IST)
    cutoff_date: date = ref_dt.date()

    valid: set[str] = set()
    for raw in list(existing_sessions) + list(candidate_new_sessions):
        d = date.fromisoformat(raw.strip())
        if d.weekday() >= 5:  # Saturday (5) or Sunday (6)
            continue
        if not cal.is_trading_day(d):
            continue
        if include_as_of_day:
            if d > cutoff_date:
                continue
        else:
            if d >= cutoff_date:
                continue
        valid.add(d.isoformat())

    ordered = sorted(valid)
    return ordered[-window_size:] if len(ordered) > window_size else ordered


def largest_winner_haircut(pnls: Iterable[float], reduction_frac: float) -> float:
    """
    Return total net P&L after reducing the single largest winning trade
    by `reduction_frac` (0.25 = -25%, 0.50 = -50%, 0.75 = -75%, 1.00 = removed).
    """
    vals = list(pnls)
    if not vals:
        return 0.0
    max_win = max(vals)
    if max_win <= 0:
        return round(sum(vals), 2)
    return round(sum(vals) - max_win * reduction_frac, 2)
