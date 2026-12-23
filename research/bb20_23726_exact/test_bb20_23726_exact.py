from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from app.calendar.exchange_calendar import IST
from research.bb20_23726_exact.bb20_2_10m_rc_sl15_cut1415_v1 import (
    REF_BB_MULT,
    REF_BB_PERIOD,
    REF_RESERVED_CAPITAL_INR,
    REF_STARTING_CAPITAL_INR,
    REF_STRATEGY_ID,
    build_reference_brain,
    compute_realized_compounding_lots,
    compute_stop_price_15pct,
    evaluate_gap_through_stop_15pct,
    is_entry_allowed_cutoff_1415_ist,
)


def _ist_epoch(hour: int, minute: int) -> int:
    return int(datetime(2026, 12, 22, hour, minute, tzinfo=IST).timestamp())


def test_cutoff_1415_ist_is_inclusive():
    assert is_entry_allowed_cutoff_1415_ist(_ist_epoch(14, 14)) is True
    assert is_entry_allowed_cutoff_1415_ist(_ist_epoch(14, 15)) is True
    assert is_entry_allowed_cutoff_1415_ist(_ist_epoch(14, 16)) is False
    assert is_entry_allowed_cutoff_1415_ist(_ist_epoch(14, 44)) is False


def test_realized_compounding_respects_5000_reserve_and_no_unrealized():
    # Starting balance 30,000, reserve 5,000 -> max budget 25,000
    lots, chg = compute_realized_compounding_lots(
        balance=Decimal("30000.00"),
        cumulative_realized_pnl=Decimal("0.00"),
        entry_price=Decimal("251.85"),
        lot_size=65,
        exchange="NFO",
    )
    assert lots == 1
    assert Decimal("251.85") * 65 + chg.total <= Decimal("25000.00")

    # Unrealized gain reflected in balance MUST NOT inflate budget beyond base + realized
    lots_u, _ = compute_realized_compounding_lots(
        balance=Decimal("45000.00"),
        cumulative_realized_pnl=Decimal("0.00"),
        entry_price=Decimal("220.82"),
        lot_size=65,
        exchange="NFO",
    )
    assert lots_u == 1

    # Once realized profit reaches +7,785.86, 2 lots @ 220.82 (₹28,706.60) is affordable under ₹32,785.86
    lots_r, chg_r = compute_realized_compounding_lots(
        balance=Decimal("37785.86"),
        cumulative_realized_pnl=Decimal("7785.86"),
        entry_price=Decimal("220.82"),
        lot_size=65,
        exchange="NFO",
    )
    assert lots_r == 2
    assert Decimal("220.82") * 130 + chg_r.total <= Decimal("32785.86")

    # Never allocates when available <= reserve
    lots_z, _ = compute_realized_compounding_lots(
        balance=Decimal("5000.00"),
        cumulative_realized_pnl=Decimal("-25000.00"),
        entry_price=Decimal("100.00"),
        lot_size=65,
        exchange="NFO",
    )
    assert lots_z == 0


def test_gap_through_stop_loss_uses_adverse_open():
    sl = compute_stop_price_15pct(Decimal("200.00"))
    assert sl == Decimal("170.00")

    no_hit = evaluate_gap_through_stop_15pct(Decimal("180.00"), Decimal("171.00"), sl)
    assert no_hit.triggered is False

    normal_hit = evaluate_gap_through_stop_15pct(Decimal("175.00"), Decimal("168.00"), sl)
    assert normal_hit.triggered is True
    assert normal_hit.gap_through is False
    assert normal_hit.raw_fill_price == Decimal("170.00")

    gap_hit = evaluate_gap_through_stop_15pct(Decimal("155.00"), Decimal("150.00"), sl)
    assert gap_hit.triggered is True
    assert gap_hit.gap_through is True
    assert gap_hit.raw_fill_price == Decimal("155.00")


def test_reference_brain_metadata():
    brain = build_reference_brain("NIFTY", "REPLAY")
    assert REF_STRATEGY_ID == "BB20_2_10M_RC_SL15_CUT1415_V1"
    assert REF_STARTING_CAPITAL_INR == Decimal("30000.00")
    assert REF_RESERVED_CAPITAL_INR == Decimal("5000.00")
    assert brain.period == REF_BB_PERIOD == 20
    assert brain.mult == REF_BB_MULT == 2.0
    assert brain.timeframe == "10m"
