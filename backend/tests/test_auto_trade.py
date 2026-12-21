from __future__ import annotations

from datetime import datetime, timezone

from app.calendar.exchange_calendar import IST, ExchangeCalendar
from app.trading.auto_trade import AutoTradeManager


def test_auto_trade_all_seven_choices_and_off_behavior():
    cal = ExchangeCalendar()
    mgr = AutoTradeManager(cal)
    open_time = datetime(2026, 12, 21, 10, 30, tzinfo=IST).astimezone(timezone.utc)
    closed_time = datetime(2026, 12, 20, 10, 30, tzinfo=IST).astimezone(timezone.utc)
    ok, _, st = mgr.enable("SINGLE_MARKET", selected_market="NIFTY", now_utc=closed_time)
    assert ok is False and st.state == "MARKET_UNAVAILABLE"
    for mkt in ("NIFTY", "SENSEX", "BANKEX", "BANKNIFTY"):
        ok, _, st = mgr.enable("SINGLE_MARKET", selected_market=mkt, now_utc=open_time)
        assert ok is True and st.state == "ACTIVE" and st.configured_markets == [mkt]
    ok, _, st = mgr.enable("CHOOSE_BEST", now_utc=open_time)
    assert ok is True and st.active_market == "NIFTY"
    ok, _, st = mgr.enable("AUTO_SELECT_ON_OPEN", now_utc=closed_time)
    assert ok is True and st.state == "ARMED_WAITING_OPEN" and st.enabled is True
    ok, _, st = mgr.enable("SELECTED_MARKETS_ON_OPEN", selected_markets=["BANKNIFTY", "SENSEX"], now_utc=closed_time)
    assert ok is True and st.state == "ARMED_WAITING_OPEN" and set(st.configured_markets) == {"SENSEX", "BANKNIFTY"}
    ok, _, st = mgr.disable(has_open_position=True, now_utc=open_time)
    assert ok is True and st.enabled is False and st.state == "DISABLED_WITH_OPEN_POSITION"
    ok, _, st = mgr.disable(has_open_position=False, now_utc=open_time)
    assert ok is True and st.enabled is False and st.state == "OFF"
