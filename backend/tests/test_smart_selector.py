from __future__ import annotations

from decimal import Decimal

from app.instruments.smart_selector import (
    SELECTOR_VERSION,
    ContractMarketMetrics,
    rank_option_contracts,
)
from app.market_data.models import OptionContract


def _opt(symbol: str, strike: str, opt_type: str = "CE", token: str = "1", lot_size: int = 65) -> OptionContract:
    return OptionContract(
        underlying="NIFTY",
        symbol=symbol,
        token=token,
        exchange="NFO",
        expiry_raw="24DEC2026",
        expiry_date="2026-12-24",
        strike=Decimal(strike),
        option_type=opt_type,
        lot_size=lot_size,
    )


def test_smart_selector_marks_missing_bid_ask_oi_as_unknown():
    c_atm = _opt("NIFTY24DEC25500CE", "25500", "CE", "101")
    metrics = {
        "101": ContractMarketMetrics(
            ltp=Decimal("100.00"),
            bid=None,
            ask=None,
            volume=Decimal("50000"),
            open_interest=None,
            bars_available=375,
            bars_expected=375,
        )
    }
    dec = rank_option_contracts(
        contracts=[c_atm],
        underlying="NIFTY",
        option_type="CE",
        spot_price=Decimal("25505.00"),
        trade_date_iso="2026-12-22",
        available_capital=Decimal("25000.00"),
        metrics_by_token=metrics,
        mode="weighted_smart",
    )
    assert dec.selector_version == SELECTOR_VERSION
    assert dec.reason == "SELECTED"
    assert dec.selected is not None and dec.selected.symbol == "NIFTY24DEC25500CE"
    assert dec.selected_evaluation is not None
    assert "bid" in dec.selected_evaluation.unknown_metrics
    assert "open_interest" in dec.selected_evaluation.unknown_metrics
    assert dec.selected_evaluation.score_breakdown["spread"] == "UNKNOWN"
    assert dec.selected_evaluation.scenario is not None


def test_smart_selector_rejects_unaffordable_contract_protecting_reserve():
    c_itm = _opt("NIFTY24DEC25400CE", "25400", "CE", "201", lot_size=65)
    metrics = {
        "201": ContractMarketMetrics(
            ltp=Decimal("500.00"),  # 1 lot = 32,500 > 25,000 available
            volume=Decimal("10000"),
            bars_available=375,
            bars_expected=375,
        )
    }
    dec = rank_option_contracts(
        contracts=[c_itm],
        underlying="NIFTY",
        option_type="CE",
        spot_price=Decimal("25500.00"),
        trade_date_iso="2026-12-22",
        available_capital=Decimal("25000.00"),
        metrics_by_token=metrics,
    )
    assert dec.selected is None
    assert dec.reason == "NO_SUITABLE_OPTION_CONTRACT"
    assert dec.candidates[0].reject_reason == "INSUFFICIENT_CAPITAL_FOR_1_LOT"


def test_smart_selector_does_not_reward_cheap_illiquid_far_otm():
    c_atm = _opt("NIFTY24DEC25500CE", "25500", "CE", "301")
    c_otm2 = _opt("NIFTY24DEC25600CE", "25600", "CE", "302")
    metrics = {
        "301": ContractMarketMetrics(ltp=Decimal("120.00"), volume=Decimal("200000"), bars_available=375, bars_expected=375),
        "302": ContractMarketMetrics(ltp=Decimal("15.00"), volume=Decimal("5000"), bars_available=375, bars_expected=375),
    }
    dec = rank_option_contracts(
        contracts=[c_otm2, c_atm],
        underlying="NIFTY",
        option_type="CE",
        spot_price=Decimal("25500.00"),
        trade_date_iso="2026-12-22",
        available_capital=Decimal("25000.00"),
        metrics_by_token=metrics,
        mode="weighted_smart",
    )
    assert dec.selected is not None
    assert dec.selected.symbol == "NIFTY24DEC25500CE"
    assert dec.candidates[0].total_score > dec.candidates[1].total_score
