from __future__ import annotations

import logging
from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, List, Optional

from app.calendar.exchange_calendar import IST, MARKET_OPTION_EXCHANGE, ExchangeCalendar
from app.config import (
    PRIMARY_STRATEGY_ID,
    PRIORITY_ORDER,
)
from app.instruments.resolver import select_near_atm_option_contract
from app.market_data.models import OHLCVBar, OptionContract
from app.paper_broker.broker import PaperBroker
from app.strategy.adapter import ApexPulseAdapter, StrategySignal
from app.strategy.bollinger import (
    BOLLINGER_STRATEGY_ID,
    BOLLINGER_STRATEGY_VERSION,
    BOLLINGER_TIMEFRAME,
    Bollinger20x2x15mBrain,
)
from app.strategy.bollinger_10m import (
    BOLLINGER_10M_STRATEGY_ID,
    BOLLINGER_10M_STRATEGY_VERSION,
    BOLLINGER_10M_TIMEFRAME,
    Bollinger20x2x10mBrain,
)
from app.strategy.donchian import (
    DONCHIAN_STRATEGY_ID,
    DONCHIAN_STRATEGY_VERSION,
    DONCHIAN_TIMEFRAME,
    Donchian10x15mBrain,
)
from app.trading.auto_trade import AutoTradeManager

logger = logging.getLogger(__name__)


class LivePaperTradingEngine:
    """
    Deterministic Live Paper execution engine.

    - Calls the EXACT unmodified ApexPulse V13 Python brain per market.
    - Follows BUY -> CE, SELL -> PE directly with ZERO extra strategy filters.
    - Enforces max 1 open position system-wide with priority NIFTY > SENSEX > BANKNIFTY > BANKEX.
    - Handles opposite confirmed signals deterministically (close existing first, never hold 2).
    - Force-closes any open position at 15:20 IST (no overnight positions).
    - Records every skipped/rejected signal reason explicitly.
    """

    def __init__(
        self,
        calendar: ExchangeCalendar,
        broker: PaperBroker,
        auto_trade: AutoTradeManager,
        entry_cutoff_seconds: int = 0,
        strategy_id: str = PRIMARY_STRATEGY_ID,
    ) -> None:
        self.calendar = calendar
        self.broker = broker
        self.auto_trade = auto_trade
        self.entry_cutoff_seconds = entry_cutoff_seconds
        self.strategy_id = strategy_id
        if strategy_id == BOLLINGER_10M_STRATEGY_ID:
            self.strategy_version = BOLLINGER_10M_STRATEGY_VERSION
            self.strategy_timeframe = BOLLINGER_10M_TIMEFRAME
            self.adapters: Dict[str, object] = {
                m: Bollinger20x2x10mBrain(market=m, account_mode="LIVE_PAPER")
                for m in PRIORITY_ORDER
            }
        elif strategy_id == BOLLINGER_STRATEGY_ID:
            self.strategy_version = BOLLINGER_STRATEGY_VERSION
            self.strategy_timeframe = BOLLINGER_TIMEFRAME
            self.adapters = {
                m: Bollinger20x2x15mBrain(market=m, account_mode="LIVE_PAPER")
                for m in PRIORITY_ORDER
            }
        elif strategy_id == DONCHIAN_STRATEGY_ID:
            self.strategy_version = DONCHIAN_STRATEGY_VERSION
            self.strategy_timeframe = DONCHIAN_TIMEFRAME
            self.adapters = {
                m: Donchian10x15mBrain(market=m, account_mode="LIVE_PAPER")
                for m in PRIORITY_ORDER
            }
        else:
            self.strategy_version = "apexpulse-v13.1m"
            self.strategy_timeframe = "1m"
            self.adapters = {
                m: ApexPulseAdapter(market=m, account_mode="LIVE_PAPER", htf_mode="realtime")
                for m in PRIORITY_ORDER
            }
        self.last_processed_candle: Dict[str, int] = {}
        self.last_signals: Dict[str, StrategySignal] = {}
        self.decision_log: List[Dict[str, object]] = []

    @staticmethod
    def _lookup_ltp(
        option_ltp_map: Dict[object, Decimal],
        exchange: str,
        token: str,
    ) -> Optional[Decimal]:
        """Support exchange-keyed `(exchange, token)` map (P1-8) with plain token fallback."""
        val = option_ltp_map.get((exchange, token))
        if val is not None:
            return val
        return option_ltp_map.get(token)

    def process_confirmed_candles(
        self,
        confirmed_bars_by_market: Dict[str, OHLCVBar],
        option_contracts_by_market: Dict[str, List[OptionContract]],
        option_ltp_map: Dict[str, Decimal],
        now_utc: Optional[datetime] = None,
    ) -> List[Dict[str, object]]:
        """
        Process newly confirmed 1m candles across markets in priority order.

        Safe to call every 7 seconds — skips already-processed candle timestamps (idempotent).
        """
        now = now_utc or datetime.now(timezone.utc)
        decisions: List[Dict[str, object]] = []
        acct = self.broker.get_account("LIVE_PAPER")

        # 1. Operational safety: 15:20 IST force-close OR stale overnight position (even if Auto Trade is OFF)
        force_close_window = self.calendar.is_force_close_time(now)
        is_overnight = False
        if acct.open_position is not None:
            try:
                entry_ist_date = datetime.fromisoformat(
                    acct.open_position.entry_time.replace("Z", "+00:00")
                ).astimezone(IST).date()
                is_overnight = entry_ist_date < now.astimezone(IST).date()
            except ValueError:
                is_overnight = False

        if acct.open_position is not None and (force_close_window or is_overnight):
            pos = acct.open_position
            exit_px = self._lookup_ltp(option_ltp_map, pos.exchange, pos.option_token)
            if exit_px is None or exit_px <= 0:
                exit_px = pos.current_price
            trade, status = self.broker.close_position(
                account_mode="LIVE_PAPER",
                exit_price=exit_px,
                exit_reason="OVERNIGHT_SAFETY_FORCE_CLOSE" if is_overnight else "FORCE_CLOSE_1520_IST",
                force_closed=True,
                exit_time_utc=now.isoformat(),
            )
            decisions.append({"event": "FORCE_CLOSE", "status": status, "market": pos.market, "trade_id": trade.id if trade else None})
            # P1-3: DO NOT return before step 3 — still advance ApexPulse adapters on confirmed bars!

        # 2. Update mark-to-market price for open position if fresh quote exists
        if acct.open_position is not None:
            fresh_ltp = self._lookup_ltp(option_ltp_map, acct.open_position.exchange, acct.open_position.option_token)
            if fresh_ltp is not None and fresh_ltp > 0:
                acct.open_position.current_price = fresh_ltp
                acct.open_position.updated_at = now.isoformat()

        # 3. Run ApexPulse brain for each market with a new confirmed candle (P1-4 per-market isolation!)
        pending_entries: List[StrategySignal] = []
        for market in PRIORITY_ORDER:
            bar = confirmed_bars_by_market.get(market)
            if bar is None:
                continue
            if self.last_processed_candle.get(market) is not None and bar.time <= self.last_processed_candle[market]:
                continue

            try:
                sig = self.adapters[market].process_bar(bar, confirmed=True)
            except Exception as exc:
                logger.warning("Adapter error for %s at %s: %s", market, bar.time, exc)
                decisions.append({"event": "BAR_ERROR", "market": market, "reason": str(exc), "candle_epoch": bar.time})
                continue

            self.last_processed_candle[market] = bar.time
            self.last_signals[market] = sig

            if sig.action not in ("BUY", "SELL"):
                continue

            # If existing open position is in the SAME market and gets an OPPOSITE signal -> close it first (Solution 2 / M2)
            if (
                acct.open_position is not None
                and acct.open_position.market == market
                and acct.open_position.option_type != sig.option_type
            ):
                exit_px = self._lookup_ltp(option_ltp_map, acct.open_position.exchange, acct.open_position.option_token)
                if exit_px is None or exit_px <= 0:
                    decisions.append(
                        {
                            "event": "REVERSAL_EXIT_UNPRICED",
                            "market": market,
                            "action": sig.action,
                            "reason": "NO_FRESH_OPTION_PRICE",
                        }
                    )
                    continue
                trade, status = self.broker.close_position(
                    account_mode="LIVE_PAPER",
                    exit_price=exit_px,
                    exit_reason=f"OPPOSITE_SIGNAL_{sig.action}",
                    force_closed=False,
                    exit_time_utc=now.isoformat(),
                )
                decisions.append(
                    {
                        "event": "OPPOSITE_EXIT",
                        "market": market,
                        "status": status,
                        "trade_id": trade.id if trade else None,
                    }
                )

            pending_entries.append(sig)

        # 4. Evaluate new entries strictly in NIFTY > SENSEX > BANKNIFTY > BANKEX priority
        eligible = set(self.auto_trade.eligible_markets_for_tick(now))
        _, force_close_utc, _ = self.calendar.session_bounds_utc(now.astimezone(IST).date())
        cutoff_active = (
            self.entry_cutoff_seconds > 0
            and (force_close_utc - now).total_seconds() <= self.entry_cutoff_seconds
        )
        for sig in pending_entries:
            if force_close_window:
                decisions.append(
                    {"event": "SIGNAL_SKIPPED", "market": sig.market, "action": sig.action, "reason": "FORCE_CLOSE_WINDOW_ACTIVE"}
                )
                continue
            if cutoff_active:
                decisions.append(
                    {"event": "SIGNAL_SKIPPED", "market": sig.market, "action": sig.action, "reason": "ENTRY_CUTOFF"}
                )
                continue
            if not self.auto_trade.state.enabled:
                decisions.append(
                    {"event": "SIGNAL_SKIPPED", "market": sig.market, "action": sig.action, "reason": "AUTO_TRADE_OFF"}
                )
                continue
            if sig.market not in eligible:
                decisions.append(
                    {"event": "SIGNAL_SKIPPED", "market": sig.market, "action": sig.action, "reason": "MARKET_NOT_ELIGIBLE"}
                )
                continue
            if acct.open_position is not None:
                decisions.append(
                    {"event": "SIGNAL_REJECTED", "market": sig.market, "action": sig.action, "reason": "MAX_ONE_OPEN_POSITION"}
                )
                continue

            trading_date = self.calendar.get_session(sig.market, now).trading_date
            contract = select_near_atm_option_contract(
                contracts=option_contracts_by_market.get(sig.market, []),
                underlying=sig.market,
                option_type=sig.option_type or "CE",
                spot_price=sig.close_price,
                trade_date_iso=trading_date,
            )
            if contract is None:
                decisions.append(
                    {"event": "SIGNAL_SKIPPED", "market": sig.market, "action": sig.action, "reason": "NO_REAL_OPTION_CONTRACT"}
                )
                continue

            opt_exch = MARKET_OPTION_EXCHANGE.get(sig.market, contract.exchange)
            opt_price = self._lookup_ltp(option_ltp_map, opt_exch, contract.token)
            if opt_price is None or opt_price <= 0:
                decisions.append(
                    {"event": "SIGNAL_SKIPPED", "market": sig.market, "action": sig.action, "reason": "NO_REAL_OPTION_PRICE"}
                )
                continue

            pos, reason = self.broker.open_position(
                account_mode="LIVE_PAPER",
                contract=contract,
                entry_price=opt_price,
                idempotency_key=sig.idempotency_key,
                entry_time_utc=now.isoformat(),
            )
            decisions.append(
                {
                    "event": "ENTRY_OPENED" if pos else "ENTRY_SKIPPED",
                    "market": sig.market,
                    "action": sig.action,
                    "option_symbol": contract.symbol,
                    "reason": reason,
                    "position_id": pos.id if pos else None,
                }
            )

        self.decision_log.extend(decisions)
        if len(self.decision_log) > 500:
            self.decision_log = self.decision_log[-500:]
        return decisions
