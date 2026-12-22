from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from app.market_data.models import OHLCVBar
from app.strategy.donchian import (
    DONCHIAN_STRATEGY_ID,
    DONCHIAN_STRATEGY_VERSION,
    DONCHIAN_TIMEFRAME,
    Donchian10x15mBrain,
)


def _b(idx: int, o: float, h: float, lo: float, c: float) -> OHLCVBar:
    ts = 1797911100 + idx * 900
    return OHLCVBar(
        time=ts,
        timestamp=datetime.fromtimestamp(ts, tz=timezone.utc),
        open=Decimal(str(o)),
        high=Decimal(str(h)),
        low=Decimal(str(lo)),
        close=Decimal(str(c)),
        volume=Decimal("100"),
    )


def test_donchian_warmup_breakout_and_no_duplicate_flips():
    brain = Donchian10x15mBrain(market="NIFTY", account_mode="REPLAY", window=10)
    # 10 warmup bars: high=110, low=90
    for i in range(10):
        sig = brain.process_bar(_b(i, 100, 110, 90, 100), confirmed=True)
        assert sig.action == "HOLD"
        assert sig.raw_values["reason"] == "WARMUP"

    # Bar 10 closes at 112 > 110 -> BUY CE
    s_buy = brain.process_bar(_b(10, 105, 115, 104, 112), confirmed=True)
    assert s_buy.action == "BUY"
    assert s_buy.option_type == "CE"
    assert s_buy.raw_values["strategy_id"] == DONCHIAN_STRATEGY_ID
    assert s_buy.strategy_version == DONCHIAN_STRATEGY_VERSION
    assert s_buy.raw_values["timeframe"] == DONCHIAN_TIMEFRAME

    # Bar 11 also breaks above old high while already BUY -> HOLD (no duplicate BUY)
    s_hold = brain.process_bar(_b(11, 112, 120, 111, 118), confirmed=True)
    assert s_hold.action == "HOLD"
    assert s_hold.option_type is None

    # Bar 12 breaks below 10-bar low 90 -> SELL PE
    s_sell = brain.process_bar(_b(12, 100, 101, 85, 88), confirmed=True)
    assert s_sell.action == "SELL"
    assert s_sell.option_type == "PE"


def test_donchian_ignores_incomplete_and_duplicate_candles():
    brain = Donchian10x15mBrain(market="NIFTY", window=10)
    for i in range(10):
        brain.process_bar(_b(i, 100, 110, 90, 100), confirmed=True)

    # Incomplete breakout candle must NOT emit BUY or pollute history
    s_inc = brain.process_bar(_b(10, 100, 200, 100, 195), confirmed=False)
    assert s_inc.action == "HOLD"
    assert s_inc.confirmed is False
    assert brain.state is None
    assert brain.bars_seen == 10

    # Duplicate bar 9 must be ignored
    s_dup = brain.process_bar(_b(9, 100, 500, 1, 500), confirmed=True)
    assert s_dup.action == "HOLD"
    assert s_dup.raw_values["reason"] == "DUPLICATE_OR_OUT_OF_ORDER_CANDLE"
    assert brain.bars_seen == 10


def test_donchian_state_roundtrip_and_mismatch_guard():
    b1 = Donchian10x15mBrain(market="NIFTY", window=10)
    for i in range(11):
        b1.process_bar(_b(i, 100, 110, 90, 100 if i < 10 else 115), confirmed=True)
    encoded = b1.dump_state_b64()

    b2 = Donchian10x15mBrain(market="NIFTY", window=10)
    b2.restore_state_b64(encoded)
    assert b2.snapshot() == b1.snapshot()

    wrong_mkt = Donchian10x15mBrain(market="SENSEX", window=10)
    with pytest.raises(ValueError, match="market mismatch"):
        wrong_mkt.restore_state_b64(encoded)
