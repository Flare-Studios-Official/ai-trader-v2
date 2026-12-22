from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from app.calendar.exchange_calendar import IST
from app.trading.execution_profile import DEFAULT_EXECUTION_PROFILE


def test_default_execution_profile_values_preserved():
    p = DEFAULT_EXECUTION_PROFILE
    assert p.name == "cutoff_0945"
    assert p.open_cutoff_hhmm == "09:45"
    assert p.sizing_policy == "fixed_1_lot"
    assert p.starting_capital == Decimal("30000.00")
    assert p.reserved_capital == Decimal("5000.00")
    assert p.max_open_positions == 1
    assert p.paper_trading_only is True
    assert p.ref_2day_net_0bps == Decimal("2982.94")
    assert p.ref_2day_net_10bps == Decimal("2823.70")
    assert p.ref_2day_net_25bps == Decimal("2587.94")
    assert p.ref_2day_net_50bps == Decimal("2185.79")
    assert p.ref_9day_net_10bps == Decimal("-19418.23")


def test_cutoff_0945_blocks_before_0945_and_allows_from_0945():
    p = DEFAULT_EXECUTION_PROFILE
    t_0915 = datetime(2026, 12, 22, 9, 15, tzinfo=IST).astimezone(timezone.utc)
    t_0944 = datetime(2026, 12, 22, 9, 44, tzinfo=IST).astimezone(timezone.utc)
    t_0945 = datetime(2026, 12, 22, 9, 45, tzinfo=IST).astimezone(timezone.utc)
    t_1030 = datetime(2026, 12, 22, 10, 30, tzinfo=IST).astimezone(timezone.utc)

    assert p.is_signal_allowed_by_cutoff(t_0915) is False
    assert p.is_signal_allowed_by_cutoff(t_0944) is False
    assert p.is_signal_allowed_by_cutoff(t_0945) is True
    assert p.is_signal_allowed_by_cutoff(t_1030) is True
