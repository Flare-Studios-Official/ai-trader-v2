"""
Decimal-exact, whole-lot position sizing policies for AI Trader V2.

Guarantees:
- Never borrows funds; strictly protects the ₹5,000 reserved capital.
- Never allocates fractional lots.
- Supports conservative comparison against full-capital dynamic compounding.
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Tuple

from app.paper_broker.charges import ChargeBreakdown, FeeSchedule, calculate_option_charges

TWO_DP = Decimal("0.01")


def _q2(val: Decimal) -> Decimal:
    return val.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def compute_lots_by_policy(
    policy: str,
    available_capital: Decimal,
    starting_capital: Decimal,
    reserved_capital: Decimal,
    entry_price: Decimal,
    lot_size: int,
    exchange: str,
    fee_schedule: FeeSchedule | None = None,
    capital_cap_fraction: Decimal = Decimal("0.50"),
    risk_budget_fraction: Decimal = Decimal("0.10"),
    assumed_stop_fraction: Decimal = Decimal("0.25"),
) -> Tuple[int, Decimal, ChargeBreakdown]:
    """
    Policies:
    - "full_capital": max affordable whole lots using current available capital (baseline).
    - "fixed_1_lot": strictly 1 whole lot if affordable within available capital (safe testing baseline).
    - "capital_capped": at most `capital_cap_fraction` (default 50%) of available capital.
    - "risk_budget": sizes lots so `entry_price * qty * assumed_stop_fraction <= available * risk_budget_fraction`.
    - "no_compound": caps sizing capital at `min(available, starting_capital - reserved_capital)` so intraday gains do not inflate lot count.
    """
    fs = fee_schedule or FeeSchedule()
    zero_chg = calculate_option_charges(Decimal("0"), 1, "BUY", exchange, fs)
    if entry_price <= 0 or lot_size <= 0 or available_capital <= 0:
        return 0, Decimal("0.00"), zero_chg

    if policy == "fixed_1_lot":
        qty = lot_size
        cost = _q2(entry_price * Decimal(qty))
        chg = calculate_option_charges(entry_price, qty, "BUY", exchange, fs)
        if cost + chg.total <= available_capital:
            return 1, cost, chg
        return 0, Decimal("0.00"), zero_chg

    if policy == "capital_capped":
        budget = _q2(available_capital * capital_cap_fraction)
    elif policy == "no_compound":
        base_budget = max(Decimal("0.00"), starting_capital - reserved_capital)
        budget = min(available_capital, base_budget)
    elif policy == "risk_budget":
        per_lot_risk = _q2(entry_price * Decimal(lot_size) * assumed_stop_fraction)
        if per_lot_risk <= 0:
            return 0, Decimal("0.00"), zero_chg
        max_risk = _q2(available_capital * risk_budget_fraction)
        risk_lots = int(max_risk // per_lot_risk)
        if risk_lots < 1:
            return 0, Decimal("0.00"), zero_chg
        budget = min(available_capital, _q2(entry_price * Decimal(risk_lots * lot_size) * Decimal("1.05")))
    else:
        # "full_capital" baseline
        budget = available_capital

    cost_per_lot = _q2(entry_price * Decimal(lot_size))
    approx_max = int(budget // cost_per_lot) if cost_per_lot > 0 else 0
    for lots in range(approx_max, 0, -1):
        qty = lots * lot_size
        premium_cost = _q2(entry_price * Decimal(qty))
        chg = calculate_option_charges(entry_price, qty, "BUY", exchange, fs)
        if premium_cost + chg.total <= budget and premium_cost + chg.total <= available_capital:
            return lots, premium_cost, chg

    return 0, Decimal("0.00"), zero_chg
