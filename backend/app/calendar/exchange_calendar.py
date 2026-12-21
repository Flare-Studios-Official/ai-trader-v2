from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Dict, Optional, Set, Tuple
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")

MARKET_EXCHANGE: Dict[str, str] = {
    "NIFTY": "NSE",
    "BANKNIFTY": "NSE",
    "SENSEX": "BSE",
    "BANKEX": "BSE",
}

MARKET_OPTION_EXCHANGE: Dict[str, str] = {
    "NIFTY": "NFO",
    "BANKNIFTY": "NFO",
    "SENSEX": "BFO",
    "BANKEX": "BFO",
}

MARKET_INDEX_TOKENS: Dict[str, str] = {
    "NIFTY": "99926000",
    "BANKNIFTY": "99926009",
    "SENSEX": "99919000",
    "BANKEX": "99919012",
}

MARKET_STRIKE_STEP: Dict[str, int] = {
    "NIFTY": 50,
    "BANKNIFTY": 100,
    "SENSEX": 100,
    "BANKEX": 100,
}

# Standard Indian F&O regular session times (IST)
PRE_OPEN_TIME = time(9, 0)
MARKET_OPEN_TIME = time(9, 15)
FORCE_CLOSE_TIME = time(15, 20)
MARKET_CLOSE_TIME = time(15, 30)

# Default holiday table — dynamically extended/overridden from `market_calendar` DB table.
DEFAULT_HOLIDAYS: Dict[date, str] = {
    date(2026, 1, 26): "Republic Day",
    date(2026, 3, 3): "Holi",
    date(2026, 3, 26): "Shri Ram Navami",
    date(2026, 3, 31): "Shri Mahavir Jayanti",
    date(2026, 4, 3): "Good Friday",
    date(2026, 4, 14): "Dr. Baba Saheb Ambedkar Jayanti",
    date(2026, 5, 1): "Maharashtra Day",
    date(2026, 5, 28): "Bakri Id",
    date(2026, 6, 26): "Muharram",
    date(2026, 9, 14): "Ganesh Chaturthi",
    date(2026, 10, 2): "Mahatma Gandhi Jayanti",
    date(2026, 10, 20): "Dussehra",
    date(2026, 11, 10): "Diwali Balipratipada",
    date(2026, 11, 24): "Guru Nanak Jayanti",
    date(2026, 12, 25): "Christmas",
}


@dataclass(frozen=True)
class SessionInfo:
    market: str
    exchange: str
    state: str  # OPEN | PRE_OPEN | POST_CLOSE | CLOSED | HOLIDAY
    trading_date: str  # YYYY-MM-DD (IST)
    is_holiday: bool
    holiday_name: Optional[str]
    open_time_utc: Optional[str]
    close_time_utc: Optional[str]
    next_open_time_utc: Optional[str]
    force_close_time_utc: Optional[str]


class ExchangeCalendar:
    """
    Exchange-calendar-aware session calculator in Asia/Kolkata (IST).

    Supports dynamic holiday/special-session overrides loaded from Supabase `market_calendar`.
    """

    def __init__(
        self,
        holidays: Optional[Dict[date, str]] = None,
        special_open_dates: Optional[Set[date]] = None,
    ) -> None:
        self.holidays: Dict[date, str] = dict(DEFAULT_HOLIDAYS if holidays is None else holidays)
        self.special_open_dates: Set[date] = set(special_open_dates or ())

    def is_trading_day(self, day: date) -> Tuple[bool, Optional[str]]:
        if day in self.special_open_dates:
            return True, None
        if day in self.holidays:
            return False, self.holidays[day]
        if day.weekday() >= 5:
            return False, "Weekend"
        return True, None

    def session_bounds_utc(self, day: date) -> Tuple[datetime, datetime, datetime]:
        open_ist = datetime.combine(day, MARKET_OPEN_TIME, tzinfo=IST)
        force_close_ist = datetime.combine(day, FORCE_CLOSE_TIME, tzinfo=IST)
        close_ist = datetime.combine(day, MARKET_CLOSE_TIME, tzinfo=IST)
        return (
            open_ist.astimezone(timezone.utc),
            force_close_ist.astimezone(timezone.utc),
            close_ist.astimezone(timezone.utc),
        )

    def next_trading_day_after(self, start_day: date, include_start: bool = False) -> date:
        cursor = start_day if include_start else start_day + timedelta(days=1)
        for _ in range(30):
            ok, _ = self.is_trading_day(cursor)
            if ok:
                return cursor
            cursor += timedelta(days=1)
        return cursor

    def get_session(self, market: str, now_utc: Optional[datetime] = None) -> SessionInfo:
        now = (now_utc or datetime.now(timezone.utc)).astimezone(IST)
        today = now.date()
        t = now.time()
        exchange = MARKET_EXCHANGE.get(market, "NSE")
        is_open_day, reason = self.is_trading_day(today)

        open_utc, force_utc, close_utc = self.session_bounds_utc(today)

        if not is_open_day:
            next_day = self.next_trading_day_after(today, include_start=False)
            next_open_utc, _, _ = self.session_bounds_utc(next_day)
            is_holiday = reason is not None and reason != "Weekend"
            return SessionInfo(
                market=market,
                exchange=exchange,
                state="HOLIDAY" if is_holiday else "CLOSED",
                trading_date=today.isoformat(),
                is_holiday=is_holiday,
                holiday_name=reason if is_holiday else None,
                open_time_utc=None,
                close_time_utc=None,
                next_open_time_utc=next_open_utc.isoformat(),
                force_close_time_utc=None,
            )

        if t < PRE_OPEN_TIME:
            state = "CLOSED"
            next_open = open_utc
        elif t < MARKET_OPEN_TIME:
            state = "PRE_OPEN"
            next_open = open_utc
        elif t < MARKET_CLOSE_TIME:
            state = "OPEN"
            next_day = self.next_trading_day_after(today, include_start=False)
            next_open, _, _ = self.session_bounds_utc(next_day)
        else:
            state = "POST_CLOSE"
            next_day = self.next_trading_day_after(today, include_start=False)
            next_open, _, _ = self.session_bounds_utc(next_day)

        return SessionInfo(
            market=market,
            exchange=exchange,
            state=state,
            trading_date=today.isoformat(),
            is_holiday=False,
            holiday_name=None,
            open_time_utc=open_utc.isoformat(),
            close_time_utc=close_utc.isoformat(),
            next_open_time_utc=next_open.isoformat(),
            force_close_time_utc=force_utc.isoformat(),
        )

    def is_force_close_time(self, now_utc: Optional[datetime] = None) -> bool:
        now_ist = (now_utc or datetime.now(timezone.utc)).astimezone(IST)
        ok, _ = self.is_trading_day(now_ist.date())
        if not ok:
            return False
        # Remain True past 15:45 IST so a late worker restart never leaves an overnight position open.
        return now_ist.time() >= FORCE_CLOSE_TIME

    def latest_completed_trading_day(self, now_utc: Optional[datetime] = None) -> date:
        """
        Return the latest COMPLETED exchange trading session (never blindly yesterday).

        - On a trading day at/after 15:35 IST -> today is completed.
        - On a trading day before 15:35 IST -> previous trading day (skipping weekends & holidays).
        - On a weekend/holiday -> most recent prior trading day.
        """
        now_ist = (now_utc or datetime.now(timezone.utc)).astimezone(IST)
        today = now_ist.date()
        is_open_day, _ = self.is_trading_day(today)

        if is_open_day and now_ist.time() >= time(15, 35):
            return today

        cursor = today - timedelta(days=1)
        for _ in range(30):
            ok, _ = self.is_trading_day(cursor)
            if ok:
                return cursor
            cursor -= timedelta(days=1)
        return cursor
