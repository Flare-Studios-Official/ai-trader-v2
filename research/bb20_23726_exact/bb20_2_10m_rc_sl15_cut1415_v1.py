"""
IMMUTABLE EXPERIMENTAL REFERENCE: BB20_2_10M_RC_SL15_CUT1415_V1 (+₹23,726.52).

Exact, unchanged preservation of candidate `E_RC_sl15_cut1415` from `validate_23726_brain.py`
(SHA-256: 3307F16BD90B0118F7D0F1A77D80DF0D7BEAE0A016BB185497C6096AC9BB0854).

DO NOT modify parameters, entry conditions, strike selection, lot sizing, stop-loss,
cutoff time, exit logic, or fee assumptions in this module.
DO NOT promote to production `main` without independent forward paper validation.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional, Tuple

from app.calendar.exchange_calendar import IST
from app.paper_broker.charges import ChargeBreakdown, FeeSchedule, calculate_option_charges
from app.strategy.bollinger_10m import Bollinger20x2x10mBrain

TWO_DP = Decimal("0.01")

REF_STRATEGY_ID = "BB20_2_10M_RC_SL15_CUT1415_V1"
REF_TIMEFRAME = "10m"
REF_BB_PERIOD = 20
REF_BB_MULT = 2.0
REF_STDDEV_TYPE = "population"
REF_STARTING_CAPITAL_INR = Decimal("30000.00")
REF_RESERVED_CAPITAL_INR = Decimal("5000.00")
REF_ENTRY_CUTOFF_HHMM_IST = "14:15"  # Inclusive: signals at or before 14:15 IST allowed
REF_STOP_LOSS_PCT = Decimal("0.15")  # 15% below entry_px; gap-through fills at bar.open
REF_FORCE_CLOSE_IST = "15:20"
REF_SLIPPAGE_BPS = Decimal("10")
REF_FEE_VERSION = "IN_OPT_2025_V1"


def _q2(val: Decimal) -> Decimal:
    return val.quantize(TWO_DP, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class ExactStopFill:
    triggered: bool
    gap_through: bool
    raw_fill_price: Optional[Decimal]
    reason: str


def is_entry_allowed_cutoff_1415_ist(signal_epoch: int) -> bool:
    """
    Exact cutoff semantics from `validate_23726_brain._filter_late_cutoff`:
    Checks `signal_timestamp` in IST; allows strictly `<= 14:15` (inclusive).
    """
    dt = datetime.fromtimestamp(signal_epoch, tz=IST)
    return (dt.hour * 60 + dt.minute) <= (14 * 60 + 15)


def compute_realized_compounding_lots(
    balance: Decimal,
    cumulative_realized_pnl: Decimal,
    entry_price: Decimal,
    lot_size: int,
    exchange: str,
    starting_capital: Decimal = REF_STARTING_CAPITAL_INR,
    reserved_capital: Decimal = REF_RESERVED_CAPITAL_INR,
    fee_schedule: Optional[FeeSchedule] = None,
) -> Tuple[int, ChargeBreakdown]:
    """
    Exact realized-profit compounding sizing from `validate_23726_brain.simulate_realistic`:
    - Protects ₹5,000 reserved capital strictly.
    - Budget = min(available, max(0, (starting - reserve) + cumulative_realized_pnl)).
    - Never sizes from unrealized gains; whole lots only; never borrows.
    """
    fs = fee_schedule or FeeSchedule()
    zero_chg = calculate_option_charges(Decimal("0"), 1, "BUY", exchange, fs)
    available = max(Decimal("0.00"), balance - reserved_capital)
    if entry_price <= 0 or lot_size <= 0 or available <= 0:
        return 0, zero_chg

    base = max(Decimal("0.00"), starting_capital - reserved_capital)
    budget = min(available, max(Decimal("0.00"), base + cumulative_realized_pnl))
    cost_per_lot = _q2(entry_price * Decimal(lot_size))
    approx = int(budget // cost_per_lot) if cost_per_lot > 0 else 0
    for lots in range(approx, 0, -1):
        qty = lots * lot_size
        chg = calculate_option_charges(entry_price, qty, "BUY", exchange, fs)
        total_req = _q2(entry_price * Decimal(qty)) + chg.total
        if total_req <= budget and total_req <= available:
            return lots, chg
    return 0, zero_chg


def compute_stop_price_15pct(entry_price: Decimal) -> Decimal:
    return _q2(entry_price * (Decimal("1") - REF_STOP_LOSS_PCT))


def evaluate_gap_through_stop_15pct(
    bar_open: Decimal,
    bar_low: Decimal,
    stop_price: Decimal,
) -> ExactStopFill:
    """
    Realistic long-option stop-loss execution:
    - If next bar opens <= stop_price: fills at adverse `bar_open` (gap-through).
    - Else if bar_low <= stop_price: fills at `stop_price`.
    - Sell-side slippage is applied separately on top of `raw_fill_price`.
    """
    if bar_open <= stop_price:
        return ExactStopFill(True, True, bar_open, "SL_GAP_FILL_15PCT")
    if bar_low <= stop_price:
        return ExactStopFill(True, False, stop_price, "SL_15PCT")
    return ExactStopFill(False, False, None, "HOLD")


def build_reference_brain(market: str = "NIFTY", account_mode: str = "REPLAY") -> Bollinger20x2x10mBrain:
    """Exact Bollinger(20, 2.0, population stddev) 10m signal generator."""
    return Bollinger20x2x10mBrain(
        market=market,
        account_mode=account_mode,
        period=REF_BB_PERIOD,
        mult=REF_BB_MULT,
    )
