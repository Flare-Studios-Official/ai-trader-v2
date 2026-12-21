from __future__ import annotations

import logging
from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, List, Optional

from app.calendar.exchange_calendar import ExchangeCalendar
from app.config import PRIORITY_ORDER
from app.instruments.resolver import select_near_atm_option_contract
from app.market_data.models import OHLCVBar, OptionContract
from app.paper_broker.broker import PaperBroker
from app.strategy.adapter import ApexPulseAdapter, StrategySignal
from app.trading.auto_trade import AutoTradeManager

logger = logging.getLogger(__name__)


class LivePaperTradingEngine:
    def __init__(self, calendar: ExchangeCalendar, broker: PaperBroker, auto_trade: AutoTradeManager) -> None:
        self.calendar = calendar
        self.broker = broker
        self.auto_trade = auto_trade
        self.adapters: Dict[str, ApexPulseAdapter] = {
            m: ApexPulseAdapter(market=m, account_mode="LIVE_PAPER", htf_mode="realtime")
            for m in PRIORITY_ORDER
        }
        self.last_processed_candle: Dict[str, int] = {}
        self.last_signals: Dict[str, StrategySignal] = {}
        self.decision_log: List[Dict[str, object]] = []

    def process_confirmed_candles(
        self,
        confirmed_bars_by_market: Dict[str, OHLCVBar],
        option_contracts_by_market: Dict[str, List[OptionContract]],
        option_ltp_map: Dict[str, Decimal],
        now_utc: Optional[datetime] = None,
    ) -> List[Dict[str, object]]:
        now = now_utc or datetime.now(timezone.utc)
        decisions: List[Dict[str, object]] = []
        acct = self.broker.get_account("LIVE_PAPER")

        if acct.open_position is not None and self.calendar.is_force_close_time(now):
            pos = acct.open_position
            exit_px = option_ltp_map.get(pos.option_token, pos.current_price)
            trade, status = self.broker.close_position(
                "LIVE_PAPER", exit_px, "FORCE_CLOSE_1520_IST", force_closed=True, exit_time_utc=now.isoformat()
            )
            decisions.append({"event": "FORCE_CLOSE", "status": status, "trade_id": trade.id if trade else None})
            return decisions

        if acct.open_position is not None:
            fresh_ltp = option_ltp_map.get(acct.open_position.option_token)
            if fresh_ltp is not None and fresh_ltp > 0:
                acct.open_position.current_price = fresh_ltp
                acct.open_position.updated_at = now.isoformat()

        pending_entries: List[StrategySignal] = []
        for market in PRIORITY_ORDER:
            bar = confirmed_bars_by_market.get(market)
            if bar is None or self.last_processed_candle.get(market) == bar.time:
                continue
            sig = self.adapters[market].process_bar(bar, confirmed=True)
            self.last_processed_candle[market] = bar.time
            self.last_signals[market] = sig
            if sig.action not in ("BUY", "SELL"):
                continue
            if (
                acct.open_position is not None
                and acct.open_position.market == market
                and acct.open_position.option_type != sig.option_type
            ):
                exit_px = option_ltp_map.get(acct.open_position.option_token)
                if exit_px is not None and exit_px > 0:
                    trade, status = self.broker.close_position(
                        "LIVE_PAPER", exit_px, f"OPPOSITE_SIGNAL_{sig.action}", False, now.isoformat()
                    )
                    decisions.append({"event": "OPPOSITE_EXIT", "market": market, "status": status, "trade_id": trade.id if trade else None})
            pending_entries.append(sig)

        eligible = set(self.auto_trade.eligible_markets_for_tick(now))
        for sig in pending_entries:
            if not self.auto_trade.state.enabled:
                decisions.append({"event": "SIGNAL_SKIPPED", "market": sig.market, "action": sig.action, "reason": "AUTO_TRADE_OFF"})
                continue
            if sig.market not in eligible:
                decisions.append({"event": "SIGNAL_SKIPPED", "market": sig.market, "action": sig.action, "reason": "MARKET_NOT_ELIGIBLE"})
                continue
            if acct.open_position is not None:
                decisions.append({"event": "SIGNAL_REJECTED", "market": sig.market, "action": sig.action, "reason": "MAX_ONE_OPEN_POSITION"})
                continue
            trading_date = self.calendar.get_session(sig.market, now).trading_date
            contract = select_near_atm_option_contract(
                option_contracts_by_market.get(sig.market, []), sig.market, sig.option_type or "CE", sig.close_price, trading_date
            )
            if contract is None:
                decisions.append({"event": "SIGNAL_SKIPPED", "market": sig.market, "action": sig.action, "reason": "NO_REAL_OPTION_CONTRACT"})
                continue
            opt_price = option_ltp_map.get(contract.token)
            if opt_price is None or opt_price <= 0:
                decisions.append({"event": "SIGNAL_SKIPPED", "market": sig.market, "action": sig.action, "reason": "NO_REAL_OPTION_PRICE"})
                continue
            pos, reason = self.broker.open_position("LIVE_PAPER", contract, opt_price, sig.idempotency_key, now.isoformat())
            decisions.append({
                "event": "ENTRY_OPENED" if pos else "ENTRY_SKIPPED",
                "market": sig.market, "action": sig.action,
                "option_symbol": contract.symbol, "reason": reason,
                "position_id": pos.id if pos else None,
            })

        self.decision_log.extend(decisions)
        if len(self.decision_log) > 500:
            self.decision_log = self.decision_log[-500:]
        return decisions
