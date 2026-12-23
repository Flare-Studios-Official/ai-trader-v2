from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from app.calendar.exchange_calendar import IST
from app.market_data.candles_10m import (
    TenMinuteCandleAggregator,
    aggregate_1m_to_10m_bars,
    bucket_key_10m_ist,
)
from app.market_data.candles_15m import (
    FifteenMinuteCandleAggregator,
    aggregate_1m_to_15m_bars,
    bucket_key_ist,
)
from app.market_data.models import OHLCVBar


def _bar_ist(y: int, mo: int, d: int, h: int, mn: int, close_px: float) -> OHLCVBar:
    ts = datetime(y, mo, d, h, mn, tzinfo=IST).astimezone(timezone.utc)
    p = Decimal(str(close_px))
    return OHLCVBar(time=int(ts.timestamp()), timestamp=ts, open=p, high=p, low=p, close=p, volume=Decimal("100"))


def test_bucket_keys_reject_pre_open_and_post_market_auction_bars():
    # Regular session boundaries allowed
    assert bucket_key_10m_ist(datetime(2026, 12, 14, 9, 15, tzinfo=IST)) == ("2026-12-14", 0)
    assert bucket_key_10m_ist(datetime(2026, 12, 14, 15, 29, tzinfo=IST)) == ("2026-12-14", 37)
    assert bucket_key_ist(datetime(2026, 12, 14, 9, 15, tzinfo=IST)) == ("2026-12-14", 0)
    assert bucket_key_ist(datetime(2026, 12, 14, 15, 29, tzinfo=IST)) == ("2026-12-14", 24)

    # Pre-market and post-market auction bars (exact Angel One defect timestamps!) MUST be rejected
    for (h, mn) in ((9, 14), (15, 30), (15, 38), (15, 39)):
        dt = datetime(2026, 12, 14, h, mn, tzinfo=IST)
        assert bucket_key_10m_ist(dt) is None
        assert bucket_key_ist(dt) is None


def test_dec14_1539_and_dec09_1538_phantom_bars_excluded_from_10m_and_15m():
    bars = [
        _bar_ist(2026, 12, 9, 15, 29, 25800.0),
        _bar_ist(2026, 12, 9, 15, 38, 25950.0),   # phantom post-market bar
        _bar_ist(2026, 12, 14, 15, 29, 25874.9),
        _bar_ist(2026, 12, 14, 15, 39, 25931.5),  # phantom post-market bar
    ]

    out10 = aggregate_1m_to_10m_bars(bars)
    out15 = aggregate_1m_to_15m_bars(bars)
    assert len(out10) == 2
    assert len(out15) == 2
    assert [b.timestamp.astimezone(IST).strftime("%H:%M") for b in out10] == ["15:29", "15:29"]
    assert [b.timestamp.astimezone(IST).strftime("%H:%M") for b in out15] == ["15:29", "15:29"]

    agg10 = TenMinuteCandleAggregator()
    agg15 = FifteenMinuteCandleAggregator()
    for b in bars:
        agg10.ingest_confirmed_1m("NIFTY", b)
        agg15.ingest_confirmed_1m("NIFTY", b)
    assert agg10.post_close_dropped == 2
    assert agg15.post_close_dropped == 2
