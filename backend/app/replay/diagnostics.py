"""
Trade excursion diagnostics (MAE / MFE) for long option positions (CE/PE).
Used strictly for measurement before testing any stop-loss variant.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Sequence, Tuple

from app.market_data.models import OHLCVBar


def excursions(entry_price: Decimal, bars: Sequence[OHLCVBar]) -> Tuple[Decimal, Decimal]:
    """
    Long option only (we always buy CE or PE).
    bars: actual option candles from the entry candle through the exit candle, inclusive.
    Returns (MAE, MFE) as price deltas: MAE <= 0 (adverse), MFE >= 0 (favourable).
    """
    if not bars:
        return Decimal("0"), Decimal("0")
    low = min(Decimal(str(b.low)) for b in bars)
    high = max(Decimal(str(b.high)) for b in bars)
    return min(Decimal("0"), low - entry_price), max(Decimal("0"), high - entry_price)
