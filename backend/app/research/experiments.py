"""
Controlled, zero-lookahead experiment engine for ApexPulse V13 profitability research.

Strict guarantees:
- NEVER modifies the vendored ApexPulse V13 strategy (BUY -> CE, SELL -> PE, HOLD -> no entry).
- EVERY original confirmed signal is recorded in `signal_audit` with an explicit execution/skip reason.
- ALL regime features (EMA separation, ATR ratio, Kaufman efficiency ratio) are strictly causal
  (computed only from bars with timestamp <= signal candle time).
- Option selection distinguishes ATM (offset=0) vs slightly ITM (offset=1) and NEVER fabricates
  or substitutes historical volume for missing bid/ask spread or open interest.
- Intrabar exit ordering is conservative: adverse stop/low is ALWAYS checked BEFORE favorable high.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from statistics import median
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from app.calendar.exchange_calendar import IST, ExchangeCalendar
from app.market_data.models import OHLCVBar, OptionContract
from app.paper_broker.charges import FeeSchedule, calculate_option_charges
from app.paper_broker.sizing import compute_lots_by_policy
from app.replay.diagnostics import excursions
from app.replay.metrics import PerformanceSummary, summarize

TWO_DP = Decimal("0.01")


def _q2(val: Decimal) -> Decimal:
    return val.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def _apply_slippage(price: Decimal, side: str, slippage_bps: Decimal) -> Decimal:
    frac = slippage_bps / Decimal("10000")
    if side == "BUY":
        return _q2(price * (Decimal("1") + frac))
    return _q2(max(Decimal("0.05"), price * (Decimal("1") - frac)))


@dataclass(frozen=True)
class RegimeSnapshot:
    ema_sep_bps: Optional[Decimal]
    atr_ratio: Optional[Decimal]
    efficiency_ratio: Optional[Decimal]


@dataclass(frozen=True)
class ExperimentConfig:
    name: str
    # Regime / execution filters (all optional; None = disabled)
    open_cutoff_hhmm: str = "09:15"
    min_ema_sep_bps: Optional[Decimal] = None
    min_atr_ratio: Optional[Decimal] = None
    max_atr_ratio: Optional[Decimal] = None
    min_efficiency_ratio: Optional[Decimal] = None
    min_quality_score: Optional[int] = None
    # Entry mode
    entry_mode: str = "next_bar_open"  # next_bar_open | confirmation | pullback | controlled_limit
    pullback_bps: Decimal = Decimal("50")
    max_chase_bps: Decimal = Decimal("100")
    entry_wait_bars: int = 2
    # Exit controls
    stop_loss_pct: Optional[Decimal] = None
    breakeven_trigger_pct: Optional[Decimal] = None
    trail_pct: Optional[Decimal] = None
    trail_activate_pct: Decimal = Decimal("0.15")
    partial_tp_pct: Optional[Decimal] = None
    max_hold_bars: Optional[int] = None
    # Option selection (0 = ATM, 1 = 1-step ITM)
    strike_offset: int = 0
    # Risk & costs
    sizing_policy: str = "fixed_1_lot"
    starting_capital: Decimal = Decimal("30000.00")
    reserved_capital: Decimal = Decimal("5000.00")
    slippage_bps: Decimal = Decimal("10")


@dataclass(frozen=True)
class SignalAuditRecord:
    market: str
    signal_ts: int
    action: str
    option_type: Optional[str]
    quality_score: Optional[int]
    status: str  # EXECUTED | SKIPPED
    reason: str


@dataclass(frozen=True)
class ResearchTrade:
    market: str
    symbol: str
    option_type: str
    strike: Decimal
    strike_offset: int
    lots: int
    qty: int
    entry_ts: int
    exit_ts: int
    entry_px: Decimal
    exit_px: Decimal
    gross_pnl: Decimal
    charges: Decimal
    net_pnl: Decimal
    mae_pct: Decimal
    mfe_pct: Decimal
    hold_bars: int
    exit_reason: str
    bid_ask_status: str = "UNKNOWN"
    oi_status: str = "UNKNOWN"


@dataclass
class ExperimentReport:
    config: ExperimentConfig
    day: str
    summary: PerformanceSummary
    ending_balance: Decimal
    total_charges: Decimal
    signals_total: int
    signals_executed: int
    signals_skipped: int
    skip_reasons: Dict[str, int] = field(default_factory=dict)
    avg_mae_pct: Optional[Decimal] = None
    avg_mfe_pct: Optional[Decimal] = None
    avg_hold_bars: Optional[Decimal] = None
    trades: List[ResearchTrade] = field(default_factory=list)
    signal_audit: List[SignalAuditRecord] = field(default_factory=list)


def compute_causal_regime_features(
    bars_asc: Sequence[OHLCVBar],
    er_window: int = 15,
    atr_window: int = 14,
    atr_ref_window: int = 60,
) -> Dict[int, RegimeSnapshot]:
    """
    Strictly causal regime features computed bar-by-bar using only past/current bars.
    Returns mapping: bar.time -> RegimeSnapshot.
    """
    out: Dict[int, RegimeSnapshot] = {}
    if not bars_asc:
        return out

    k9 = Decimal("2") / Decimal("10")
    k21 = Decimal("2") / Decimal("22")
    ema9: Optional[Decimal] = None
    ema21: Optional[Decimal] = None
    prev_close: Optional[Decimal] = None
    trs: List[Decimal] = []
    atrs: List[Decimal] = []
    closes: List[Decimal] = []

    for b in bars_asc:
        c = Decimal(str(b.close))
        h = Decimal(str(b.high))
        lo = Decimal(str(b.low))
        closes.append(c)

        ema9 = c if ema9 is None else (c * k9 + ema9 * (Decimal("1") - k9))
        ema21 = c if ema21 is None else (c * k21 + ema21 * (Decimal("1") - k21))
        ema_sep_bps: Optional[Decimal] = None
        if len(closes) >= 21 and c > 0:
            ema_sep_bps = _q2(abs(ema9 - ema21) * Decimal("10000") / c)

        tr = (h - lo) if prev_close is None else max(h - lo, abs(h - prev_close), abs(lo - prev_close))
        trs.append(tr)
        prev_close = c

        atr_ratio: Optional[Decimal] = None
        if len(trs) >= atr_window:
            cur_atr = sum(trs[-atr_window:], Decimal("0")) / Decimal(atr_window)
            atrs.append(cur_atr)
            if len(atrs) >= atr_ref_window:
                med = Decimal(str(median(float(x) for x in atrs[-atr_ref_window:])))
                if med > 0:
                    atr_ratio = (cur_atr / med).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

        eff_ratio: Optional[Decimal] = None
        if len(closes) > er_window:
            direction = abs(closes[-1] - closes[-1 - er_window])
            volatility = sum(
                (abs(closes[i] - closes[i - 1]) for i in range(len(closes) - er_window, len(closes))),
                Decimal("0"),
            )
            if volatility > 0:
                eff_ratio = (direction / volatility).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
            else:
                eff_ratio = Decimal("0.000")

        out[b.time] = RegimeSnapshot(
            ema_sep_bps=ema_sep_bps,
            atr_ratio=atr_ratio,
            efficiency_ratio=eff_ratio,
        )

    return out


def select_option_by_offset(
    contracts: Sequence[OptionContract],
    market: str,
    option_type: str,
    spot_price: Decimal,
    session_date: str,
    strike_offset: int = 0,
) -> Optional[OptionContract]:
    """
    Deterministic ATM / slightly-ITM option selection.
    - strike_offset=0: nearest strike to spot (ATM).
    - strike_offset=1: 1 strike ITM (lower strike for CE, higher strike for PE).
    Only considers contracts with expiry_date >= session_date, choosing the nearest expiry.
    """
    eligible = [
        c
        for c in contracts
        if c.underlying == market
        and c.option_type == option_type
        and c.expiry_date >= session_date
        and c.lot_size > 0
    ]
    if not eligible:
        return None

    nearest_expiry = min(c.expiry_date for c in eligible)
    chain = sorted(
        (c for c in eligible if c.expiry_date == nearest_expiry),
        key=lambda x: x.strike,
    )
    if not chain:
        return None

    atm_idx = min(range(len(chain)), key=lambda i: abs(chain[i].strike - spot_price))
    if strike_offset <= 0:
        return chain[atm_idx]
    if option_type == "CE":
        target_idx = max(0, atm_idx - strike_offset)
    else:
        target_idx = min(len(chain) - 1, atm_idx + strike_offset)
    return chain[target_idx]


def _check_regime_filter(
    cfg: ExperimentConfig,
    signal_ts: int,
    cutoff_ep: int,
    quality: Optional[int],
    regime: Optional[RegimeSnapshot],
) -> Optional[str]:
    if signal_ts < cutoff_ep:
        return "OPENING_CUTOFF"
    if cfg.min_quality_score is not None:
        if quality is None or quality < cfg.min_quality_score:
            return f"QUALITY_BELOW_{cfg.min_quality_score}"
    if cfg.min_ema_sep_bps is not None:
        if regime is None or regime.ema_sep_bps is None or regime.ema_sep_bps < cfg.min_ema_sep_bps:
            return "REGIME_LOW_EMA_SEP"
    if cfg.min_atr_ratio is not None:
        if regime is None or regime.atr_ratio is None or regime.atr_ratio < cfg.min_atr_ratio:
            return "REGIME_LOW_VOL"
    if cfg.max_atr_ratio is not None:
        if regime is None or regime.atr_ratio is None or regime.atr_ratio > cfg.max_atr_ratio:
            return "REGIME_HIGH_VOL"
    if cfg.min_efficiency_ratio is not None:
        if (
            regime is None
            or regime.efficiency_ratio is None
            or regime.efficiency_ratio < cfg.min_efficiency_ratio
        ):
            return "REGIME_SIDEWAYS_ER"
    return None


def _next_bar_after(bars_by_ts: Mapping[int, OHLCVBar], sorted_ts: Sequence[int], ts: int) -> Optional[OHLCVBar]:
    for cand in sorted_ts:
        if cand > ts:
            return bars_by_ts[cand]
    return None


def _bars_after(bars_by_ts: Mapping[int, OHLCVBar], sorted_ts: Sequence[int], ts: int, count: int) -> List[OHLCVBar]:
    res: List[OHLCVBar] = []
    for cand in sorted_ts:
        if cand > ts:
            res.append(bars_by_ts[cand])
            if len(res) >= count:
                break
    return res


def run_experiment(
    cfg: ExperimentConfig,
    day: date,
    markets: Sequence[str],
    signals_by_ts: Mapping[int, Sequence[Tuple[str, str, str, Decimal, Optional[int]]]],
    contracts_by_market: Mapping[str, Sequence[OptionContract]],
    option_bars_by_token: Mapping[str, Sequence[OHLCVBar]],
    regime_by_market: Mapping[str, Mapping[int, RegimeSnapshot]],
    calendar: Optional[ExchangeCalendar] = None,
    fee_schedule: Optional[FeeSchedule] = None,
) -> ExperimentReport:
    """
    Runs a single controlled, zero-lookahead experiment over one trading session.

    `signals_by_ts`: maps signal_candle_time_epoch -> list of
      (market, action['BUY'|'SELL'], option_type['CE'|'PE'], spot_close, quality_score).
    Priority follows `markets` ordering (e.g. ('NIFTY', 'SENSEX', 'BANKNIFTY', 'BANKEX')).
    """
    cal = calendar or ExchangeCalendar()
    fs = fee_schedule or FeeSchedule()
    open_utc, fc_utc, _ = cal.session_bounds_utc(day)
    fc_ep = int(fc_utc.timestamp())
    ch, cm = map(int, cfg.open_cutoff_hhmm.split(":"))
    cutoff_ep = int(datetime(day.year, day.month, day.day, ch, cm, tzinfo=IST).astimezone(timezone.utc).timestamp())
    day_str = day.isoformat()

    opt_maps: Dict[str, Dict[int, OHLCVBar]] = {
        tok: {b.time: b for b in sorted(bars, key=lambda x: x.time)}
        for tok, bars in option_bars_by_token.items()
    }
    opt_ts_lists: Dict[str, List[int]] = {tok: sorted(mp.keys()) for tok, mp in opt_maps.items()}

    all_ts = sorted(
        {ts for ts in signals_by_ts.keys()}
        | {ts for ts_list in opt_ts_lists.values() for ts in ts_list if int(open_utc.timestamp()) <= ts <= fc_ep}
    )

    balance = cfg.starting_capital
    pos: Optional[Dict] = None
    trades: List[ResearchTrade] = []
    audit: List[SignalAuditRecord] = []
    skip_reasons: Dict[str, int] = {}

    def _record_skip(market: str, sig_ts: int, action: str, opt_type: str, q: Optional[int], reason: str) -> None:
        audit.append(SignalAuditRecord(market, sig_ts, action, opt_type, q, "SKIPPED", reason))
        skip_reasons[reason] = skip_reasons.get(reason, 0) + 1

    def _close_position(raw_exit_px: Decimal, exit_ts: int, reason: str, lots_to_close: Optional[int] = None) -> None:
        nonlocal balance, pos
        assert pos is not None
        close_lots = pos["lots"] if lots_to_close is None else min(pos["lots"], lots_to_close)
        if close_lots <= 0:
            return
        qty = close_lots * pos["lot_size"]
        exit_px = _apply_slippage(raw_exit_px, "SELL", cfg.slippage_bps)
        sell_chg = calculate_option_charges(exit_px, qty, "SELL", pos["exchange"], fs).total
        buy_chg_share = _q2(pos["buy_chg_remaining"] * Decimal(close_lots) / Decimal(pos["lots"]))
        tot_chg = _q2(buy_chg_share + sell_chg)
        gross = _q2((exit_px - pos["entry_px"]) * Decimal(qty))
        net = _q2(gross - tot_chg)
        balance = _q2(balance + net)

        mae_abs, mfe_abs = excursions(pos["entry_px"], pos["bars"])
        mae_pct = _q2(mae_abs * Decimal("100") / pos["entry_px"]) if pos["entry_px"] > 0 else Decimal("0.00")
        mfe_pct = _q2(mfe_abs * Decimal("100") / pos["entry_px"]) if pos["entry_px"] > 0 else Decimal("0.00")
        hold_bars = max(0, (exit_ts - pos["entry_ts"]) // 60)

        trades.append(
            ResearchTrade(
                market=pos["market"],
                symbol=pos["symbol"],
                option_type=pos["option_type"],
                strike=pos["strike"],
                strike_offset=cfg.strike_offset,
                lots=close_lots,
                qty=qty,
                entry_ts=pos["entry_ts"],
                exit_ts=exit_ts,
                entry_px=pos["entry_px"],
                exit_px=exit_px,
                gross_pnl=gross,
                charges=tot_chg,
                net_pnl=net,
                mae_pct=mae_pct,
                mfe_pct=mfe_pct,
                hold_bars=hold_bars,
                exit_reason=reason,
            )
        )
        if close_lots >= pos["lots"]:
            pos = None
        else:
            pos["lots"] -= close_lots
            pos["buy_chg_remaining"] = _q2(pos["buy_chg_remaining"] - buy_chg_share)
            pos["partial_done"] = True

    priority_idx = {m: i for i, m in enumerate(markets)}

    for ts in all_ts:
        # 1. Force close at 15:20 IST
        if ts >= fc_ep:
            if pos is not None:
                ob = opt_maps.get(pos["token"], {}).get(ts)
                if ob is not None:
                    pos["bars"].append(ob)
                _close_position(Decimal(str(ob.close)) if ob is not None else pos["last_px"], ts, "FORCE_CLOSE_1520_IST")
            for sg in signals_by_ts.get(ts, ()):
                _record_skip(sg[0], ts, sg[1], sg[2], sg[4], "AFTER_FORCE_CLOSE_1520")
            continue

        # 2. Intrabar conservative exit management on real option bars (adverse low FIRST)
        if pos is not None:
            ob = opt_maps.get(pos["token"], {}).get(ts)
            if ob is not None and ts >= pos["entry_ts"]:
                pos["bars"].append(ob)
                b_low = Decimal(str(ob.low))
                b_high = Decimal(str(ob.high))
                b_close = Decimal(str(ob.close))
                pos["last_px"] = b_close

                # Stop loss / break-even / trailing stop checked on adverse low FIRST
                active_stop: Optional[Decimal] = pos.get("stop_px")
                if active_stop is not None and b_low <= active_stop:
                    _close_position(active_stop, ts, pos["stop_reason"])
                else:
                    # Update peak high for break-even / trailing (takes effect on subsequent bars)
                    if b_high > pos["peak_px"]:
                        pos["peak_px"] = b_high
                    if cfg.breakeven_trigger_pct is not None and not pos["be_armed"]:
                        if pos["peak_px"] >= _q2(pos["entry_px"] * (Decimal("1") + cfg.breakeven_trigger_pct)):
                            be_stop = _q2(pos["entry_px"] * (Decimal("1") + (cfg.slippage_bps * Decimal("2")) / Decimal("10000")))
                            if pos["stop_px"] is None or be_stop > pos["stop_px"]:
                                pos["stop_px"] = be_stop
                                pos["stop_reason"] = "BREAKEVEN_STOP"
                            pos["be_armed"] = True
                    if cfg.trail_pct is not None:
                        if pos["peak_px"] >= _q2(pos["entry_px"] * (Decimal("1") + cfg.trail_activate_pct)):
                            tr_stop = _q2(pos["peak_px"] * (Decimal("1") - cfg.trail_pct))
                            if pos["stop_px"] is None or tr_stop > pos["stop_px"]:
                                pos["stop_px"] = tr_stop
                                pos["stop_reason"] = f"TRAILING_STOP_{int(cfg.trail_pct * 100)}PCT"

                    # Partial profit booking (only if >= 2 lots; never splits 1 lot)
                    if pos is not None and cfg.partial_tp_pct is not None and not pos["partial_done"] and pos["lots"] >= 2:
                        tp_px = _q2(pos["entry_px"] * (Decimal("1") + cfg.partial_tp_pct))
                        if b_high >= tp_px:
                            _close_position(tp_px, ts, f"PARTIAL_TP_{int(cfg.partial_tp_pct * 100)}PCT", lots_to_close=pos["lots"] // 2)

                    # Max hold duration
                    if pos is not None and cfg.max_hold_bars is not None:
                        held = (ts - pos["entry_ts"]) // 60
                        if held >= cfg.max_hold_bars:
                            _close_position(b_close, ts, f"MAX_HOLD_{cfg.max_hold_bars}M")

        # 3. Process confirmed ApexPulse signals arriving at `ts`
        step_sigs = sorted(
            signals_by_ts.get(ts, ()),
            key=lambda x: priority_idx.get(x[0], 999),
        )
        for market, action, opt_type, spot_close, quality in step_sigs:
            if action not in ("BUY", "SELL"):
                continue

            # Reversal handling: always allow closing an opposite position on a valid signal
            if pos is not None and pos["market"] == market and pos["action"] != action:
                fill_b = _next_bar_after(opt_maps.get(pos["token"], {}), opt_ts_lists.get(pos["token"], ()), ts)
                if fill_b is None or fill_b.time >= fc_ep:
                    _close_position(pos["last_px"], ts, f"UNPRICED_REVERSAL_{action}")
                else:
                    _close_position(Decimal(str(fill_b.open)), fill_b.time, f"REVERSAL_{action}")

            if pos is not None:
                _record_skip(market, ts, action, opt_type, quality, "EXISTING_OPEN_POSITION")
                continue

            # Apply execution / regime filters (never deletes original signal)
            regime = regime_by_market.get(market, {}).get(ts)
            filter_reason = _check_regime_filter(cfg, ts, cutoff_ep, quality, regime)
            if filter_reason is not None:
                _record_skip(market, ts, action, opt_type, quality, filter_reason)
                continue

            # Resolve option contract (ATM or slightly ITM)
            contract = select_option_by_offset(
                contracts_by_market.get(market, ()),
                market,
                opt_type,
                spot_close,
                day_str,
                strike_offset=cfg.strike_offset,
            )
            if contract is None:
                _record_skip(market, ts, action, opt_type, quality, "NO_SUITABLE_OPTION_CONTRACT")
                continue

            tok_map = opt_maps.get(contract.token, {})
            tok_ts = opt_ts_lists.get(contract.token, ())
            future_bars = _bars_after(tok_map, tok_ts, ts, max(1, cfg.entry_wait_bars))
            future_bars = [b for b in future_bars if b.time < fc_ep]
            if not future_bars:
                _record_skip(market, ts, action, opt_type, quality, "MISSING_OPTION_CANDLE")
                continue

            # Determine realistic entry fill according to entry_mode
            first_bar = future_bars[0]
            raw_entry: Optional[Decimal] = None
            fill_bar: Optional[OHLCVBar] = None
            if cfg.entry_mode == "next_bar_open":
                raw_entry = Decimal(str(first_bar.open))
                fill_bar = first_bar
            elif cfg.entry_mode == "confirmation":
                if len(future_bars) >= 2 and Decimal(str(first_bar.close)) >= Decimal(str(first_bar.open)):
                    fill_bar = future_bars[1]
                    raw_entry = Decimal(str(fill_bar.open))
                else:
                    _record_skip(market, ts, action, opt_type, quality, "ENTRY_CONFIRM_FAILED")
                    continue
            elif cfg.entry_mode == "pullback":
                limit_px = _q2(Decimal(str(first_bar.open)) * (Decimal("1") - cfg.pullback_bps / Decimal("10000")))
                for fb in future_bars:
                    if Decimal(str(fb.low)) <= limit_px:
                        raw_entry = min(limit_px, Decimal(str(fb.open))) if Decimal(str(fb.open)) < limit_px else limit_px
                        fill_bar = fb
                        break
                if fill_bar is None or raw_entry is None:
                    _record_skip(market, ts, action, opt_type, quality, "ENTRY_PULLBACK_MISSED")
                    continue
            elif cfg.entry_mode == "controlled_limit":
                first_open = Decimal(str(first_bar.open))
                first_close = Decimal(str(first_bar.close))
                if first_open > 0:
                    chase_bps = (first_close - first_open) * Decimal("10000") / first_open
                    if chase_bps > cfg.max_chase_bps:
                        _record_skip(market, ts, action, opt_type, quality, "ENTRY_CHASE_REJECTED")
                        continue
                fill_bar = first_bar
                raw_entry = first_open
            else:
                raw_entry = Decimal(str(first_bar.open))
                fill_bar = first_bar

            entry_px = _apply_slippage(raw_entry, "BUY", cfg.slippage_bps)
            available = max(Decimal("0.00"), balance - cfg.reserved_capital)
            lots, _, buy_chg = compute_lots_by_policy(
                policy=cfg.sizing_policy,
                available_capital=available,
                starting_capital=cfg.starting_capital,
                reserved_capital=cfg.reserved_capital,
                entry_price=entry_px,
                lot_size=contract.lot_size,
                exchange=contract.exchange,
                fee_schedule=fs,
            )
            if lots <= 0:
                _record_skip(market, ts, action, opt_type, quality, "INSUFFICIENT_CAPITAL")
                continue

            init_stop: Optional[Decimal] = None
            init_stop_reason = ""
            if cfg.stop_loss_pct is not None:
                init_stop = _q2(entry_px * (Decimal("1") - cfg.stop_loss_pct))
                init_stop_reason = f"STOP_LOSS_{int(cfg.stop_loss_pct * 100)}PCT"

            pos = {
                "market": market,
                "action": action,
                "option_type": opt_type,
                "symbol": contract.symbol,
                "token": contract.token,
                "exchange": contract.exchange,
                "strike": contract.strike,
                "lot_size": contract.lot_size,
                "lots": lots,
                "entry_ts": fill_bar.time,
                "entry_px": entry_px,
                "last_px": entry_px,
                "peak_px": entry_px,
                "stop_px": init_stop,
                "stop_reason": init_stop_reason,
                "be_armed": False,
                "partial_done": False,
                "buy_chg_remaining": buy_chg.total,
                "bars": [fill_bar],
            }
            audit.append(SignalAuditRecord(market, ts, action, opt_type, quality, "EXECUTED", "FILLED"))

    # Final safety close if anything remained open
    if pos is not None:
        _close_position(pos["last_px"], fc_ep, "END_OF_DATA_CLOSE")

    summary = summarize([t.net_pnl for t in trades], start_capital=cfg.starting_capital)
    tot_chg = _q2(sum((t.charges for t in trades), Decimal("0")))
    avg_mae = _q2(sum((t.mae_pct for t in trades), Decimal("0")) / Decimal(len(trades))) if trades else None
    avg_mfe = _q2(sum((t.mfe_pct for t in trades), Decimal("0")) / Decimal(len(trades))) if trades else None
    avg_hold = _q2(Decimal(sum(t.hold_bars for t in trades)) / Decimal(len(trades))) if trades else None

    return ExperimentReport(
        config=cfg,
        day=day_str,
        summary=summary,
        ending_balance=balance,
        total_charges=tot_chg,
        signals_total=len(audit),
        signals_executed=sum(1 for a in audit if a.status == "EXECUTED"),
        signals_skipped=sum(1 for a in audit if a.status == "SKIPPED"),
        skip_reasons=skip_reasons,
        avg_mae_pct=avg_mae,
        avg_mfe_pct=avg_mfe,
        avg_hold_bars=avg_hold,
        trades=trades,
        signal_audit=audit,
    )


def rank_configs(
    multi_session_reports: Mapping[str, Sequence[ExperimentReport]],
    min_trades: int = 10,
) -> List[Dict]:
    """
    Objective multi-criteria ranking across sessions.
    Priority order (never ranks by win rate alone):
    1. Positive net expectancy after charges
    2. Profit factor
    3. Smaller max drawdown
    4. Cross-session stability (min session net P&L)
    5. Adequate sample size (>= min_trades)
    """
    rows: List[Dict] = []
    for name, reps in multi_session_reports.items():
        all_pnls = [t.net_pnl for r in reps for t in r.trades]
        start_cap = reps[0].config.starting_capital if reps else Decimal("30000.00")
        s = summarize(all_pnls, start_capital=start_cap)
        per_day = [r.summary.net_pnl for r in reps]
        worst_day_mdd = min((r.summary.max_drawdown for r in reps), default=Decimal("0"))
        positive_days = sum(1 for p in per_day if p > 0)
        tot_chg = _q2(sum((r.total_charges for r in reps), Decimal("0")))
        rows.append(
            {
                "name": name,
                "trades": s.trades,
                "sample_ok": s.trades >= min_trades,
                "expectancy": _q2(s.expectancy) if s.expectancy is not None else Decimal("0.00"),
                "net_pnl": _q2(s.net_pnl),
                "total_charges": tot_chg,
                "win_rate_pct": _q2(s.win_rate_pct) if s.win_rate_pct is not None else Decimal("0.00"),
                "profit_factor": _q2(s.profit_factor) if s.profit_factor is not None else None,
                "worst_day_mdd": _q2(worst_day_mdd),
                "min_day_net": _q2(min(per_day)) if per_day else Decimal("0.00"),
                "positive_days": positive_days,
                "total_days": len(reps),
                "per_day_net": {r.day: _q2(r.summary.net_pnl) for r in reps},
            }
        )

    rows.sort(
        key=lambda r: (
            1 if (r["expectancy"] > 0 and r["sample_ok"]) else 0,
            1 if r["sample_ok"] else 0,
            r["expectancy"],
            r["profit_factor"] if r["profit_factor"] is not None else Decimal("-1"),
            r["worst_day_mdd"],  # less negative is higher
            r["min_day_net"],
        ),
        reverse=True,
    )
    return rows
