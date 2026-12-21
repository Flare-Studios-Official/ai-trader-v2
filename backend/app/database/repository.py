"""
Supabase PostgreSQL persistence & hydration repository for AI Trader V2.

Handles:
- Account summary & ledger transaction hydration/persistence (LIVE_PAPER & REPLAY isolated)
- Open & closed positions persistence (respecting uq_one_open_position_per_mode)
- Confirmed ApexPulse signals (idempotent on idempotency_key)
- Auto Trade configuration/state persistence via system_kv
- Scheduler heartbeat persistence & lookup for honest cross-service health checks
- Replay session & checkpoint persistence (latest 15 history)
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, Optional

from app.database.store import SupabaseRestClient
from app.paper_broker.broker import LedgerTransaction, PaperBroker, PaperPosition, PaperTrade
from app.replay.engine import ReplaySessionRecord
from app.strategy.adapter import StrategySignal
from app.trading.auto_trade import AutoTradeManager, AutoTradeState

logger = logging.getLogger(__name__)


class SupabaseRepository:
    """Server-only repository wrapping SupabaseRestClient with restart recovery."""

    def __init__(self, db: SupabaseRestClient) -> None:
        self.db = db

    @property
    def enabled(self) -> bool:
        return self.db.enabled

    async def hydrate_broker(self, broker: PaperBroker) -> None:
        """Restore LIVE_PAPER and REPLAY account states, open positions, and recent trades from Supabase."""
        if not self.enabled:
            return
        try:
            accounts = await self.db.select("paper_accounts", {"select": "*"})
            for row in accounts:
                mode = row.get("account_mode")
                if mode not in ("LIVE_PAPER", "REPLAY"):
                    continue
                acct = broker.get_account(mode)
                acct.starting_capital = Decimal(str(row.get("starting_capital", "30000.00")))
                acct.reserved_capital = Decimal(str(row.get("reserved_capital", "5000.00")))
                acct.current_balance = Decimal(str(row.get("current_balance", "30000.00")))
                acct.realized_pnl = Decimal(str(row.get("realized_pnl", "0.00")))
                acct.total_charges = Decimal(str(row.get("total_charges", "0.00")))
                acct.winning_trades = int(row.get("winning_trades", 0))
                acct.losing_trades = int(row.get("losing_trades", 0))
                acct.total_trades = int(row.get("total_trades", 0))
                acct.updated_at = row.get("updated_at")

            positions = await self.db.select("positions", {"select": "*", "order": "entry_time.desc", "limit": "200"})
            for row in positions:
                mode = row.get("account_mode")
                if mode not in ("LIVE_PAPER", "REPLAY"):
                    continue
                acct = broker.get_account(mode)
                acct.processed_keys.add(str(row.get("idempotency_key", "")))
                status = row.get("status")
                if status in ("OPEN", "CLOSING", "EXIT_PENDING") and acct.open_position is None:
                    acct.open_position = PaperPosition(
                        id=str(row["id"]),
                        account_mode=mode,
                        market=str(row["market"]),
                        exchange=str(row["exchange"]),
                        option_symbol=str(row["option_symbol"]),
                        option_token=str(row["option_token"]),
                        option_type=str(row["option_type"]),
                        strike_price=int(float(str(row["strike_price"]))),
                        expiry_date=str(row["expiry_date"]),
                        lots=int(row["lots"]),
                        lot_size=int(row["lot_size"]),
                        quantity=int(row["quantity"]),
                        entry_price=Decimal(str(row["entry_price"])),
                        current_price=Decimal(str(row["current_price"])),
                        entry_charges=Decimal(str(row.get("entry_charges", "0.00"))),
                        charges=Decimal(str(row.get("total_charges", "0.00"))),
                        entry_time=str(row["entry_time"]),
                        updated_at=str(row["updated_at"]),
                        status=str(status),
                        idempotency_key=str(row.get("idempotency_key", "")),
                        fee_version=str(row.get("fee_version", "IN_OPT_2025_V1")),
                    )
                elif status == "CLOSED":
                    acct.trades.append(
                        PaperTrade(
                            id=str(row["id"]),
                            account_mode=mode,
                            market=str(row["market"]),
                            option_symbol=str(row["option_symbol"]),
                            option_type=str(row["option_type"]),
                            strike_price=int(float(str(row["strike_price"]))),
                            expiry_date=str(row["expiry_date"]),
                            lots=int(row["lots"]),
                            lot_size=int(row["lot_size"]),
                            quantity=int(row["quantity"]),
                            entry_time=str(row["entry_time"]),
                            exit_time=str(row.get("exit_time") or row["updated_at"]),
                            entry_price=Decimal(str(row["entry_price"])),
                            exit_price=Decimal(str(row.get("exit_price") or row["current_price"])),
                            gross_pnl=Decimal(str(row.get("gross_pnl") or "0.00")),
                            charges=Decimal(str(row.get("total_charges") or "0.00")),
                            net_pnl=Decimal(str(row.get("net_pnl") or "0.00")),
                            result=str(row.get("result") or "BREAKEVEN"),
                            status="FORCE_CLOSED" if "FORCE" in str(row.get("exit_reason") or "") else "COMPLETED",
                            exit_reason=str(row.get("exit_reason") or ""),
                            fee_version=str(row.get("fee_version") or "IN_OPT_2025_V1"),
                            replay_session_id=row.get("replay_session_id"),
                        )
                    )

            txns = await self.db.select("transactions", {"select": "*", "order": "timestamp.asc", "limit": "500"})
            if txns:
                for mode in ("LIVE_PAPER", "REPLAY"):
                    mode_txns = [t for t in txns if t.get("account_mode") == mode]
                    if mode_txns:
                        broker.get_account(mode).transactions = [
                            LedgerTransaction(
                                id=str(t["id"]),
                                account_mode=mode,
                                timestamp=str(t["timestamp"]),
                                type=str(t["type"]),
                                description=str(t["description"]),
                                amount=Decimal(str(t["amount"])),
                                balance_after=Decimal(str(t["balance_after"])),
                                market=t.get("market"),
                                trade_id=t.get("trade_id"),
                            )
                            for t in mode_txns
                        ]
        except Exception:
            logger.exception("Failed hydrating broker state from Supabase")

    async def persist_account(self, broker: PaperBroker, mode: str) -> None:
        if not self.enabled:
            return
        a = broker.get_account(mode)
        await self.db.upsert(
            "paper_accounts",
            {
                "account_mode": mode,
                "starting_capital": str(a.starting_capital),
                "reserved_capital": str(a.reserved_capital),
                "current_balance": str(a.current_balance),
                "realized_pnl": str(a.realized_pnl),
                "total_charges": str(a.total_charges),
                "winning_trades": a.winning_trades,
                "losing_trades": a.losing_trades,
                "total_trades": a.total_trades,
                "real_trading_enabled": False,
                "updated_at": a.updated_at or datetime.now(timezone.utc).isoformat(),
            },
            on_conflict="account_mode",
        )

    async def persist_position(self, pos: PaperPosition) -> None:
        if not self.enabled:
            return
        await self.db.upsert(
            "positions",
            {
                "id": pos.id,
                "account_mode": pos.account_mode,
                "market": pos.market,
                "exchange": pos.exchange,
                "option_symbol": pos.option_symbol,
                "option_token": pos.option_token,
                "option_type": pos.option_type,
                "strike_price": str(pos.strike_price),
                "expiry_date": pos.expiry_date,
                "lots": pos.lots,
                "lot_size": pos.lot_size,
                "quantity": pos.quantity,
                "entry_price": str(pos.entry_price),
                "current_price": str(pos.current_price),
                "entry_charges": str(pos.entry_charges),
                "total_charges": str(pos.charges),
                "status": pos.status,
                "fee_version": pos.fee_version,
                "idempotency_key": pos.idempotency_key,
                "entry_time": pos.entry_time,
                "updated_at": pos.updated_at,
            },
            on_conflict="id",
        )

    async def persist_closed_trade(self, trade: PaperTrade, exchange: str, token: str, idempotency_key: str) -> None:
        if not self.enabled:
            return
        await self.db.upsert(
            "positions",
            {
                "id": trade.id,
                "account_mode": trade.account_mode,
                "market": trade.market,
                "exchange": exchange,
                "option_symbol": trade.option_symbol,
                "option_token": token,
                "option_type": trade.option_type,
                "strike_price": str(trade.strike_price),
                "expiry_date": trade.expiry_date,
                "lots": trade.lots,
                "lot_size": trade.lot_size,
                "quantity": trade.quantity,
                "entry_price": str(trade.entry_price),
                "current_price": str(trade.exit_price),
                "exit_price": str(trade.exit_price),
                "total_charges": str(trade.charges),
                "gross_pnl": str(trade.gross_pnl),
                "net_pnl": str(trade.net_pnl),
                "status": "CLOSED",
                "result": trade.result,
                "exit_reason": trade.exit_reason,
                "fee_version": trade.fee_version,
                "idempotency_key": idempotency_key,
                "replay_session_id": trade.replay_session_id,
                "entry_time": trade.entry_time,
                "exit_time": trade.exit_time,
                "updated_at": trade.exit_time,
            },
            on_conflict="id",
        )

    async def persist_transaction(self, txn: LedgerTransaction) -> None:
        if not self.enabled:
            return
        await self.db.upsert(
            "transactions",
            {
                "id": txn.id,
                "account_mode": txn.account_mode,
                "timestamp": txn.timestamp,
                "type": txn.type,
                "description": txn.description,
                "market": txn.market,
                "trade_id": txn.trade_id,
                "amount": str(txn.amount),
                "balance_after": str(txn.balance_after),
                "idempotency_key": txn.id,
            },
            on_conflict="id",
        )

    async def persist_signal(self, sig: StrategySignal, account_mode: str = "LIVE_PAPER") -> None:
        if not self.enabled:
            return
        await self.db.upsert(
            "strategy_signals",
            {
                "idempotency_key": sig.idempotency_key,
                "account_mode": account_mode,
                "market": sig.market,
                "strategy_version": sig.strategy_version,
                "strategy_sha256": sig.strategy_sha256,
                "action": sig.action,
                "option_type": sig.option_type,
                "candle_time": sig.candle_time_utc,
                "close_price": str(sig.close_price),
                "trend_dir": sig.trend_dir,
                "quality_score": sig.quality_score,
                "validity": "VALID",
                "metadata": sig.raw_values,
            },
            on_conflict="idempotency_key",
        )

    async def persist_auto_trade_state(self, state: AutoTradeState) -> None:
        if not self.enabled:
            return
        await self.db.upsert(
            "system_kv",
            {
                "key": "auto_trade_state",
                "value": {
                    "enabled": state.enabled,
                    "state": state.state,
                    "policy": state.policy,
                    "active_market": state.active_market,
                    "configured_markets": state.configured_markets,
                    "next_eligible_session": state.next_eligible_session,
                    "status_message": state.status_message,
                    "updated_at": state.updated_at,
                },
                "updated_at": datetime.now(timezone.utc).isoformat(),
            },
            on_conflict="key",
        )

    async def hydrate_auto_trade_state(self, manager: AutoTradeManager) -> None:
        if not self.enabled:
            return
        rows = await self.db.select("system_kv", {"key": "eq.auto_trade_state", "select": "value"})
        if not rows or not isinstance(rows[0].get("value"), dict):
            return
        val = rows[0]["value"]
        manager.state = AutoTradeState(
            enabled=bool(val.get("enabled", False)),
            state=str(val.get("state", "OFF")),
            policy=val.get("policy"),
            active_market=val.get("active_market"),
            configured_markets=list(val.get("configured_markets") or []),
            next_eligible_session=val.get("next_eligible_session"),
            status_message=str(val.get("status_message", "")),
            updated_at=val.get("updated_at"),
        )

    async def load_latest_heartbeat(self) -> Optional[Dict[str, Any]]:
        if not self.enabled:
            return None
        try:
            rows = await self.db.select(
                "engine_heartbeats",
                {"select": "*", "order": "updated_at.desc", "limit": "1"},
            )
            return rows[0] if rows else None
        except Exception:
            return None

    async def persist_replay_session(self, session: ReplaySessionRecord) -> None:
        if not self.enabled:
            return
        await self.db.upsert(
            "replay_sessions",
            {
                "id": session.id,
                "session_key": session.session_key,
                "trading_date": session.trading_date,
                "state": session.state,
                "progress_percent": session.progress_percent,
                "scheduled_for_ist": session.scheduled_for_ist,
                "overall_data_quality": {
                    "status": session.overall_data_quality.status,
                    "underlying_data_verified": session.overall_data_quality.underlying_data_verified,
                    "option_data_verified": session.overall_data_quality.option_data_verified,
                    "coverage_percent": str(session.overall_data_quality.coverage_percent),
                    "missing_contracts": session.overall_data_quality.missing_contracts,
                    "warnings": session.overall_data_quality.warnings,
                    "provider_errors": session.overall_data_quality.provider_errors,
                },
                "total_trades": session.total_trades,
                "net_pnl": str(session.net_pnl),
                "errors": session.errors,
                "warnings": session.warnings,
                "checkpoints": session.checkpoints,
                "started_at": session.started_at,
                "completed_at": session.completed_at,
            },
            on_conflict="id",
        )
