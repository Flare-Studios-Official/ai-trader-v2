from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal

from app.calendar.exchange_calendar import IST
from app.market_data.models import OHLCVBar, OptionContract
from app.research import (
    ExperimentConfig,
    compute_causal_regime_features,
    rank_configs,
    run_experiment,
    select_option_by_offset,
)


def _ep(hour: int, minute: int, day: int = 22) -> int:
    return int(datetime(2026, 12, day, hour, minute, tzinfo=IST).astimezone(timezone.utc).timestamp())


def _bar(ts: int, o: float, h: float, lo: float, c: float, v: float = 100.0) -> OHLCVBar:
    iso = datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()
    return OHLCVBar(time=ts, timestamp=iso, open=o, high=h, low=lo, close=c, volume=v)


def _contract(symbol: str, token: str, opt_type: str, strike: float) -> OptionContract:
    return OptionContract(
        token=token,
        symbol=symbol,
        underlying="NIFTY",
        exchange="NFO",
        instrument_type="OPTIDX",
        option_type=opt_type,
        strike=Decimal(str(strike)),
        expiry_raw="24DEC2026",
        expiry_date="2026-12-24",
        lot_size=65,
        tick_size=Decimal("0.05"),
    )


def test_causal_regime_features_have_zero_lookahead():
    base = [_bar(_ep(9, 15) + i * 60, 25000 + i, 25005 + i, 24998 + i, 25002 + i) for i in range(85)]
    snap_short = compute_causal_regime_features(base)
    extended = list(base) + [_bar(_ep(9, 15) + 85 * 60, 26000, 27000, 24000, 26500)]
    snap_ext = compute_causal_regime_features(extended)

    for b in base:
        assert snap_short[b.time] == snap_ext[b.time]
    assert snap_short[base[-1].time].efficiency_ratio is not None
    assert snap_short[base[-1].time].atr_ratio is not None
    assert snap_short[base[-1].time].ema_sep_bps is not None


def test_select_option_by_offset_atm_and_slightly_itm():
    contracts = [
        _contract("N25900CE", "1", "CE", 25900),
        _contract("N26000CE", "2", "CE", 26000),
        _contract("N26100CE", "3", "CE", 26100),
        _contract("N25900PE", "4", "PE", 25900),
        _contract("N26000PE", "5", "PE", 26000),
        _contract("N26100PE", "6", "PE", 26100),
    ]
    assert select_option_by_offset(contracts, "NIFTY", "CE", Decimal("26010"), "2026-12-22", 0).symbol == "N26000CE"
    assert select_option_by_offset(contracts, "NIFTY", "CE", Decimal("26010"), "2026-12-22", 1).symbol == "N25900CE"
    assert select_option_by_offset(contracts, "NIFTY", "PE", Decimal("26010"), "2026-12-22", 0).symbol == "N26000PE"
    assert select_option_by_offset(contracts, "NIFTY", "PE", Decimal("26010"), "2026-12-22", 1).symbol == "N26100PE"


def test_every_filtered_signal_is_recorded_with_reason():
    day = date(2026, 12, 22)
    contracts = {"NIFTY": [_contract("N26000CE", "1", "CE", 26000)]}
    opt_bars = {
        "1": [_bar(_ep(9, 16), 100, 105, 98, 104), _bar(_ep(9, 25), 104, 110, 102, 109)]
    }
    sigs = {
        _ep(9, 15): [("NIFTY", "BUY", "CE", Decimal("26000"), 40)],
        _ep(9, 24): [("NIFTY", "BUY", "CE", Decimal("26000"), 70)],
    }
    cfg = ExperimentConfig(name="cutoff_0920", open_cutoff_hhmm="09:20", min_quality_score=50)
    rep = run_experiment(cfg, day, ("NIFTY",), sigs, contracts, opt_bars, {})

    assert rep.signals_total == 2
    assert rep.signals_skipped == 1
    assert rep.skip_reasons == {"OPENING_CUTOFF": 1}
    assert rep.signals_executed == 1
    assert rep.signal_audit[0].reason == "OPENING_CUTOFF"


def test_conservative_stop_loss_and_entry_modes():
    day = date(2026, 12, 22)
    contracts = {"NIFTY": [_contract("N26000CE", "1", "CE", 26000)]}
    # Entry bar opens at 100; bar 2 drops to 80 (triggers 15% SL) AND spikes to 140 (SL must trigger FIRST!)
    opt_bars = {
        "1": [
            _bar(_ep(9, 31), 100, 102, 99, 98),   # red bar -> fails confirmation
            _bar(_ep(9, 32), 100, 140, 80, 130),
        ]
    }
    sigs = {_ep(9, 30): [("NIFTY", "BUY", "CE", Decimal("26000"), 60)]}

    rep_sl = run_experiment(
        ExperimentConfig(name="sl15", stop_loss_pct=Decimal("0.15"), slippage_bps=Decimal("0")),
        day, ("NIFTY",), sigs, contracts, opt_bars, {},
    )
    assert len(rep_sl.trades) == 1
    assert rep_sl.trades[0].exit_reason == "STOP_LOSS_15PCT"
    assert rep_sl.trades[0].exit_px == Decimal("85.00")
    assert rep_sl.trades[0].mae_pct < Decimal("0")
    assert rep_sl.trades[0].mfe_pct > Decimal("0")
    assert rep_sl.trades[0].bid_ask_status == "UNKNOWN"
    assert rep_sl.trades[0].oi_status == "UNKNOWN"

    rep_conf = run_experiment(
        ExperimentConfig(name="confirm", entry_mode="confirmation"),
        day, ("NIFTY",), sigs, contracts, opt_bars, {},
    )
    assert rep_conf.signals_executed == 0
    assert rep_conf.skip_reasons == {"ENTRY_CONFIRM_FAILED": 1}

    rep_pb = run_experiment(
        ExperimentConfig(name="pullback_miss", entry_mode="pullback", pullback_bps=Decimal("3000")),
        day, ("NIFTY",), sigs, contracts, opt_bars, {},
    )
    assert rep_pb.signals_executed == 0
    assert rep_pb.skip_reasons == {"ENTRY_PULLBACK_MISSED": 1}


def test_rank_configs_prefers_positive_expectancy_with_sample_size():
    day = date(2026, 12, 22)
    contracts = {"NIFTY": [_contract("N26000CE", "1", "CE", 26000)]}
    opt_win = {"1": [_bar(_ep(9, 31), 100, 120, 99, 118), _bar(_ep(9, 35), 118, 122, 117, 120)]}
    opt_loss = {"1": [_bar(_ep(9, 31), 100, 102, 85, 86), _bar(_ep(9, 35), 86, 88, 84, 85)]}
    sigs = {_ep(9, 30): [("NIFTY", "BUY", "CE", Decimal("26000"), 60)]}

    r_win = run_experiment(ExperimentConfig(name="winner", slippage_bps=Decimal("0")), day, ("NIFTY",), sigs, contracts, opt_win, {})
    r_loss = run_experiment(ExperimentConfig(name="loser", slippage_bps=Decimal("0")), day, ("NIFTY",), sigs, contracts, opt_loss, {})

    ranked = rank_configs({"winner": [r_win], "loser": [r_loss]}, min_trades=1)
    assert ranked[0]["name"] == "winner"
    assert ranked[0]["expectancy"] > Decimal("0")
    assert ranked[1]["name"] == "loser"
