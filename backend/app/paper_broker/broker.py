from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, List, Optional, Tuple

from app.config import LOCKED_RESERVED_CAPITAL_INR, LOCKED_STARTING_CAPITAL_INR
from app.market_data.models import OptionContract
from app.paper_broker.charges import ChargeBreakdown, FeeSchedule, calculate_option_charges
from app.paper_broker.sizing import compute_lots_by_policy

TWO_DP = Decimal("0.01")


def _q2(value: Decimal) -> Decimal:
    return value.quantize(TWO_DP, rounding=ROUND_HALF_UP)


@dataclass
class PaperPosition:
    id: str
    account_mode: str  # "LIVE_PAPER" | "REPLAY"
    market: str
    exchange: str
    option_symbol: str
    option_token: str
    option_type: str  # "CE" | "PE"
    strike_price: int
    expiry_date: str
    lots: int
    lot_size: int
    quantity: int
    entry_price: Decimal
    current_price: Decimal
    entry_charges: Decimal
    charges: Decimal
    entry_time: str
    updated_at: str
    status: str = "OPEN"  # OPEN | CLOSED
    idempotency_key: str = ""
    fee_version: str = "IN_OPT_2025_V1"

    @property
    def margin_used(self) -> Decimal:
        return _q2(self.entry_price * Decimal(self.quantity))

    @property
    def unrealized_pnl(self) -> Decimal:
        return _q2((self.current_price - self.entry_price) * Decimal(self.quantity))


@dataclass
class PaperTrade:
    id: str
    account_mode: str
    market: str
    option_symbol: str
    option_type: str
    strike_price: int
    expiry_date: str
    lots: int
    lot_size: int
    quantity: int
    entry_time: str
    exit_time: str
    entry_price: Decimal
    exit_price: Decimal
    gross_pnl: Decimal
    charges: Decimal
    net_pnl: Decimal
    result: str  # "WIN" | "LOSS" | "BREAKEVEN"
    status: str  # "COMPLETED" | "FORCE_CLOSED"
    exit_reason: str
    fee_version: str
    replay_session_id: Optional[str] = None


@dataclass
class LedgerTransaction:
    id: str
    account_mode: str
    timestamp: str
    type: str  # INITIAL_CAPITAL | TRADE_ENTRY_MARGIN | TRADE_EXIT_PNL | CHARGES
    description: str
    amount: Decimal
    balance_after: Decimal
    market: Optional[str] = None
    trade_id: Optional[str] = None


@dataclass
class BrokerAccountState:
    account_mode: str
    starting_capital: Decimal = LOCKED_STARTING_CAPITAL_INR
    reserved_capital: Decimal = LOCKED_RESERVED_CAPITAL_INR
    current_balance: Decimal = LOCKED_STARTING_CAPITAL_INR
    realized_pnl: Decimal = Decimal("0.00")
    total_charges: Decimal = Decimal("0.00")
    winning_trades: int = 0
    losing_trades: int = 0
    total_trades: int = 0
    open_position: Optional[PaperPosition] = None
    trades: List[PaperTrade] = field(default_factory=list)
    transactions: List[LedgerTransaction] = field(default_factory=list)
    processed_keys: set[str] = field(default_factory=set)
    updated_at: Optional[str] = None

    @property
    def margin_locked(self) -> Decimal:
        if self.open_position is None:
            return Decimal("0.00")
        return self.open_position.margin_used

    @property
    def available_capital(self) -> Decimal:
        avail = self.current_balance - self.reserved_capital - self.margin_locked
        return _q2(max(Decimal("0.00"), avail))

    @property
    def unrealized_pnl(self) -> Decimal:
        if self.open_position is None:
            return Decimal("0.00")
        return self.open_position.unrealized_pnl

    @property
    def win_rate_percent(self) -> Optional[Decimal]:
        if self.total_trades <= 0:
            return None
        return _q2((Decimal(self.winning_trades) * Decimal("100")) / Decimal(self.total_trades))


class PaperBroker:
    """
    Decimal-safe, strictly isolated paper broker for LIVE_PAPER and REPLAY accounts.

    Enforces:
    - ₹30,000 initial capital & ₹5,000 reserve per account
    - Whole-lot sizing only (never fractional lots, never borrows)
    - Realized profits compound; unrealized profits do NOT expand buying power
    - Strictly max 1 open position system-wide per account mode
    - Strict idempotency preventing duplicate fills on retry
    - Zero arbitrary daily loss limit or daily trade-count cap
    """

    def __init__(
        self,
        fee_schedule: Optional[FeeSchedule] = None,
        sizing_policy: str = "full_capital",
    ) -> None:
        self.fee_schedule = fee_schedule or FeeSchedule()
        self.sizing_policy = sizing_policy
        self.accounts: Dict[str, BrokerAccountState] = {
            "LIVE_PAPER": self._new_account("LIVE_PAPER"),
            "REPLAY": self._new_account("REPLAY"),
        }

    def _new_account(self, mode: str) -> BrokerAccountState:
        now = datetime.now(timezone.utc).isoformat()
        state = BrokerAccountState(account_mode=mode, updated_at=now)
        state.transactions.append(
            LedgerTransaction(
                id=f"txn-{uuid.uuid4().hex[:12]}",
                account_mode=mode,
                timestamp=now,
                type="INITIAL_CAPITAL",
                description=f"Initial virtual paper capital ({mode})",
                amount=LOCKED_STARTING_CAPITAL_INR,
                balance_after=LOCKED_STARTING_CAPITAL_INR,
            )
        )
        return state

    def reset_replay_account(self) -> BrokerAccountState:
        """Reset only REPLAY account for a fresh replay session. Never touches LIVE_PAPER."""
        self.accounts["REPLAY"] = self._new_account("REPLAY")
        return self.accounts["REPLAY"]

    def get_account(self, mode: str) -> BrokerAccountState:
        if mode not in self.accounts:
            raise ValueError(f"Unsupported account mode: {mode}")
        return self.accounts[mode]

    def calculate_whole_lots(
        self,
        account_mode: str,
        entry_price: Decimal,
        lot_size: int,
        exchange: str,
    ) -> Tuple[int, Decimal, ChargeBreakdown]:
        """Compute affordable whole lots according to `self.sizing_policy` without borrowing."""
        acct = self.get_account(account_mode)
        return compute_lots_by_policy(
            policy=self.sizing_policy,
            available_capital=acct.available_capital,
            starting_capital=acct.starting_capital,
            reserved_capital=acct.reserved_capital,
            entry_price=entry_price,
            lot_size=lot_size,
            exchange=exchange,
            fee_schedule=self.fee_schedule,
        )

    def open_position(
        self,
        account_mode: str,
        contract: OptionContract,
        entry_price: Decimal,
        idempotency_key: str,
        entry_time_utc: Optional[str] = None,
    ) -> Tuple[Optional[PaperPosition], str]:
        acct = self.get_account(account_mode)

        if idempotency_key in acct.processed_keys:
            return None, "DUPLICATE_SIGNAL_IGNORED"
        if acct.open_position is not None:
            return None, "MAX_ONE_OPEN_POSITION_REACHED"
        if entry_price <= 0:
            return None, "INVALID_OPTION_PRICE"

        lots, _premium_cost, entry_charges = self.calculate_whole_lots(
            account_mode=account_mode,
            entry_price=entry_price,
            lot_size=contract.lot_size,
            exchange=contract.exchange,
        )
        if lots < 1:
            return None, "INSUFFICIENT_AVAILABLE_CAPITAL"

        now = entry_time_utc or datetime.now(timezone.utc).isoformat()
        qty = lots * contract.lot_size
        pos = PaperPosition(
            id=f"pos-{uuid.uuid4().hex[:12]}",
            account_mode=account_mode,
            market=contract.underlying,
            exchange=contract.exchange,
            option_symbol=contract.symbol,
            option_token=contract.token,
            option_type=contract.option_type,
            strike_price=int(contract.strike),
            expiry_date=contract.expiry_date,
            lots=lots,
            lot_size=contract.lot_size,
            quantity=qty,
            entry_price=_q2(entry_price),
            current_price=_q2(entry_price),
            entry_charges=entry_charges.total,
            charges=entry_charges.total,
            entry_time=now,
            updated_at=now,
            status="OPEN",
            idempotency_key=idempotency_key,
            fee_version=entry_charges.fee_version,
        )

        # Deduct entry charges immediately from balance (margin remains reserved via open_position)
        acct.current_balance = _q2(acct.current_balance - entry_charges.total)
        acct.total_charges = _q2(acct.total_charges + entry_charges.total)
        acct.open_position = pos
        acct.processed_keys.add(idempotency_key)
        acct.updated_at = now

        acct.transactions.append(
            LedgerTransaction(
                id=f"txn-{uuid.uuid4().hex[:12]}",
                account_mode=account_mode,
                timestamp=now,
                type="CHARGES",
                description=f"Entry charges — {contract.symbol} ({lots} lot)",
                amount=-entry_charges.total,
                balance_after=acct.current_balance,
                market=contract.underlying,
                trade_id=pos.id,
            )
        )
        return pos, "OPENED"

    def close_position(
        self,
        account_mode: str,
        exit_price: Decimal,
        exit_reason: str,
        force_closed: bool = False,
        exit_time_utc: Optional[str] = None,
        replay_session_id: Optional[str] = None,
    ) -> Tuple[Optional[PaperTrade], str]:
        acct = self.get_account(account_mode)
        pos = acct.open_position
        if pos is None:
            return None, "NO_OPEN_POSITION"
        if exit_price <= 0:
            return None, "INVALID_EXIT_PRICE"

        now = exit_time_utc or datetime.now(timezone.utc).isoformat()
        exit_price_q = _q2(exit_price)
        gross_pnl = _q2((exit_price_q - pos.entry_price) * Decimal(pos.quantity))
        exit_charges = calculate_option_charges(
            exit_price_q, pos.quantity, "SELL", pos.exchange, self.fee_schedule
        )
        total_trade_charges = _q2(pos.entry_charges + exit_charges.total)
        net_pnl = _q2(gross_pnl - total_trade_charges)

        # Balance already had entry_charges deducted on open; now apply gross_pnl and exit_charges
        acct.current_balance = _q2(acct.current_balance + gross_pnl - exit_charges.total)
        acct.realized_pnl = _q2(acct.realized_pnl + net_pnl)
        acct.total_charges = _q2(acct.total_charges + exit_charges.total)
        acct.total_trades += 1
        if net_pnl > 0:
            acct.winning_trades += 1
            result = "WIN"
        elif net_pnl < 0:
            acct.losing_trades += 1
            result = "LOSS"
        else:
            result = "BREAKEVEN"

        trade = PaperTrade(
            id=f"trd-{uuid.uuid4().hex[:12]}",
            account_mode=account_mode,
            market=pos.market,
            option_symbol=pos.option_symbol,
            option_type=pos.option_type,
            strike_price=pos.strike_price,
            expiry_date=pos.expiry_date,
            lots=pos.lots,
            lot_size=pos.lot_size,
            quantity=pos.quantity,
            entry_time=pos.entry_time,
            exit_time=now,
            entry_price=pos.entry_price,
            exit_price=exit_price_q,
            gross_pnl=gross_pnl,
            charges=total_trade_charges,
            net_pnl=net_pnl,
            result=result,
            status="FORCE_CLOSED" if force_closed else "COMPLETED",
            exit_reason=exit_reason,
            fee_version=pos.fee_version,
            replay_session_id=replay_session_id,
        )

        acct.transactions.append(
            LedgerTransaction(
                id=f"txn-{uuid.uuid4().hex[:12]}",
                account_mode=account_mode,
                timestamp=now,
                type="TRADE_EXIT_PNL",
                description=f"Gross P&L — {pos.option_symbol} ({exit_reason})",
                amount=gross_pnl,
                balance_after=_q2(acct.current_balance + exit_charges.total),
                market=pos.market,
                trade_id=trade.id,
            )
        )
        acct.transactions.append(
            LedgerTransaction(
                id=f"txn-{uuid.uuid4().hex[:12]}",
                account_mode=account_mode,
                timestamp=now,
                type="CHARGES",
                description=f"Exit charges — {pos.option_symbol}",
                amount=-exit_charges.total,
                balance_after=acct.current_balance,
                market=pos.market,
                trade_id=trade.id,
            )
        )

        acct.open_position = None
        acct.trades.insert(0, trade)
        acct.updated_at = now
        return trade, "CLOSED"
