"""
Active paper-trading execution profile configuration for AI Trader V2.

Does NOT modify the immutable ApexPulse V13 strategy (`backend/app/strategy/vendor/apexpulse.py`).
Signals generated before `open_cutoff_hhmm` MUST still be recorded in signal audit logs with
reason `OPENING_CUTOFF`.

Paper trading only — real broker orders remain permanently DISABLED.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from app.calendar.exchange_calendar import IST


@dataclass(frozen=True)
class ExecutionProfile:
    name: str
    open_cutoff_hhmm: str
    sizing_policy: str
    starting_capital: Decimal
    reserved_capital: Decimal
    max_open_positions: int
    paper_trading_only: bool = True
    # Preserved reference benchmark from controlled 2-day replay (2026-12-21 & 2026-12-22)
    ref_2day_net_0bps: Decimal = Decimal("2982.94")
    ref_2day_net_10bps: Decimal = Decimal("2823.70")
    ref_2day_net_25bps: Decimal = Decimal("2587.94")
    ref_2day_net_50bps: Decimal = Decimal("2185.79")
    # Preserved wider 9-session caution note (2026-12-10 to 2026-12-22, NIFTY)
    ref_9day_net_10bps: Decimal = Decimal("-19418.23")

    def is_signal_allowed_by_cutoff(self, signal_ts_utc: datetime) -> bool:
        """Returns True iff signal IST wall-clock time is at or after `open_cutoff_hhmm`."""
        ist_dt = signal_ts_utc.astimezone(IST)
        h, m = map(int, self.open_cutoff_hhmm.split(":"))
        return (ist_dt.hour, ist_dt.minute) >= (h, m)


DEFAULT_EXECUTION_PROFILE = ExecutionProfile(
    name="cutoff_0945",
    open_cutoff_hhmm="09:45",
    sizing_policy="fixed_1_lot",
    starting_capital=Decimal("30000.00"),
    reserved_capital=Decimal("5000.00"),
    max_open_positions=1,
    paper_trading_only=True,
)
