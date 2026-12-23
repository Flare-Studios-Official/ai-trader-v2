"""
Strict IST-aligned 15-minute candle aggregator for AI Trader V2 (DONCHIAN_10_15M).

Guarantees:
- Buckets align strictly to NSE/BSE regular open `09:15 IST`:
  [09:15..09:29], [09:30..09:44], ..., [15:15..15:29] (25 buckets/session).
- Rejects pre-market (<09:15 IST), post-market (>15:29 IST), and duplicate 1m candles without corrupting OHLCV.
- Emits a 15m candle ONLY once its 15-minute window has strictly closed (never incomplete).
- Candle timestamp = final 1m candle timestamp inside the bucket (strictly zero lookahead).
- Tracks missing 1m bars inside every bucket (never synthesizes or forward-fills).
- Identical aggregation semantics for both Live Paper and Historical Replay.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from app.calendar.exchange_calendar import IST
from app.market_data.models import OHLCVBar

SESSION_OPEN_MINUTES_IST = 9 * 60 + 15  # 09:15 IST
SESSION_CLOSE_MINUTES_IST = 15 * 60 + 29  # 15:29 IST (last regular-session 1m bar)
BUCKET_MINUTES = 15
BUCKET_SECONDS = BUCKET_MINUTES * 60


def bucket_key_ist(bar_ts_utc: datetime) -> Optional[Tuple[str, int]]:
    """
    Map a 1m bar timestamp to `(ist_date_str, bucket_index)` anchored at 09:15 IST.
    Returns None for bars strictly before 09:15 IST or after 15:29 IST (excludes post-market auction bars).
    """
    dt = bar_ts_utc.astimezone(IST)
    mins_of_day = dt.hour * 60 + dt.minute
    if mins_of_day < SESSION_OPEN_MINUTES_IST or mins_of_day > SESSION_CLOSE_MINUTES_IST:
        return None
    return dt.strftime("%Y-%m-%d"), (mins_of_day - SESSION_OPEN_MINUTES_IST) // BUCKET_MINUTES


def bucket_end_epoch(ist_date_str: str, bucket_index: int) -> int:
    """UTC epoch at which the 15-minute window strictly closes (exclusive end)."""
    y, m, d = map(int, ist_date_str.split("-"))
    total_mins = SESSION_OPEN_MINUTES_IST + (bucket_index + 1) * BUCKET_MINUTES
    h, mn = divmod(total_mins, 60)
    # Handle edge case if a special session crosses 24:00 (not expected for NSE/BSE)
    if h >= 24:
        h = 23
        mn = 59
    return int(datetime(y, m, d, h, mn, tzinfo=IST).astimezone(timezone.utc).timestamp())


@dataclass(frozen=True)
class Aggregated15mInfo:
    ist_date: str
    bucket_index: int
    bars_included: int
    expected_bars: int
    missing_bars: int
    bucket_end_utc: datetime


@dataclass
class _Working15m:
    key: Tuple[str, int]
    bars: Dict[int, OHLCVBar]  # minute_epoch -> OHLCVBar (dedup guaranteed!)

    def finalize(self) -> Tuple[OHLCVBar, Aggregated15mInfo]:
        ordered = [self.bars[ts] for ts in sorted(self.bars.keys())]
        first = ordered[0]
        last = ordered[-1]
        bar = OHLCVBar(
            time=last.time,
            timestamp=last.timestamp,
            open=first.open,
            high=max(b.high for b in ordered),
            low=min(b.low for b in ordered),
            close=last.close,
            volume=sum((b.volume for b in ordered), Decimal("0")),
            open_interest=next((b.open_interest for b in reversed(ordered) if b.open_interest is not None), None),
            exchange=first.exchange,
            token=first.token,
        )
        end_ep = bucket_end_epoch(self.key[0], self.key[1])
        info = Aggregated15mInfo(
            ist_date=self.key[0],
            bucket_index=self.key[1],
            bars_included=len(ordered),
            expected_bars=BUCKET_MINUTES,
            missing_bars=max(0, BUCKET_MINUTES - len(ordered)),
            bucket_end_utc=datetime.fromtimestamp(end_ep, tz=timezone.utc),
        )
        return bar, info


def aggregate_1m_to_15m_bars(
    candles_1m: Iterable[OHLCVBar],
    include_info: bool = False,
) -> List[OHLCVBar] | Tuple[List[OHLCVBar], List[Aggregated15mInfo]]:
    """
    Deterministic batch aggregation of validated 1m candles into confirmed 15m candles.
    Deduplicates identical minute epochs cleanly (keeps first seen per minute).
    """
    buckets: Dict[Tuple[str, int], _Working15m] = {}
    for b in sorted(candles_1m, key=lambda x: x.time):
        bkey = bucket_key_ist(b.timestamp)
        if bkey is None:
            continue
        wk = buckets.get(bkey)
        if wk is None:
            wk = _Working15m(key=bkey, bars={})
            buckets[bkey] = wk
        if b.time not in wk.bars:
            wk.bars[b.time] = b

    out_bars: List[OHLCVBar] = []
    out_infos: List[Aggregated15mInfo] = []
    for bkey in sorted(buckets.keys()):
        bar, info = buckets[bkey].finalize()
        out_bars.append(bar)
        out_infos.append(info)

    if include_info:
        return out_bars, out_infos
    return out_bars


class FifteenMinuteCandleAggregator:
    """
    Streaming 1m -> confirmed 15m candle aggregator keyed per market.

    Rules:
    - Never emits an incomplete 15m candle as confirmed.
    - Emits a bucket exactly ONCE when a newer bucket starts OR `flush_closed(now_utc)`
      is called strictly past the bucket's closing wall-clock boundary.
    - Suppresses duplicate 1m timestamps and late ticks for already-emitted buckets.
    """

    def __init__(self) -> None:
        self._working: Dict[str, _Working15m] = {}
        self._last_emitted_key: Dict[str, Tuple[str, int]] = {}
        self.duplicates_dropped: int = 0
        self.late_bars_dropped: int = 0
        self.pre_open_dropped: int = 0
        self.post_close_dropped: int = 0
        self.last_info: Dict[str, Aggregated15mInfo] = {}

    def ingest_confirmed_1m(self, market: str, bar: OHLCVBar) -> Optional[OHLCVBar]:
        """
        Ingest one confirmed 1m bar. Returns a newly CONFIRMED 15m candle when the
        previous 15m bucket closes due to bucket rollover, else None.
        """
        bkey = bucket_key_ist(bar.timestamp)
        if bkey is None:
            dt = bar.timestamp.astimezone(IST)
            if dt.hour * 60 + dt.minute > SESSION_CLOSE_MINUTES_IST:
                self.post_close_dropped += 1
            else:
                self.pre_open_dropped += 1
            return None

        last_key = self._last_emitted_key.get(market)
        if last_key is not None and bkey <= last_key:
            self.late_bars_dropped += 1
            return None

        current = self._working.get(market)
        if current is None:
            self._working[market] = _Working15m(key=bkey, bars={bar.time: bar})
            return None

        if bkey < current.key:
            self.late_bars_dropped += 1
            return None

        if bkey == current.key:
            if bar.time in current.bars:
                self.duplicates_dropped += 1
                return None
            current.bars[bar.time] = bar
            return None

        # Newer 15m bucket started -> finalize previous bucket exactly once
        closed_bar, info = current.finalize()
        self._last_emitted_key[market] = current.key
        self.last_info[market] = info
        self._working[market] = _Working15m(key=bkey, bars={bar.time: bar})
        return closed_bar

    def flush_closed(self, now_utc: datetime) -> Dict[str, OHLCVBar]:
        """Emit any working 15m buckets whose closing boundary <= now_utc."""
        now_ep = int(now_utc.timestamp())
        emitted: Dict[str, OHLCVBar] = {}
        done_markets: List[str] = []
        for market, wk in self._working.items():
            end_ep = bucket_end_epoch(wk.key[0], wk.key[1])
            if now_ep >= end_ep:
                last_key = self._last_emitted_key.get(market)
                if last_key is None or wk.key > last_key:
                    bar, info = wk.finalize()
                    self._last_emitted_key[market] = wk.key
                    self.last_info[market] = info
                    emitted[market] = bar
                done_markets.append(market)
        for m in done_markets:
            self._working.pop(m, None)
        return emitted

    def latest_completed_count(self, market: str, bars_15m: Sequence[OHLCVBar]) -> int:
        return len(bars_15m)
