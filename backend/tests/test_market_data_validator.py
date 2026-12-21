from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from app.instruments.resolver import compute_atm_strike, select_near_atm_option_contract
from app.market_data.models import OHLCVBar, OptionContract
from app.market_data.validator import validate_and_clean_candles


def test_validator_rejects_bad_ohlc_and_future_and_deduplicates():
    base = datetime(2026, 12, 18, 4, 0, tzinfo=timezone.utc)
    now = base + timedelta(hours=2)
    bars = [
        OHLCVBar(int(base.timestamp()), base, Decimal("100"), Decimal("105"), Decimal("98"), Decimal("102")),
        OHLCVBar(int(base.timestamp()), base, Decimal("100"), Decimal("106"), Decimal("98"), Decimal("103")),
        OHLCVBar(int((base + timedelta(minutes=1)).timestamp()), base + timedelta(minutes=1), Decimal("100"), Decimal("101"), Decimal("98"), Decimal("104")),
        OHLCVBar(int((base + timedelta(minutes=2)).timestamp()), base + timedelta(minutes=2), Decimal("-5"), Decimal("10"), Decimal("-6"), Decimal("5")),
        OHLCVBar(int((now + timedelta(hours=1)).timestamp()), now + timedelta(hours=1), Decimal("100"), Decimal("101"), Decimal("99"), Decimal("100")),
    ]
    clean, rep = validate_and_clean_candles(bars, now_utc=now, min_coverage_pct=Decimal("0"))
    assert len(clean) == 1 and rep.dropped_duplicates == 1 and rep.invalid_ohlc_bars == 1
    assert rep.non_positive_bars == 1 and rep.future_bars == 1


def test_atm_strike_and_contract_resolver():
    assert compute_atm_strike("NIFTY", Decimal("24826.40")) == 24850
    assert compute_atm_strike("BANKNIFTY", Decimal("53140.00")) == 53100
    contracts = [
        OptionContract("NIFTY", "NIFTY24DEC24800CE", "1", "NFO", "24DEC2026", "2026-12-24", Decimal("24800"), "CE", 75),
        OptionContract("NIFTY", "NIFTY24DEC24850CE", "2", "NFO", "24DEC2026", "2026-12-24", Decimal("24850"), "CE", 75),
        OptionContract("NIFTY", "NIFTY24DEC24850PE", "3", "NFO", "24DEC2026", "2026-12-24", Decimal("24850"), "PE", 75),
        OptionContract("NIFTY", "NIFTY10DEC24850CE", "4", "NFO", "10DEC2026", "2026-12-10", Decimal("24850"), "CE", 75),
    ]
    picked = select_near_atm_option_contract(contracts, "NIFTY", "CE", Decimal("24840"), "2026-12-21")
    assert picked is not None and picked.symbol == "NIFTY24DEC24850CE"
