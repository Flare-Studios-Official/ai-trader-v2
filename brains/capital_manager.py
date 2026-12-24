"""Shared capital manager & single-position lock preventing double allocation across brains."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from app.paper_broker.charges import FeeSchedule, calculate_option_charges

TWO_DP = Decimal("0.01")

FEE_IN_OPT_2026_V1 = FeeSchedule(
    version="IN_OPT_2026_V1",
    stt_sell_rate=Decimal("0.0015"),
    nse_exchange_txn_rate=Decimal("0.0003553"),
)


def _q2(v: Decimal) -> Decimal:
    return v.quantize(TWO_DP, rounding=ROUND_HALF_UP)


@dataclass
class SharedPositionLock:
    """Systemwide single-position lock so NIFTY & SENSEX never allocate the same capital twice."""
    active_market: str | None = None
    active_symbol: str | None = None

    def try_acquire(self, market: str, symbol: str) -> bool:
        if self.active_market is not None:
            return False
        self.active_market = market
        self.active_symbol = symbol
        return True

    def release(self, market: str) -> None:
        if self.active_market == market:
            self.active_market = None
            self.active_symbol = None


class CapitalManager:
    """True full-balance whole-lot compounding manager (no ₹30K cap, no borrowing)."""

    def __init__(
        self,
        starting_capital: Decimal = Decimal("30000.00"),
        protected_reserve: Decimal = Decimal("0.00"),
        fee_schedule: FeeSchedule = FEE_IN_OPT_2026_V1,
        reserve_pct: Decimal = Decimal("0.00"),
    ) -> None:
        self.starting_capital = _q2(starting_capital)
        self.balance = _q2(starting_capital)
        self.protected_reserve = _q2(protected_reserve)
        self.reserve_pct = reserve_pct
        self.fee_schedule = fee_schedule
        self.lock = SharedPositionLock()

    def available_capital(self) -> Decimal:
        pct_reserve = _q2(self.balance * self.reserve_pct) if self.reserve_pct > 0 else Decimal("0.00")
        eff_reserve = max(self.protected_reserve, pct_reserve)
        return max(Decimal("0.00"), self.balance - eff_reserve)

    def calculate_whole_lots(
        self,
        entry_px: Decimal,
        lot_size: int,
        exchange: str,
        max_lots: int | None = None,
    ) -> tuple[int, Decimal]:
        avail = self.available_capital()
        cost_1 = _q2(entry_px * Decimal(lot_size))
        if cost_1 <= 0 or avail <= 0:
            return 0, Decimal("0.00")
        approx = int(avail // cost_1)
        if max_lots is not None:
            approx = min(approx, max_lots)
        for lots in range(approx, 0, -1):
            qty = lots * lot_size
            buy_chg = calculate_option_charges(entry_px, qty, "BUY", exchange, self.fee_schedule).total
            sell_chg_est = calculate_option_charges(entry_px, qty, "SELL", exchange, self.fee_schedule).total
            if _q2(entry_px * Decimal(qty)) + buy_chg + sell_chg_est <= avail:
                return lots, buy_chg
        return 0, Decimal("0.00")

    def apply_realized_pnl(self, net_pnl: Decimal) -> Decimal:
        new_bal = _q2(self.balance + net_pnl)
        if new_bal < Decimal("0.00"):
            raise ValueError(f"Negative cash balance prohibited: {new_bal}")
        self.balance = new_bal
        return self.balance
