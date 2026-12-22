from __future__ import annotations

from decimal import Decimal

from app.paper_broker.sizing import compute_lots_by_policy


def test_fixed_1_lot_never_compounds():
    lots, _, _ = compute_lots_by_policy(
        policy="fixed_1_lot",
        available_capital=Decimal("34925.00"),
        starting_capital=Decimal("30000.00"),
        reserved_capital=Decimal("5000.00"),
        entry_price=Decimal("25.00"),
        lot_size=65,
        exchange="NFO",
    )
    assert lots == 1


def test_capital_capped_and_no_compound_reduce_exposure():
    full_lots, _, _ = compute_lots_by_policy(
        "full_capital", Decimal("35000"), Decimal("30000"), Decimal("5000"), Decimal("30"), 65, "NFO"
    )
    cap_lots, _, _ = compute_lots_by_policy(
        "capital_capped", Decimal("35000"), Decimal("30000"), Decimal("5000"), Decimal("30"), 65, "NFO"
    )
    nocomp_lots, _, _ = compute_lots_by_policy(
        "no_compound", Decimal("35000"), Decimal("30000"), Decimal("5000"), Decimal("30"), 65, "NFO"
    )
    risk_lots, _, _ = compute_lots_by_policy(
        "risk_budget", Decimal("35000"), Decimal("30000"), Decimal("5000"), Decimal("30"), 65, "NFO"
    )
    assert full_lots > cap_lots
    assert full_lots > nocomp_lots
    assert full_lots > risk_lots
    assert cap_lots >= 1 and nocomp_lots >= 1 and risk_lots >= 1


def test_unaffordable_contract_returns_zero_lots():
    lots, cost, _ = compute_lots_by_policy(
        "fixed_1_lot", Decimal("5000"), Decimal("30000"), Decimal("5000"), Decimal("100"), 65, "NFO"
    )
    assert lots == 0
    assert cost == Decimal("0.00")
