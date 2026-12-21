from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
import math
import random

import pytest

from app.market_data.models import OHLCVBar
from app.strategy.adapter import ApexPulseAdapter, verify_vendor_integrity
from app.strategy.timeframe import reconstruct_higher_timeframe


def make_1m_bars(count: int = 360, base: float = 24000.0, seed: int = 42) -> list[OHLCVBar]:
    rng = random.Random(seed)
    start = datetime(2026, 12, 18, 3, 45, tzinfo=timezone.utc)
    price = base
    bars: list[OHLCVBar] = []
    for i in range(count):
        # Regime-switching drift to trigger real Supertrend flips
        regime = 1.0 if (i // 70) % 2 == 0 else -1.0
        step = regime * 3.5 + rng.uniform(-4.0, 4.0)
        o = price
        c = max(100.0, o + step)
        h = max(o, c) + rng.uniform(0.5, 3.0)
        lo = min(o, c) - rng.uniform(0.5, 3.0)
        ts = start + timedelta(minutes=i)
        bars.append(
            OHLCVBar(
                time=int(ts.timestamp()),
                timestamp=ts,
                open=Decimal(f"{o:.2f}"),
                high=Decimal(f"{h:.2f}"),
                low=Decimal(f"{lo:.2f}"),
                close=Decimal(f"{c:.2f}"),
                volume=Decimal("0"),
            )
        )
        price = c
    return bars


def test_vendor_apexpulse_sha256_unmodified():
    ok, sha = verify_vendor_integrity()
    assert ok, sha
    assert sha == "BBD306B0D8ABD3E29E5AD1AB06F97E2EAEBA5021C63FAFAA3BC6B528520C80A9"


def test_adapter_defaults_have_zero_extra_veto_filters():
    adapter = ApexPulseAdapter("NIFTY", account_mode="LIVE_PAPER")
    assert adapter.cfg.min_quality_show == 0
    assert adapter.cfg.block_exhaust_lbl is False
    assert adapter.cfg.block_chop_lbl is False
    assert adapter.cfg.lock_on_close is True


def test_buy_maps_to_ce_sell_maps_to_pe_and_alternates():
    bars = make_1m_bars(420, seed=7)
    adapter = ApexPulseAdapter("NIFTY", account_mode="LIVE_PAPER")
    sigs = adapter.process_bars(bars)
    flips = [s for s in sigs if s.action in ("BUY", "SELL")]
    assert len(flips) >= 2
    for s in flips:
        if s.action == "BUY":
            assert s.option_type == "CE"
        else:
            assert s.option_type == "PE"
        assert s.confirmed is True
    for a, b in zip(flips, flips[1:], strict=False):
        assert a.action != b.action


def test_forming_bar_does_not_mutate_state_or_fire_signal():
    bars = make_1m_bars(120, seed=3)
    adapter = ApexPulseAdapter("SENSEX", account_mode="LIVE_PAPER")
    for b in bars[:80]:
        adapter.process_bar(b, confirmed=True)
    snap_before = adapter.dump_state_b64()
    forming = adapter.process_bar(bars[80], confirmed=False)
    assert forming.action == "HOLD"
    assert forming.signal_status == "NONE"
    assert adapter.dump_state_b64() == snap_before


def test_state_serialization_restore_matches_continuous_run():
    bars = make_1m_bars(220, seed=9)
    full = ApexPulseAdapter("BANKNIFTY", account_mode="REPLAY")
    full_sigs = [(s.candle_epoch, s.action, s.trend_dir) for s in full.process_bars(bars)]

    part = ApexPulseAdapter("BANKNIFTY", account_mode="REPLAY")
    part_sigs = [(s.candle_epoch, s.action, s.trend_dir) for s in part.process_bars(bars[:110])]
    saved = part.dump_state_b64()

    resumed = ApexPulseAdapter("BANKNIFTY", account_mode="REPLAY")
    resumed.restore_state_b64(saved)
    resumed_sigs = [(s.candle_epoch, s.action, s.trend_dir) for s in resumed.process_bars(bars[110:])]

    assert part_sigs + resumed_sigs == full_sigs


def test_duplicate_or_out_of_order_candle_rejected():
    bars = make_1m_bars(5)
    adapter = ApexPulseAdapter("BANKEX")
    adapter.process_bar(bars[0], confirmed=True)
    with pytest.raises(ValueError):
        adapter.process_bar(bars[0], confirmed=True)


def test_reconstruct_5m_and_15m_from_1m_candles():
    bars = make_1m_bars(30)
    b5 = reconstruct_higher_timeframe(bars, 5)
    b15 = reconstruct_higher_timeframe(bars, 15)
    assert len(b5) == 6
    assert len(b15) == 2
    assert b5[0].open == bars[0].open
    assert b5[0].close == bars[4].close
    assert b5[0].high == max(x.high for x in bars[:5])
    assert b5[0].low == min(x.low for x in bars[:5])
    assert math.isfinite(float(b15[0].close))
