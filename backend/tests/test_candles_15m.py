from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from app.calendar.exchange_calendar import IST
from app.market_data.candles_15m import (
    FifteenMinuteCandleAggregator,
    aggregate_1m_to_15m_bars,
    bucket_key_ist,
)
from app.market_data.models import OHLCVBar


def _bar_ist(day: int, hour: int, minute: int, o: float, h: float, lo: float, c: float, v: float = 10.0) -> OHLCVBar:
    dt_utc = datetime(2026, 12, day, hour, minute, tzinfo=IST).astimezone(timezone.utc)
    return OHLCVBar(
        time=int(dt_utc.timestamp()),
        timestamp=dt_utc,
        open=Decimal(str(o)),
        high=Decimal(str(h)),
        low=Decimal(str(lo)),
        close=Decimal(str(c)),
        volume=Decimal(str(v)),
    )


def test_bucket_boundaries_aligned_to_0915_ist():
    assert bucket_key_ist(_bar_ist(22, 9, 14, 1, 1, 1, 1).timestamp) is None
    assert bucket_key_ist(_bar_ist(22, 9, 15, 1, 1, 1, 1).timestamp) == ("2026-12-22", 0)
    assert bucket_key_ist(_bar_ist(22, 9, 29, 1, 1, 1, 1).timestamp) == ("2026-12-22", 0)
    assert bucket_key_ist(_bar_ist(22, 9, 30, 1, 1, 1, 1).timestamp) == ("2026-12-22", 1)
    assert bucket_key_ist(_bar_ist(22, 15, 29, 1, 1, 1, 1).timestamp) == ("2026-12-22", 24)


def test_batch_aggregation_ohlcv_dedup_and_missing_count():
    bars = [
        _bar_ist(22, 9, 15, 100, 105, 99, 104, 10),
        _bar_ist(22, 9, 15, 999, 999, 999, 999, 999),  # duplicate minute ignored
        _bar_ist(22, 9, 20, 104, 112, 102, 108, 20),
        _bar_ist(22, 9, 29, 108, 110, 106, 109, 15),
    ]
    out, infos = aggregate_1m_to_15m_bars(bars, include_info=True)
    assert len(out) == 1
    assert out[0].open == Decimal("100")
    assert out[0].high == Decimal("112")
    assert out[0].low == Decimal("99")
    assert out[0].close == Decimal("109")
    assert out[0].volume == Decimal("45")
    assert infos[0].bars_included == 3
    assert infos[0].missing_bars == 12


def test_streaming_aggregator_never_emits_incomplete_and_emits_once():
    agg = FifteenMinuteCandleAggregator()
    assert agg.ingest_confirmed_1m("NIFTY", _bar_ist(22, 9, 15, 100, 102, 99, 101)) is None
    assert agg.ingest_confirmed_1m("NIFTY", _bar_ist(22, 9, 20, 101, 105, 100, 104)) is None
    # Duplicate inside active bucket
    assert agg.ingest_confirmed_1m("NIFTY", _bar_ist(22, 9, 20, 500, 500, 500, 500)) is None
    assert agg.duplicates_dropped == 1

    # Before 09:30 IST -> must NOT flush incomplete candle!
    assert agg.flush_closed(datetime(2026, 12, 22, 9, 29, 59, tzinfo=IST).astimezone(timezone.utc)) == {}

    # At exactly 09:30:00 IST -> flushes completed 09:15-09:29 bucket ONCE
    flushed = agg.flush_closed(datetime(2026, 12, 22, 9, 30, 0, tzinfo=IST).astimezone(timezone.utc))
    assert "NIFTY" in flushed
    assert flushed["NIFTY"].open == Decimal("100")
    assert flushed["NIFTY"].close == Decimal("104")

    # Second flush emits nothing
    assert agg.flush_closed(datetime(2026, 12, 22, 9, 31, 0, tzinfo=IST).astimezone(timezone.utc)) == {}

    # Late tick for already-emitted bucket is dropped
    assert agg.ingest_confirmed_1m("NIFTY", _bar_ist(22, 9, 25, 1, 1, 1, 1)) is None
    assert agg.late_bars_dropped == 1
