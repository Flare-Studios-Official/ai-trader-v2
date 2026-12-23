from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.market_data.models import OHLCVBar
from app.strategy.bollinger import (
    BOLLINGER_STRATEGY_ID,
    BOLLINGER_STRATEGY_VERSION,
    BOLLINGER_TIMEFRAME,
    Bollinger20x2x15mBrain,
)


def _b(idx: int, close: float) -> OHLCVBar:
    ts = 1797911100 + idx * 900
    d = Decimal(str(close))
    return OHLCVBar(
        time=ts,
        timestamp=datetime.fromtimestamp(ts, tz=timezone.utc),
        open=d,
        high=d + Decimal("1"),
        low=d - Decimal("1"),
        close=d,
        volume=Decimal("100"),
    )


def test_bollinger_population_stddev_warmup_and_flips():
    brain = Bollinger20x2x15mBrain(market="NIFTY", account_mode="REPLAY", period=20, mult=2.0)
    # Alternating 99/101 -> mean=100, pop_sd=1.0, upper=102.0, lower=98.0
    for i in range(20):
        sig = brain.process_bar(_b(i, 99.0 if i % 2 == 0 else 101.0), confirmed=True)
        assert sig.action == "HOLD"
        assert sig.raw_values["reason"] == "WARMUP"

    # Close 102.5 > 102.0 -> BUY CE
    s_buy = brain.process_bar(_b(20, 102.5), confirmed=True)
    assert s_buy.action == "BUY"
    assert s_buy.option_type == "CE"
    assert s_buy.raw_values["strategy_id"] == BOLLINGER_STRATEGY_ID
    assert s_buy.strategy_version == BOLLINGER_STRATEGY_VERSION
    assert s_buy.raw_values["timeframe"] == BOLLINGER_TIMEFRAME
    assert s_buy.raw_values["stddev_type"] == "population"
    assert abs(float(s_buy.raw_values["basis"]) - 100.0) < 1e-6
    assert abs(float(s_buy.raw_values["upper"]) - 102.0) < 1e-6
    assert abs(float(s_buy.raw_values["lower"]) - 98.0) < 1e-6

    # Repeated breakout while already BUY -> HOLD (no duplicate BUY)
    assert brain.process_bar(_b(21, 105.0), confirmed=True).action == "HOLD"

    # Sharp breakdown below lower band -> SELL PE
    s_sell = brain.process_bar(_b(22, 90.0), confirmed=True)
    assert s_sell.action == "SELL"
    assert s_sell.option_type == "PE"


def test_bollinger_rejects_incomplete_and_duplicate_candles():
    brain = Bollinger20x2x15mBrain(market="NIFTY", period=20, mult=2.0)
    for i in range(20):
        brain.process_bar(_b(i, 100.0), confirmed=True)

    inc = brain.process_bar(_b(20, 150.0), confirmed=False)
    assert inc.action == "HOLD"
    assert inc.confirmed is False
    assert brain.state is None
    assert brain.bars_seen == 20

    dup = brain.process_bar(_b(19, 150.0), confirmed=True)
    assert dup.action == "HOLD"
    assert dup.raw_values["reason"] == "DUPLICATE_OR_OUT_OF_ORDER_CANDLE"
    assert brain.bars_seen == 20


def test_bollinger_state_roundtrip_and_guards():
    b1 = Bollinger20x2x15mBrain(market="NIFTY", period=20, mult=2.0)
    for i in range(21):
        b1.process_bar(_b(i, 100.0 if i < 20 else 110.0), confirmed=True)
    enc = b1.dump_state_b64()

    b2 = Bollinger20x2x15mBrain(market="NIFTY", period=20, mult=2.0)
    b2.restore_state_b64(enc)
    assert b2.snapshot() == b1.snapshot()

    wrong_period = Bollinger20x2x15mBrain(market="NIFTY", period=15, mult=2.0)
    with pytest.raises(ValueError, match="period mismatch"):
        wrong_period.restore_state_b64(enc)
