"""
Supabase PostgreSQL persistence & hydration repository for AI Trader V2.

Fixes implemented from the Master Forensic Audit:
- P0-2: Auto Trade state uses `account_settings` (id=1) as the SOLE source of truth.
- P0-4: Fail-closed hydration — NEVER swallows DB read errors, and gates `persist_account()`
        on `_hydrated == True` so an un-hydrated ₹30,000 broker can NEVER overwrite stored funds.
- P0-3: `persist_closed_trade()` closes the existing position row by ID (no stale OPEN rows).
- P1-14: Durable decision logging to `audit_log`.
- P1-15/P1-16: Full pagination on positions/transactions + batch transaction persistence.
- P1-17: Adapter state persistence/restoration via `system_kv` (`adapter_state:{market}`).
- P1-18: Sanitizes NaN/Inf floats to None before JSON serialization in `persist_signal()`.
"""
from __future__ import annotations

import logging
import math
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

from app.database.store import SupabaseRestClient
from app.paper_broker.broker import LedgerTransaction, PaperBroker, PaperPosition, PaperTrade
from app.replay.engine import ReplaySessionRecord
from app.strategy.adapter import StrategySignal
from app.trading.auto_trade import AutoTradeManager, AutoTradeState

logger = logging.getLogger(__name__)


def _sanitize_json_value(value: Any) -> Any:
    """Replace non-JSON-compliant NaN / Infinity floats with None recursively (P1-18)."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {k: _sanitize_json_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_sanitize_json_value(v) for v in value]
    return value


class SupabaseRepository:
    """Server-only repository wrapping SupabaseRestClient with fail-closed restart recovery."""

    def __init__(self, db: SupabaseRestClient) -> None:
        self.db = db
        self._hydrated: bool = False

    @property
    def enabled(self) -> bool:
        return self.db.enabled

    @property
    def is_hydrated(self) -> bool:
        return self._hydrated

    async def _select_all(
        self,
        table: str,
        base_params: Dict[str, str],
        page_size: int = 500,
        max_rows: int = 10000,
    ) -> List[Dict[str, Any]]:
        """Paginate PostgREST selects cleanly using limit/offset (P1-16)."""
        all_rows: List[Dict[str, Any]] = []
        offset = 0
        while offset < max_rows:
            params = {**base_params, "limit": str(page_size), "offset": str(offset)}
            batch = await self.db.select(table, params)
            if not batch:
                break
            all_rows.extend(batch)
            if len(batch) < page_size:
                break
            offset += page_size
        return all_rows

    async def hydrate_broker(self, broker: PaperBroker) -> None:
        """
        Restore LIVE_PAPER and REPLAY account states, open positions, trades, and transactions.
        FAIL-CLOSED (P0-4): raises on any DB error and leaves `_hydrated = False` so the caller
        cannot overwrite stored balances with an un-hydrated ₹30,000 default broker.
        """
        if not self.enabled:
            return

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

        # Reset in-memory lists before populating from authoritative DB rows
        for mode in ("LIVE_PAPER", "REPLAY"):
            acct = broker.get_account(mode)
            acct.open_position = None
            acct.trades = []
            acct.processed_keys = set()

        positions = await self._select_all("positions", {"select": "*", "order": "entry_time.desc"})
        for row in positions:
            mode = row.get("account_mode")
            if mode not in ("LIVE_PAPER", "REPLAY"):
                continue
            acct = broker.get_account(mode)
            if row.get("idempotency_key"):
                acct.processed_keys.add(str(row["idempotency_key"]))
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

        # Read newest-first paginated, then reverse to chronological ascending order (P1-15/P1-16)
        txns = await self._select_all("transactions", {"select": "*", "order": "timestamp.desc"})
        if txns:
            txns_chrono = list(reversed(txns))
            for mode in ("LIVE_PAPER", "REPLAY"):
                mode_txns = [t for t in txns_chrono if t.get("account_mode") == mode]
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

        self._hydrated = True

    async def persist_account(self, broker: PaperBroker, mode: str) -> None:
        if not self.enabled:
            return
        if not self._hydrated:
            raise RuntimeError("Refusing to persist account state from an un-hydrated broker (P0-4 safety guard).")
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

    async def persist_closed_trade(
        self,
        trade: PaperTrade,
        exchange: str,
        token: str,
        idempotency_key: str,
        position_id: Optional[str] = None,
    ) -> None:
        """Persist closed trade & close the original OPEN position row by ID (P0-3)."""
        if not self.enabled:
            return
        row_id = position_id or trade.id
        await self.db.upsert(
            "positions",
            {
                "id": row_id,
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
        await self.persist_transactions([txn])

    async def persist_transactions(self, txns: List[LedgerTransaction]) -> None:
        """Batch-persist every ledger transaction generated in a tick (P1-15)."""
        if not self.enabled or not txns:
            return
        payload = [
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
            }
            for txn in txns
        ]
        await self.db.upsert("transactions", payload, on_conflict="id")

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
                "metadata": _sanitize_json_value(sig.raw_values),
            },
            on_conflict="idempotency_key",
        )

    async def persist_decision(self, decision: Dict[str, Any], account_mode: str = "LIVE_PAPER") -> None:
        """Persist every signal decision / skip reason durably to `audit_log` (P1-14)."""
        if not self.enabled:
            return
        await self.db.upsert(
            "audit_log",
            {
                "event_type": str(decision.get("event", "SIGNAL_DECISION")),
                "account_mode": account_mode,
                "market": decision.get("market"),
                "payload": _sanitize_json_value(decision),
            },
        )

    async def persist_auto_trade_state(self, state: AutoTradeState) -> None:
        """Sole source of truth: `account_settings` (id=1) (P0-1, P0-2)."""
        if not self.enabled:
            return
        await self.db.upsert(
            "account_settings",
            {
                "id": 1,
                "auto_trade_enabled": state.enabled,
                "auto_trade_state": state.state,
                "auto_trade_policy": state.policy,
                "auto_trade_markets": list(state.configured_markets),
                "auto_trade_active_market": state.active_market,
                "auto_trade_next_session": state.next_eligible_session,
                "auto_trade_message": state.status_message,
                "updated_at": state.updated_at or datetime.now(timezone.utc).isoformat(),
            },
            on_conflict="id",
        )

    async def hydrate_auto_trade_state(self, manager: AutoTradeManager) -> None:
        """Read Auto Trade state from `account_settings` (id=1) (P0-1, P0-2)."""
        if not self.enabled:
            return
        rows = await self.db.select("account_settings", {"id": "eq.1", "select": "*"})
        if not rows:
            return
        row = rows[0]
        manager.state = AutoTradeState(
            enabled=bool(row.get("auto_trade_enabled", False)),
            state=str(row.get("auto_trade_state", "OFF")),
            policy=row.get("auto_trade_policy"),
            active_market=row.get("auto_trade_active_market"),
            configured_markets=list(row.get("auto_trade_markets") or []),
            next_eligible_session=row.get("auto_trade_next_session"),
            status_message=str(row.get("auto_trade_message", "")),
            updated_at=row.get("updated_at"),
        )

    async def persist_adapter_state(self, market: str, state_b64: str) -> None:
        """Persist ApexPulse adapter state for restart continuity (P1-17)."""
        if not self.enabled:
            return
        await self.db.upsert(
            "system_kv",
            {
                "key": f"adapter_state:{market}",
                "value": {"state_b64": state_b64},
                "updated_at": datetime.now(timezone.utc).isoformat(),
            },
            on_conflict="key",
        )

    async def hydrate_adapter_state(self, market: str) -> Optional[str]:
        if not self.enabled:
            return None
        rows = await self.db.select("system_kv", {"key": f"eq.adapter_state:{market}", "select": "value"})
        if rows and isinstance(rows[0].get("value"), dict):
            val = rows[0]["value"].get("state_b64")
            return str(val) if val else None
        return None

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

    async def persist_replay_session(
        self,
        session: ReplaySessionRecord,
        report: Optional[Any] = None,
    ) -> None:
        """Persist replay session using exact Supabase `replay_sessions` schema columns."""
        if not self.enabled:
            return
        dq = session.overall_data_quality
        payload: Dict[str, Any] = {
            "id": session.id,
            "session_key": session.session_key,
            "trading_date": session.trading_date,
            "state": session.state,
            "progress_percent": session.progress_percent,
            "strategy_version": "apexpulse-v13.1m",
            "data_quality_status": dq.status,
            "underlying_verified": bool(dq.underlying_data_verified),
            "option_verified": bool(dq.option_data_verified),
            "coverage_percent": str(dq.coverage_percent) if dq.coverage_percent is not None else None,
            "missing_contracts": list(dq.missing_contracts),
            "warnings": list(dq.warnings),
            "errors": list(dq.provider_errors or session.errors),
            "execution_assumptions": list(report.execution_assumptions) if report is not None else [],
            "total_trades": session.total_trades,
            "winning_trades": report.winning_trades if report is not None else 0,
            "losing_trades": report.losing_trades if report is not None else 0,
            "gross_pnl": str(report.gross_pnl) if report is not None else "0.00",
            "total_charges": str(report.total_charges) if report is not None else "0.00",
            "net_pnl": str(session.net_pnl),
            "starting_capital": str(report.starting_capital) if report is not None else "30000.00",
            "ending_capital": str(report.ending_capital) if report is not None else "30000.00",
            "max_drawdown": str(report.max_drawdown) if report is not None and report.max_drawdown is not None else "0.00",
            "started_at": session.started_at,
            "completed_at": session.completed_at,
            "scheduled_for_ist": session.scheduled_for_ist,
        }
        await self.db.upsert("replay_sessions", payload, on_conflict="session_key")
