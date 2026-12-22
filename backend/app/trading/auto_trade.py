from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from app.calendar.exchange_calendar import ExchangeCalendar
from app.config import MARKET_SYMBOLS, PRIORITY_ORDER


@dataclass
class AutoTradeState:
    """
    Backend state machine for the exact 7-choice Auto Trade menu:
      1. NIFTY
      2. SENSEX
      3. BANKEX
      4. BANKNIFTY
      5. Choose the best                   -> CHOOSE_BEST
      6. Trade when market is open (auto)  -> AUTO_SELECT_ON_OPEN
      7. Trade when market open (multi)    -> SELECTED_MARKETS_ON_OPEN
    """

    enabled: bool = False
    state: str = "OFF"  # OFF | ARMED_WAITING_OPEN | ACTIVE | MARKET_UNAVAILABLE | DISABLED_WITH_OPEN_POSITION | ERROR
    policy: Optional[str] = None
    active_market: Optional[str] = None
    configured_markets: List[str] = field(default_factory=list)
    next_eligible_session: Optional[str] = None
    status_message: str = "Auto Trade is OFF. No new entries will be taken."
    updated_at: Optional[str] = None


class AutoTradeManager:
    def __init__(self, calendar: ExchangeCalendar) -> None:
        self.calendar = calendar
        self.state = AutoTradeState(updated_at=datetime.now(timezone.utc).isoformat())

    def enable(
        self,
        policy: str,
        selected_market: Optional[str] = None,
        selected_markets: Optional[List[str]] = None,
        now_utc: Optional[datetime] = None,
    ) -> Tuple[bool, str, AutoTradeState]:
        now = now_utc or datetime.now(timezone.utc)
        now_iso = now.isoformat()

        if policy == "SINGLE_MARKET":
            market = (selected_market or (selected_markets[0] if selected_markets else "")).upper()
            if market not in MARKET_SYMBOLS:
                return False, f"Invalid market selection: {market}", self.state

            sess = self.calendar.get_session(market, now)
            if sess.state != "OPEN":
                self.state = AutoTradeState(
                    enabled=False,
                    state="MARKET_UNAVAILABLE",
                    policy="SINGLE_MARKET",
                    active_market=None,
                    configured_markets=[market],
                    next_eligible_session=sess.next_open_time_utc,
                    status_message=f"{market} is currently {sess.state} and unavailable for immediate trading.",
                    updated_at=now_iso,
                )
                return False, self.state.status_message, self.state

            self.state = AutoTradeState(
                enabled=True,
                state="ACTIVE",
                policy="SINGLE_MARKET",
                active_market=market,
                configured_markets=[market],
                next_eligible_session=sess.next_open_time_utc,
                status_message=f"Auto Trade ACTIVE for {market}. Following Donchian 10/15m signals.",
                updated_at=now_iso,
            )
            return True, self.state.status_message, self.state

        if policy == "CHOOSE_BEST":
            open_markets = [
                m for m in PRIORITY_ORDER if self.calendar.get_session(m, now).state == "OPEN"
            ]
            if not open_markets:
                next_open = self.calendar.get_session("NIFTY", now).next_open_time_utc
                self.state = AutoTradeState(
                    enabled=False,
                    state="MARKET_UNAVAILABLE",
                    policy="CHOOSE_BEST",
                    active_market=None,
                    configured_markets=list(PRIORITY_ORDER),
                    next_eligible_session=next_open,
                    status_message="No supported markets are currently open for immediate trading.",
                    updated_at=now_iso,
                )
                return False, self.state.status_message, self.state

            self.state = AutoTradeState(
                enabled=True,
                state="ACTIVE",
                policy="CHOOSE_BEST",
                active_market=open_markets[0],
                configured_markets=open_markets,
                next_eligible_session=self.calendar.get_session(open_markets[0], now).next_open_time_utc,
                status_message=(
                    f"Auto Trade ACTIVE (Choose the best). Priority: {' > '.join(PRIORITY_ORDER)}."
                ),
                updated_at=now_iso,
            )
            return True, self.state.status_message, self.state

        if policy == "AUTO_SELECT_ON_OPEN":
            open_markets = [
                m for m in PRIORITY_ORDER if self.calendar.get_session(m, now).state == "OPEN"
            ]
            next_open = self.calendar.get_session("NIFTY", now).next_open_time_utc
            if open_markets:
                self.state = AutoTradeState(
                    enabled=True,
                    state="ACTIVE",
                    policy="AUTO_SELECT_ON_OPEN",
                    active_market=open_markets[0],
                    configured_markets=list(PRIORITY_ORDER),
                    next_eligible_session=next_open,
                    status_message="Auto select armed and markets are currently OPEN — actively monitoring.",
                    updated_at=now_iso,
                )
            else:
                self.state = AutoTradeState(
                    enabled=True,
                    state="ARMED_WAITING_OPEN",
                    policy="AUTO_SELECT_ON_OPEN",
                    active_market=None,
                    configured_markets=list(PRIORITY_ORDER),
                    next_eligible_session=next_open,
                    status_message="Armed and waiting for the next valid exchange session (auto select).",
                    updated_at=now_iso,
                )
            return True, self.state.status_message, self.state

        if policy == "SELECTED_MARKETS_ON_OPEN":
            cleaned = [m.upper() for m in (selected_markets or []) if m.upper() in MARKET_SYMBOLS]
            # Preserve exact user selection without adding unselected markets
            unique_ordered = [m for m in PRIORITY_ORDER if m in cleaned]
            if not unique_ordered:
                return False, "Select at least one market for 'Trade when market open'.", self.state

            open_selected = [
                m for m in unique_ordered if self.calendar.get_session(m, now).state == "OPEN"
            ]
            next_open = self.calendar.get_session(unique_ordered[0], now).next_open_time_utc
            if open_selected:
                self.state = AutoTradeState(
                    enabled=True,
                    state="ACTIVE",
                    policy="SELECTED_MARKETS_ON_OPEN",
                    active_market=open_selected[0],
                    configured_markets=unique_ordered,
                    next_eligible_session=next_open,
                    status_message=f"Active for selected markets: {', '.join(unique_ordered)}.",
                    updated_at=now_iso,
                )
            else:
                self.state = AutoTradeState(
                    enabled=True,
                    state="ARMED_WAITING_OPEN",
                    policy="SELECTED_MARKETS_ON_OPEN",
                    active_market=None,
                    configured_markets=unique_ordered,
                    next_eligible_session=next_open,
                    status_message=(
                        f"Armed and waiting for open: {', '.join(unique_ordered)}. "
                        "Unselected markets will never be added."
                    ),
                    updated_at=now_iso,
                )
            return True, self.state.status_message, self.state

        return False, f"Unknown Auto Trade policy: {policy}", self.state

    def disable(
        self,
        has_open_position: bool,
        now_utc: Optional[datetime] = None,
    ) -> Tuple[bool, str, AutoTradeState]:
        """
        Stop new entries while preserving management of any existing open position.
        NEVER closes an existing open position.
        """
        now_iso = (now_utc or datetime.now(timezone.utc)).isoformat()
        if has_open_position:
            self.state = AutoTradeState(
                enabled=False,
                state="DISABLED_WITH_OPEN_POSITION",
                policy=self.state.policy,
                active_market=self.state.active_market,
                configured_markets=list(self.state.configured_markets),
                next_eligible_session=self.state.next_eligible_session,
                status_message=(
                    "Auto Trade OFF for new entries. Existing open position remains open and "
                    "managed for exits and 3:20 PM IST force-close."
                ),
                updated_at=now_iso,
            )
        else:
            self.state = AutoTradeState(
                enabled=False,
                state="OFF",
                policy=None,
                active_market=None,
                configured_markets=[],
                next_eligible_session=None,
                status_message="Auto Trade is OFF. No new entries will be taken.",
                updated_at=now_iso,
            )
        return True, self.state.status_message, self.state

    def eligible_markets_for_tick(self, now_utc: Optional[datetime] = None) -> List[str]:
        """Return currently open markets eligible under the persisted Auto Trade policy."""
        if not self.state.enabled:
            return []
        now = now_utc or datetime.now(timezone.utc)
        candidates = self.state.configured_markets or list(PRIORITY_ORDER)
        return [
            m
            for m in PRIORITY_ORDER
            if m in candidates and self.calendar.get_session(m, now).state == "OPEN"
        ]
