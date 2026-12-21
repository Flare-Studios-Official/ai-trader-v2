from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import List, Optional, Protocol


@dataclass(frozen=True)
class OHLCVBar:
    time: int
    timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal = Decimal("0")
    open_interest: Optional[int] = None
    exchange: Optional[str] = None
    token: Optional[str] = None


@dataclass(frozen=True)
class MarketQuote:
    market: str
    exchange: str
    token: str
    trading_symbol: str
    ltp: Decimal
    open: Optional[Decimal]
    high: Optional[Decimal]
    low: Optional[Decimal]
    previous_close: Optional[Decimal]
    net_change: Optional[Decimal]
    percent_change: Optional[Decimal]
    volume: Decimal
    open_interest: Optional[int]
    received_at: datetime
    exchange_feed_time: Optional[datetime] = None


@dataclass(frozen=True)
class OptionContract:
    underlying: str
    symbol: str
    token: str
    exchange: str
    expiry_raw: str
    expiry_date: str
    strike: Decimal
    option_type: str
    lot_size: int
    tick_size: Decimal = Decimal("0.05")
    instrument_type: str = "OPTIDX"


@dataclass
class SeriesValidationReport:
    valid: bool
    expected_bars: int
    actual_bars: int
    coverage_pct: Decimal
    dropped_duplicates: int = 0
    dropped_out_of_order: int = 0
    future_bars: int = 0
    invalid_ohlc_bars: int = 0
    non_positive_bars: int = 0
    max_gap_bars: int = 0
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)


class MarketDataProvider(Protocol):
    async def get_live_quote(self, exchange: str, token: str, market: str) -> MarketQuote: ...
    async def get_historical_1m_candles(
        self, exchange: str, token: str, from_dt_utc: datetime, to_dt_utc: datetime
    ) -> List[OHLCVBar]: ...
    async def fetch_option_contracts(self, underlying: str) -> List[OptionContract]: ...
