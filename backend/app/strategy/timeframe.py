from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Iterable, List

from app.market_data.models import OHLCVBar


def reconstruct_higher_timeframe(
    candles_1m: Iterable[OHLCVBar],
    timeframe_minutes: int,
    anchor_offset_seconds: int = 0,
) -> List[OHLCVBar]:
    """
    Reconstruct 5m or 15m OHLCV candles deterministically from validated 1-minute candles.

    Never fetches independent higher-timeframe candles.
    Buckets align identically to ApexPulse `_HtfTracker`: `ts - ((ts - anchor) % tf_seconds)`.
    """
    if timeframe_minutes not in (1, 5, 15):
        raise ValueError(f"Unsupported reconstruction timeframe: {timeframe_minutes}m")

    sorted_bars = sorted(candles_1m, key=lambda b: b.time)
    if timeframe_minutes == 1:
        return list(sorted_bars)

    tf_seconds = timeframe_minutes * 60
    buckets: dict[int, List[OHLCVBar]] = {}

    for bar in sorted_bars:
        bucket_ts = bar.time - ((bar.time - anchor_offset_seconds) % tf_seconds)
        buckets.setdefault(bucket_ts, []).append(bar)

    result: List[OHLCVBar] = []
    for bucket_ts in sorted(buckets.keys()):
        group = buckets[bucket_ts]
        first = group[0]
        last = group[-1]
        high_price = max(b.high for b in group)
        low_price = min(b.low for b in group)
        total_vol = sum((b.volume for b in group), Decimal("0"))
        last_oi = next((b.open_interest for b in reversed(group) if b.open_interest is not None), None)

        result.append(
            OHLCVBar(
                time=bucket_ts,
                timestamp=datetime.fromtimestamp(bucket_ts, tz=timezone.utc),
                open=first.open,
                high=high_price,
                low=low_price,
                close=last.close,
                volume=total_vol,
                open_interest=last_oi,
                exchange=first.exchange,
                token=first.token,
            )
        )

    return result
