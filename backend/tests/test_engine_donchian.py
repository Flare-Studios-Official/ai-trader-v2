from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from app.calendar.exchange_calendar import IST, ExchangeCalendar
from app.market_data.models import OHLCVBar, OptionContract
from app.paper_broker.broker import PaperBroker
from app.strategy.donchian import DONCHIAN_STRATEGY_ID, DONCHIAN_STRATEGY_VERSION, DONCHIAN_TIMEFRAME
from app.trading.auto_trade import AutoTradeManager
from app.trading.engine import LivePaperTradingEngine


def _bar_ist(minute_offset: int, o: float, h: float, lo: float, c: float) -> OHLCVBar:
    ts = int(datetime(2026, 12, 22, 9, 29, tzinfo=IST).astimezone(timezone.utc).timestamp()) + minute_offset * 900
    return OHLCVBar(
        time=ts,
        timestamp=datetime.fromtimestamp(ts, tz=timezone.utc),
        open=Decimal(str(o)),
        high=Decimal(str(h)),
        low=Decimal(str(lo)),
        close=Decimal(str(c)),
        volume=Decimal("100"),
    )


def test_live_engine_defaults_to_donchian_10_15m_and_executes_fixed_1_lot():
    cal = ExchangeCalendar()
    broker = PaperBroker(sizing_policy="fixed_1_lot")
    mgr = AutoTradeManager(cal)
    start_now = datetime(2026, 12, 22, 9, 29, tzinfo=IST).astimezone(timezone.utc)
    ok, msg, _ = mgr.enable(policy="SINGLE_MARKET", selected_market="NIFTY", now_utc=start_now)
    assert ok, msg

    default_engine = LivePaperTradingEngine(cal, broker, mgr)
    assert default_engine.strategy_id == "BOLLINGER_20_2_15M"

    engine = LivePaperTradingEngine(cal, broker, mgr, strategy_id=DONCHIAN_STRATEGY_ID)
    assert engine.strategy_id == DONCHIAN_STRATEGY_ID
    assert engine.strategy_version == DONCHIAN_STRATEGY_VERSION
    assert engine.strategy_timeframe == DONCHIAN_TIMEFRAME

    c_ce = OptionContract(
        underlying="NIFTY",
        symbol="NIFTY22DEC2625600CE",
        token="58598",
        exchange="NFO",
        expiry_raw="22DEC2026",
        expiry_date="2026-12-22",
        strike=Decimal("25600"),
        option_type="CE",
        lot_size=65,
    )

    # 10 warmup 15m bars -> high=25600, low=25500
    for i in range(10):
        b = _bar_ist(i, 25550, 25600, 25500, 25550)
        engine.process_confirmed_candles({"NIFTY": b}, {"NIFTY": [c_ce]}, {("NFO", "58598"): Decimal("100.00")}, now_utc=b.timestamp)
    assert broker.get_account("LIVE_PAPER").open_position is None

    # Bar 10 breaks above 25600 -> opens EXACTLY 1 lot CE!
    brk = _bar_ist(10, 25590, 25650, 25580, 25630)
    events = engine.process_confirmed_candles(
        {"NIFTY": brk},
        {"NIFTY": [c_ce]},
        {("NFO", "58598"): Decimal("100.00")},
        now_utc=brk.timestamp,
    )
    assert any(e["event"] == "ENTRY_OPENED" for e in events)
    pos = broker.get_account("LIVE_PAPER").open_position
    assert pos is not None
    assert pos.lots == 1
    assert pos.option_type == "CE"
    assert pos.quantity == 65
