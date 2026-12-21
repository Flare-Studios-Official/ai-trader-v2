from __future__ import annotations

from decimal import ROUND_FLOOR, Decimal
from typing import List, Optional

from app.calendar.exchange_calendar import MARKET_STRIKE_STEP
from app.market_data.models import OptionContract


def compute_atm_strike(underlying: str, spot_price: Decimal) -> int:
    """Round spot price to the nearest exchange strike step (deterministic half-up)."""
    step = Decimal(MARKET_STRIKE_STEP.get(underlying, 100))
    return int(((spot_price / step) + Decimal("0.5")).to_integral_value(rounding=ROUND_FLOOR) * step)


def select_near_atm_option_contract(
    contracts: List[OptionContract],
    underlying: str,
    option_type: str,
    spot_price: Decimal,
    trade_date_iso: str,
) -> Optional[OptionContract]:
    if option_type not in ("CE", "PE"):
        raise ValueError(f"Invalid option type: {option_type}")

    eligible = [
        c
        for c in contracts
        if c.underlying == underlying
        and c.option_type == option_type
        and c.expiry_date >= trade_date_iso
        and c.lot_size > 0
        and bool(c.token)
    ]
    if not eligible:
        return None

    atm = Decimal(compute_atm_strike(underlying, spot_price))
    eligible.sort(
        key=lambda c: (
            c.expiry_date,
            abs(c.strike - atm),
            c.strike,
            c.symbol,
        )
    )
    return eligible[0]
