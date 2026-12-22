"""
Angel One SmartAPI WebSocket Streaming 2.0 binary tick parser & 1-minute candle aggregator.

Guarantees:
- Parses official SmartAPI v2 little-endian binary frames (LTP mode=1, Quote mode=2, SnapQuote mode=3).
- Rejects duplicate, out-of-order, and late ticks for already-confirmed minutes (P1-7).
- Keys LTP & timestamps by (exchange, token) to prevent cross-exchange token collisions (P1-8, P1-9).
- Builds strict 1-minute UTC-aligned OHLCV candles from actual market ticks only (never synthesizes).
- Emits a candle as CONFIRMED only once a tick arrives in a strictly newer minute OR flush_closed()
  is called after the minute boundary closes.
- Provides gap detection so the worker can call Angel One REST historical candles for recovery.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from app.market_data.models import OHLCVBar

EXCHANGE_CODE_MAP: Dict[int, str] = {
    1: "NSE",
    2: "NFO",
    3: "BSE",
    4: "BFO",
}


@dataclass(frozen=True)
class ParsedTick:
    exchange: str
    token: str
    ltp: Decimal
    exchange_ts: datetime
    volume: Decimal = Decimal("0")
    subscription_mode: int = 1


def parse_angel_ws_binary_tick(frame: bytes | str) -> Optional[ParsedTick]:
    """
    Parse an Angel One WebSocket Streaming 2.0 binary frame into a ParsedTick.

    Official layout (little-endian):
      - offset 0 (1B): subscription mode (1=LTP, 2=Quote, 3=SnapQuote)
      - offset 1 (1B): exchange type (1=NSE, 2=NFO, 3=BSE, 4=BFO)
      - offset 2..27 (25B): token string (null-terminated ASCII)
      - offset 35..43 (8B int64): exchange feed timestamp (epoch ms)
      - offset 43..51 (8B int64): LTP (paise; divide by 100)
      - offset 67..75 (8B int64, Quote/SnapQuote only): cumulative day volume
    Returns None for non-binary heartbeats ('pong') or malformed/unsupported packets.
    """
    if not isinstance(frame, (bytes, bytearray)) or len(frame) < 51:
        return None

    mode = frame[0]
    exch_type = frame[1]
    exchange = EXCHANGE_CODE_MAP.get(exch_type)
    if exchange is None or mode not in (1, 2, 3):
        return None

    token = bytes(frame[2:27]).split(b"\x00", 1)[0].decode("ascii", errors="ignore").strip()
    if not token:
        return None

    (exch_ts_ms,) = struct.unpack_from("<q", frame, 35)
    (ltp_paise,) = struct.unpack_from("<q", frame, 43)
    if ltp_paise <= 0:
        return None

    if exch_ts_ms > 1_000_000_000_000:
        exch_dt = datetime.fromtimestamp(exch_ts_ms / 1000.0, tz=timezone.utc)
    elif exch_ts_ms > 1_000_000_000:
        exch_dt = datetime.fromtimestamp(float(exch_ts_ms), tz=timezone.utc)
    else:
        exch_dt = datetime.now(timezone.utc)

    volume = Decimal("0")
    if mode in (2, 3) and len(frame) >= 75:
        (vol_int,) = struct.unpack_from("<q", frame, 67)
        if vol_int > 0:
            volume = Decimal(vol_int)

    return ParsedTick(
        exchange=exchange,
        token=token,
        ltp=(Decimal(ltp_paise) / Decimal("100")).quantize(Decimal("0.01")),
        exchange_ts=exch_dt,
        volume=volume,
        subscription_mode=mode,
    )


@dataclass
class _WorkingBar:
    minute_epoch: int
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    start_cum_vol: Decimal
    last_cum_vol: Decimal
    exchange: str
    token: str
    tick_count: int = 1


class MinuteCandleAggregator:
    """
    Aggregates validated ticks into confirmed 1-minute OHLCV candles per (exchange, token).

    Enforces:
    - Duplicate tick suppression (same exchange, token, exact timestamp, exact LTP)
    - Out-of-order rejection (drops ticks older than the latest accepted tick)
    - Late-tick guard (P1-7): drops ticks whose minute <= last confirmed minute epoch
    - Exchange-keyed LTP & timestamp tracking (P1-8, P1-9)
    - Tracks gaps in minute epochs so REST backfill can recover missed minutes
    """

    def __init__(self) -> None:
        self._working: Dict[Tuple[str, str], _WorkingBar] = {}
        self._last_tick_key: Dict[Tuple[str, str], Tuple[float, Decimal]] = {}
        self._last_confirmed_epoch: Dict[Tuple[str, str], int] = {}
        self.last_ltp_by_key: Dict[Tuple[str, str], Decimal] = {}
        self.last_ltp_ts_by_key: Dict[Tuple[str, str], datetime] = {}
        self.duplicates_dropped: int = 0
        self.out_of_order_dropped: int = 0
        self.late_ticks_dropped: int = 0
        self.gaps_detected: List[Tuple[str, str, int, int]] = []

    def get_ltp_with_ts(self, exchange: str, token: str) -> Tuple[Optional[Decimal], Optional[datetime]]:
        key = (exchange, token)
        return self.last_ltp_by_key.get(key), self.last_ltp_ts_by_key.get(key)

    def fresh_ltp_map(self, now_utc: datetime, max_age_seconds: int = 30) -> Dict[Tuple[str, str], Decimal]:
        """Return only (exchange, token) LTPs whose last tick age <= max_age_seconds."""
        fresh: Dict[Tuple[str, str], Decimal] = {}
        for key, price in self.last_ltp_by_key.items():
            ts = self.last_ltp_ts_by_key.get(key)
            if ts is not None and (now_utc - ts).total_seconds() <= max_age_seconds:
                fresh[key] = price
        return fresh

    def ingest_tick(self, tick: ParsedTick) -> Optional[OHLCVBar]:
        """
        Process one ParsedTick. Returns a newly CONFIRMED 1m OHLCVBar when the previous
        minute rolls over, or None if the tick updates the current forming minute.
        """
        key = (tick.exchange, tick.token)
        ts_float = tick.exchange_ts.timestamp()
        minute_epoch = int(ts_float) - (int(ts_float) % 60)

        # P1-7: Never reopen an already-flushed / confirmed minute on a late tick.
        last_done = self._last_confirmed_epoch.get(key)
        if last_done is not None and minute_epoch <= last_done:
            self.late_ticks_dropped += 1
            return None

        prev = self._last_tick_key.get(key)
        if prev is not None:
            prev_ts, prev_ltp = prev
            if ts_float == prev_ts and tick.ltp == prev_ltp:
                self.duplicates_dropped += 1
                return None
            if ts_float < prev_ts:
                self.out_of_order_dropped += 1
                return None

        self._last_tick_key[key] = (ts_float, tick.ltp)
        self.last_ltp_by_key[key] = tick.ltp
        self.last_ltp_ts_by_key[key] = tick.exchange_ts

        current = self._working.get(key)

        if current is None:
            self._working[key] = _WorkingBar(
                minute_epoch=minute_epoch,
                open=tick.ltp,
                high=tick.ltp,
                low=tick.ltp,
                close=tick.ltp,
                start_cum_vol=tick.volume,
                last_cum_vol=tick.volume,
                exchange=tick.exchange,
                token=tick.token,
            )
            return None

        if minute_epoch < current.minute_epoch:
            self.out_of_order_dropped += 1
            return None

        if minute_epoch == current.minute_epoch:
            if tick.ltp > current.high:
                current.high = tick.ltp
            if tick.ltp < current.low:
                current.low = tick.ltp
            current.close = tick.ltp
            if tick.volume >= current.last_cum_vol:
                current.last_cum_vol = tick.volume
            current.tick_count += 1
            return None

        # Minute rolled forward -> finalize previous bar as CONFIRMED
        confirmed = self._finalize(current)
        self._last_confirmed_epoch[key] = confirmed.time

        # Detect any missing minutes for REST recovery (never fabricate!)
        if minute_epoch - current.minute_epoch > 60:
            self.gaps_detected.append(
                (tick.exchange, tick.token, current.minute_epoch + 60, minute_epoch)
            )

        self._working[key] = _WorkingBar(
            minute_epoch=minute_epoch,
            open=tick.ltp,
            high=tick.ltp,
            low=tick.ltp,
            close=tick.ltp,
            start_cum_vol=current.last_cum_vol if tick.volume >= current.last_cum_vol else tick.volume,
            last_cum_vol=tick.volume,
            exchange=tick.exchange,
            token=tick.token,
        )
        return confirmed

    def flush_closed(self, now_utc: datetime) -> List[OHLCVBar]:
        """Emit any working bars whose 1-minute window has strictly closed as of now_utc."""
        now_epoch = int(now_utc.timestamp())
        emitted: List[OHLCVBar] = []
        to_remove: List[Tuple[str, str]] = []
        for key, wb in self._working.items():
            if now_epoch >= wb.minute_epoch + 60:
                last_done = self._last_confirmed_epoch.get(key)
                if last_done is None or wb.minute_epoch > last_done:
                    bar = self._finalize(wb)
                    self._last_confirmed_epoch[key] = bar.time
                    emitted.append(bar)
                to_remove.append(key)
        for key in to_remove:
            self._working.pop(key, None)
        return emitted

    def pop_gaps(self) -> List[Tuple[str, str, int, int]]:
        """Return and clear detected (exchange, token, missing_from_epoch, missing_to_epoch) gaps."""
        gaps = list(self.gaps_detected)
        self.gaps_detected.clear()
        return gaps

    @staticmethod
    def _finalize(wb: _WorkingBar) -> OHLCVBar:
        bar_vol = max(Decimal("0"), wb.last_cum_vol - wb.start_cum_vol)
        return OHLCVBar(
            time=wb.minute_epoch,
            timestamp=datetime.fromtimestamp(wb.minute_epoch, tz=timezone.utc),
            open=wb.open,
            high=wb.high,
            low=wb.low,
            close=wb.close,
            volume=bar_vol,
            exchange=wb.exchange,
            token=wb.token,
        )
