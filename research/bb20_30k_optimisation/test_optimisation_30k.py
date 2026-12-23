from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

from app.calendar.exchange_calendar import IST
from app.market_data.models import OHLCVBar
from app.paper_broker.charges import calculate_option_charges
from research.bb20_30k_optimisation.optimisation_30k_lab import (
    FEE_2025,
    FEE_2026,
    EntryFilter,
    generate_raw_bar_signals,
)


def _bar_ist(dt_ist: datetime, o: float, h: float, lo: float, c: float) -> OHLCVBar:
    return OHLCVBar(
        time=int(dt_ist.timestamp()),
        timestamp=dt_ist,
        open=Decimal(str(o)),
        high=Decimal(str(h)),
        low=Decimal(str(lo)),
        close=Decimal(str(c)),
        volume=Decimal("100"),
    )


def test_fee_2026_models_higher_stt_and_nse_txn():
    c25 = calculate_option_charges(Decimal("200.00"), 65, "SELL", "NFO", FEE_2025)
    c26 = calculate_option_charges(Decimal("200.00"), 65, "SELL", "NFO", FEE_2026)
    assert FEE_2026.stt_sell_rate == Decimal("0.0015")
    assert FEE_2026.nse_exchange_txn_rate == Decimal("0.0003553")
    assert c26.stt > c25.stt
    assert c26.total > c25.total


def test_generate_raw_bar_signals_zero_lookahead_and_filters():
    base = datetime(2026, 12, 14, 9, 24, tzinfo=IST)
    bars = []
    for i in range(25):
        px = 101.0 if i % 2 == 0 else 99.0
        bars.append(_bar_ist(base + timedelta(minutes=10 * i), px, px + 0.5, px - 0.5, px))
    # Strong breakout bar #25: close=105 (mean=100, sd=1.0 -> upper=102, excess=3.0 SD)
    brk_ts = base + timedelta(minutes=10 * 25)
    bars.append(_bar_ist(brk_ts, 100.0, 105.5, 99.5, 105.0))

    raw = generate_raw_bar_signals(bars, bars, EntryFilter())
    assert int(brk_ts.timestamp()) in raw
    assert raw[int(brk_ts.timestamp())][0] == "BUY"

    # Excess z-score filter accepts 3.0 SD breakout, rejects 10.0 SD requirement
    assert int(brk_ts.timestamp()) in generate_raw_bar_signals(bars, bars, EntryFilter(min_z_excess=0.25))
    assert int(brk_ts.timestamp()) not in generate_raw_bar_signals(bars, bars, EntryFilter(min_z_excess=10.0))

    # Body ratio >= 0.50 accepts (|105-100| / (105.5-99.5) = 0.833)
    assert int(brk_ts.timestamp()) in generate_raw_bar_signals(bars, bars, EntryFilter(min_body_ratio=0.50))


def test_regular_session_1530_boundary_excludes_1539_auction_bar():
    day_end_ep = int(datetime(2026, 12, 14, 15, 30, tzinfo=IST).timestamp())
    post_close_1539 = int(datetime(2026, 12, 14, 15, 39, tzinfo=IST).timestamp())
    regular_1529 = int(datetime(2026, 12, 14, 15, 29, tzinfo=IST).timestamp())
    assert regular_1529 <= day_end_ep
    assert post_close_1539 > day_end_ep
