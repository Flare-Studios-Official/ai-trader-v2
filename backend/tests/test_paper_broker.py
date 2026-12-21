from __future__ import annotations

from decimal import Decimal

from app.market_data.models import OptionContract
from app.paper_broker.broker import PaperBroker
from app.paper_broker.charges import calculate_option_charges


def make_contract(symbol: str = "NIFTY24DEC24800CE", lot_size: int = 75, strike: int = 24800) -> OptionContract:
    return OptionContract("NIFTY", symbol, "12345", "NFO", "24DEC2026", "2026-12-24", Decimal(strike), "CE", lot_size)


def test_initial_capital_and_reserve():
    broker = PaperBroker()
    live = broker.get_account("LIVE_PAPER")
    assert live.starting_capital == Decimal("30000.00")
    assert live.reserved_capital == Decimal("5000.00")
    assert live.available_capital == Decimal("25000.00")


def test_whole_lot_sizing_and_insufficient_capital():
    broker = PaperBroker()
    lots, cost, chg = broker.calculate_whole_lots("LIVE_PAPER", Decimal("100.00"), 75, "NFO")
    assert lots == 3 and cost + chg.total <= Decimal("25000.00")
    lots2, _, _ = broker.calculate_whole_lots("LIVE_PAPER", Decimal("400.00"), 75, "NFO")
    assert lots2 == 0


def test_one_open_position_duplicate_and_account_isolation():
    broker = PaperBroker()
    c = make_contract()
    p1, s1 = broker.open_position("LIVE_PAPER", c, Decimal("100.00"), "key-1")
    assert p1 is not None and s1 == "OPENED"
    p_dup, s_dup = broker.open_position("LIVE_PAPER", c, Decimal("100.00"), "key-1")
    assert p_dup is None and s_dup == "DUPLICATE_SIGNAL_IGNORED"
    p2, s2 = broker.open_position("LIVE_PAPER", c, Decimal("100.00"), "key-2")
    assert p2 is None and s2 == "MAX_ONE_OPEN_POSITION_REACHED"
    replay = broker.get_account("REPLAY")
    assert replay.open_position is None and replay.current_balance == Decimal("30000.00")


def test_close_compounding_and_decimal_charges():
    broker = PaperBroker()
    c = make_contract(lot_size=75)
    pos, _ = broker.open_position("LIVE_PAPER", c, Decimal("100.00"), "k-open")
    assert pos is not None
    trade, status = broker.close_position("LIVE_PAPER", Decimal("112.00"), "OPPOSITE_SIGNAL_SELL")
    assert status == "CLOSED" and trade is not None
    assert trade.gross_pnl == Decimal("12.00") * trade.quantity
    assert trade.net_pnl == trade.gross_pnl - trade.charges and trade.result == "WIN"
    acct = broker.get_account("LIVE_PAPER")
    assert acct.open_position is None
    assert acct.current_balance == Decimal("30000.00") + trade.net_pnl
    assert acct.available_capital == acct.current_balance - Decimal("5000.00")
    buy_chg = calculate_option_charges(Decimal("100.00"), 75, "BUY", "NFO")
    sell_chg = calculate_option_charges(Decimal("112.00"), 75, "SELL", "NFO")
    assert buy_chg.stt == Decimal("0.00") and sell_chg.stt > Decimal("0.00")
    assert buy_chg.stamp_duty > Decimal("0.00") and sell_chg.stamp_duty == Decimal("0.00")
