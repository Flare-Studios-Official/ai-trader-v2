from __future__ import annotations

from datetime import date, datetime, timezone

from app.calendar.exchange_calendar import IST, ExchangeCalendar


def test_weekend_and_holiday_detection():
    cal = ExchangeCalendar(holidays={date(2026, 12, 25): "Christmas"})
    sat = datetime(2026, 12, 19, 10, 0, tzinfo=IST).astimezone(timezone.utc)
    xmas = datetime(2026, 12, 25, 10, 0, tzinfo=IST).astimezone(timezone.utc)
    assert cal.get_session("NIFTY", sat).state == "CLOSED"
    assert cal.get_session("NIFTY", xmas).state == "HOLIDAY"
    assert cal.get_session("NIFTY", xmas).holiday_name == "Christmas"


def test_latest_completed_trading_day():
    cal = ExchangeCalendar(holidays={date(2026, 12, 18): "Test Holiday"})
    # Saturday 19 Dec -> skips Fri holiday -> returns Thu 17 Dec
    sat = datetime(2026, 12, 19, 18, 0, tzinfo=IST).astimezone(timezone.utc)
    assert cal.latest_completed_trading_day(sat) == date(2026, 12, 17)

    # Monday 21 Dec at 10:00 IST -> market still open -> returns Thu 17 Dec
    mon_morning = datetime(2026, 12, 21, 10, 0, tzinfo=IST).astimezone(timezone.utc)
    assert cal.latest_completed_trading_day(mon_morning) == date(2026, 12, 17)

    # Monday 21 Dec at 18:00 IST -> Monday session completed
    mon_evening = datetime(2026, 12, 21, 18, 0, tzinfo=IST).astimezone(timezone.utc)
    assert cal.latest_completed_trading_day(mon_evening) == date(2026, 12, 21)


def test_force_close_1520_ist():
    cal = ExchangeCalendar()
    before = datetime(2026, 12, 21, 15, 19, tzinfo=IST).astimezone(timezone.utc)
    at_time = datetime(2026, 12, 21, 15, 20, tzinfo=IST).astimezone(timezone.utc)
    late_restart = datetime(2026, 12, 21, 16, 10, tzinfo=IST).astimezone(timezone.utc)
    holiday_evening = datetime(2026, 12, 25, 16, 0, tzinfo=IST).astimezone(timezone.utc)
    assert cal.is_force_close_time(before) is False
    assert cal.is_force_close_time(at_time) is True
    assert cal.is_force_close_time(late_restart) is True
    assert cal.is_force_close_time(holiday_evening) is False
