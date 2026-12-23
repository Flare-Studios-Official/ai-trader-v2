from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.calendar.exchange_calendar import IST, ExchangeCalendar
from app.config import (
    APP_VERSION,
    LOCKED_SIZING_POLICY,
    PRIMARY_STRATEGY_ID,
    PRIMARY_STRATEGY_TIMEFRAME,
    PRIMARY_STRATEGY_VERSION,
)
from app.market_data.candles_10m import TenMinuteCandleAggregator, aggregate_1m_to_10m_bars
from app.market_data.models import OHLCVBar
from app.paper_broker.broker import PaperBroker
from app.strategy.bollinger_10m import (
    BOLLINGER_10M_SIZING_POLICY,
    BOLLINGER_10M_STRATEGY_ID,
    BOLLINGER_10M_STRATEGY_VERSION,
    BOLLINGER_10M_TIMEFRAME,
    Bollinger20x2x10mBrain,
)
from app.trading.auto_trade import AutoTradeManager
from app.trading.engine import LivePaperTradingEngine


def _bar_at(dt_ist: datetime, o: float, h: float, lo: float, c: float) -> OHLCVBar:
    ts_utc = dt_ist.astimezone(timezone.utc)
    return OHLCVBar(
        time=int(ts_utc.timestamp()),
        timestamp=ts_utc,
        open=Decimal(str(o)),
        high=Decimal(str(h)),
        low=Decimal(str(lo)),
        close=Decimal(str(c)),
        volume=Decimal("100"),
    )


def test_config_promoted_to_bollinger_20_2_10m_full_capital():
    assert PRIMARY_STRATEGY_ID == BOLLINGER_10M_STRATEGY_ID == "BOLLINGER_20_2_10M"
    assert PRIMARY_STRATEGY_VERSION == BOLLINGER_10M_STRATEGY_VERSION
    assert PRIMARY_STRATEGY_TIMEFRAME == BOLLINGER_10M_TIMEFRAME == "10m"
    assert LOCKED_SIZING_POLICY == BOLLINGER_10M_SIZING_POLICY == "full_capital"
    assert APP_VERSION == "2.3.0-bollinger-10m"


def test_candles_10m_ist_alignment_dedup_and_streaming():
    base = datetime(2026, 12, 22, 9, 15, tzinfo=IST)
    pre_open = _bar_at(datetime(2026, 12, 22, 9, 14, tzinfo=IST), 25400, 25410, 25390, 25405)
    bars_1m = [pre_open]
    for i in range(12):  # 09:15..09:26 -> bucket 0 [09:15..09:24], bucket 1 [09:25..09:26]
        px = 25500 + i
        bars_1m.append(_bar_at(base + timedelta(minutes=i), px, px + 5, px - 5, px + 1))
    # Duplicate 09:16 inside bucket 0
    bars_1m.insert(3, _bar_at(base + timedelta(minutes=1), 99999, 99999, 99999, 99999))
    # Late 09:17 after bucket 0 has already rolled over
    bars_1m.append(_bar_at(base + timedelta(minutes=2), 88888, 88888, 88888, 88888))

    out, infos = aggregate_1m_to_10m_bars(bars_1m, include_info=True)
    assert len(out) == 2
    assert infos[0].bars_included == 10
    assert infos[0].missing_bars == 0
    assert out[0].open == Decimal("25500")
    assert out[0].close == Decimal("25510")
    assert out[0].timestamp.astimezone(IST).strftime("%H:%M") == "09:24"
    assert infos[1].bars_included == 2
    assert infos[1].missing_bars == 8

    agg = TenMinuteCandleAggregator()
    emitted = []
    for b in bars_1m:
        c = agg.ingest_confirmed_1m("NIFTY", b)
        if c is not None:
            emitted.append(c)
    assert len(emitted) == 1
    assert emitted[0].time == out[0].time
    assert agg.pre_open_dropped == 1
    assert agg.duplicates_dropped == 1
    assert agg.late_bars_dropped == 1


def test_bollinger_10m_population_stddev_guards_and_roundtrip():
    base = datetime(2026, 12, 22, 9, 24, tzinfo=IST)
    brain = Bollinger20x2x10mBrain(market="NIFTY", account_mode="REPLAY", period=20, mult=2.0)

    # 20 alternating warmup bars: mean=100, population sd=1.0 -> upper=102.0, lower=98.0
    for i in range(20):
        px = 101.0 if i % 2 == 0 else 99.0
        sg = brain.process_bar(_bar_at(base + timedelta(minutes=10 * i), px, px, px, px), confirmed=True)
        assert sg.action == "HOLD"

    # Forming candle ignored
    s_form = brain.process_bar(_bar_at(base + timedelta(minutes=200), 105, 105, 105, 105), confirmed=False)
    assert s_form.action == "HOLD"
    assert s_form.signal_status == "FORMING"

    # Confirmed breakout above 102.0 -> BUY CE
    s_buy = brain.process_bar(_bar_at(base + timedelta(minutes=200), 101, 103, 101, 102.5), confirmed=True)
    assert s_buy.action == "BUY"
    assert s_buy.option_type == "CE"
    assert s_buy.raw_values["strategy_id"] == BOLLINGER_10M_STRATEGY_ID
    assert s_buy.raw_values["timeframe"] == "10m"
    assert s_buy.raw_values["sizing_policy"] == "full_capital"
    assert s_buy.raw_values["stddev_type"] == "population"

    # Duplicate epoch ignored
    s_dup = brain.process_bar(_bar_at(base + timedelta(minutes=200), 50, 50, 50, 50), confirmed=True)
    assert s_dup.action == "HOLD"
    assert s_dup.raw_values["reason"] == "DUPLICATE_OR_OUT_OF_ORDER_CANDLE"

    # State roundtrip
    enc = brain.dump_state_b64()
    b2 = Bollinger20x2x10mBrain(market="NIFTY", account_mode="REPLAY", period=20, mult=2.0)
    b2.restore_state_b64(enc)
    assert b2.snapshot() == brain.snapshot()

    wrong = Bollinger20x2x10mBrain(market="NIFTY", account_mode="REPLAY", period=14, mult=2.0)
    with pytest.raises(ValueError, match="period mismatch"):
        wrong.restore_state_b64(enc)

    # Default LivePaperTradingEngine picks BOLLINGER_20_2_10M
    cal = ExchangeCalendar()
    broker = PaperBroker(sizing_policy=LOCKED_SIZING_POLICY)
    mgr = AutoTradeManager(cal)
    live = LivePaperTradingEngine(cal, broker, mgr)
    assert live.strategy_id == "BOLLINGER_20_2_10M"
    assert live.strategy_timeframe == "10m"
