from __future__ import annotations

from decimal import Decimal

from app.market_data.models import OptionContract
from app.paper_broker.broker import PaperBroker
from app.paper_broker.charges import calculate_option_charges


def make_contract(symbol: str = "NIFTY24DEC24800CE", lot_size: int = 75, strike: int = 24800) -> OptionContract:
    return OptionContract(
        underlying="NIFTY",
        symbol=symbol,
        token="12345",
        exchange="NFO",
        expiry_raw="24DEC2026",
        expiry_date="2026-12-24",
        strike=Decimal(strike),
        option_type="CE",
        lot_size=lot_size,
    )


def test_initial_capital_and_reserve():
    broker = PaperBroker()
    live = broker.get_account("LIVE_PAPER")
    assert live.starting_capital == Decimal("30000.00")
    assert live.reserved_capital == Decimal("5000.00")
    assert live.available_capital == Decimal("25000.00")


def test_whole_lot_sizing_and_insufficient_capital():
    broker = PaperBroker()
    # 75 * 100 = 7,500 per lot -> with 25,000 available, max 3 lots (22,500 + charges < 25,000)
    lots, cost, chg = broker.calculate_whole_lots("LIVE_PAPER", Decimal("100.00"), 75, "NFO")
    assert lots == 3
    assert cost + chg.total <= Decimal("25000.00")

    # 75 * 400 = 30,000 > 25,000 available -> 0 lots (never borrows!)
    lots2, _, _ = broker.calculate_whole_lots("LIVE_PAPER", Decimal("400.00"), 75, "NFO")
    assert lots2 == 0


def test_one_open_position_duplicate_and_account_isolation():
    broker = PaperBroker()
    c = make_contract()

    p1, s1 = broker.open_position("LIVE_PAPER", c, Decimal("100.00"), "key-1")
    assert p1 is not None and s1 == "OPENED"

    # Duplicate idempotency rejected
    p_dup, s_dup = broker.open_position("LIVE_PAPER", c, Decimal("100.00"), "key-1")
    assert p_dup is None and s_dup == "DUPLICATE_SIGNAL_IGNORED"

    # Second concurrent LIVE_PAPER position rejected
    p2, s2 = broker.open_position("LIVE_PAPER", c, Decimal("100.00"), "key-2")
    assert p2 is None and s2 == "MAX_ONE_OPEN_POSITION_REACHED"

    # REPLAY account remains completely unaffected & isolated
    replay = broker.get_account("REPLAY")
    assert replay.open_position is None
    assert replay.current_balance == Decimal("30000.00")


def test_close_compounding_and_decimal_charges():
    broker = PaperBroker()
    c = make_contract(lot_size=75)
    pos, _ = broker.open_position("LIVE_PAPER", c, Decimal("100.00"), "k-open")
    assert pos is not None

    trade, status = broker.close_position("LIVE_PAPER", Decimal("112.00"), "OPPOSITE_SIGNAL_SELL")
    assert status == "CLOSED" and trade is not None
    assert trade.gross_pnl == Decimal("12.00") * trade.quantity
    assert trade.net_pnl == trade.gross_pnl - trade.charges
    assert trade.result == "WIN"

    acct = broker.get_account("LIVE_PAPER")
    assert acct.open_position is None
    assert acct.current_balance == Decimal("30000.00") + trade.net_pnl
    # Realized profit compounds into available capital
    assert acct.available_capital == acct.current_balance - Decimal("5000.00")

    buy_chg = calculate_option_charges(Decimal("100.00"), 75, "BUY", "NFO")
    sell_chg = calculate_option_charges(Decimal("112.00"), 75, "SELL", "NFO")
    assert buy_chg.stt == Decimal("0.00")
    assert sell_chg.stt > Decimal("0.00")
    assert buy_chg.stamp_duty > Decimal("0.00")
    assert sell_chg.stamp_duty == Decimal("0.00")
