from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, List, Optional

from app.calendar.exchange_calendar import ExchangeCalendar
from app.config import (
    DEFAULT_REPLAY_SCHEDULE_IST,
    LOCKED_SIZING_POLICY,
    LOCKED_STARTING_CAPITAL_INR,
    PRIMARY_STRATEGY_ID,
    PRIORITY_ORDER,
)
from app.instruments.resolver import select_near_atm_option_contract
from app.market_data.candles_10m import TenMinuteCandleAggregator, aggregate_1m_to_10m_bars
from app.market_data.candles_15m import FifteenMinuteCandleAggregator, aggregate_1m_to_15m_bars
from app.market_data.models import OHLCVBar, OptionContract
from app.market_data.validator import validate_and_clean_candles
from app.paper_broker.broker import PaperBroker, PaperTrade
from app.strategy.adapter import ApexPulseAdapter
from app.strategy.bollinger import (
    BOLLINGER_STRATEGY_ID,
    BOLLINGER_STRATEGY_VERSION,
    BOLLINGER_TIMEFRAME,
    Bollinger20x2x15mBrain,
)
from app.strategy.bollinger_10m import (
    BOLLINGER_10M_STRATEGY_ID,
    BOLLINGER_10M_STRATEGY_VERSION,
    BOLLINGER_10M_TIMEFRAME,
    Bollinger20x2x10mBrain,
)
from app.strategy.donchian import (
    DONCHIAN_STRATEGY_ID,
    DONCHIAN_STRATEGY_VERSION,
    DONCHIAN_TIMEFRAME,
    Donchian10x15mBrain,
)

TWO_DP = Decimal("0.01")
MAX_FILL_GAP_SECONDS = 120  # Actual option candle must exist within 2 minutes; never synthetic.


def _q2(val: Decimal) -> Decimal:
    return val.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def _next_actual_bar(
    opt_map: Dict[int, OHLCVBar],
    ts: int,
    max_gap: int = MAX_FILL_GAP_SECONDS,
) -> Optional[OHLCVBar]:
    """First REAL option candle strictly after ts, within max_gap seconds. Never synthetic (P1-1 / M1)."""
    later = [t for t in opt_map if t > ts]
    if not later:
        return None
    nxt = min(later)
    return opt_map[nxt] if nxt - ts <= max_gap else None


@dataclass
class ReplayDataQuality:
    status: str  # VERIFIED_ACTUAL | INDEX_ONLY | PARTIAL_COVERAGE | MISSING_OPTION_DATA | RATE_LIMITED | PROVIDER_ERROR | BLOCKED_MISSING_DATA | UNAVAILABLE
    underlying_data_verified: bool
    option_data_verified: bool
    coverage_percent: Optional[Decimal]
    missing_contracts: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    provider_errors: List[str] = field(default_factory=list)


@dataclass
class ReplayMarketProgress:
    market: str
    state: str  # QUEUED | CHECKING_DATA | PROCESSING_MARKETS | COMPLETED | INCOMPLETE | BLOCKED | FAILED
    progress_percent: int
    candles_processed: int
    candles_expected: int
    trades_count: int
    data_quality: ReplayDataQuality
    message: str
    updated_at: str


@dataclass
class ReplayMarketResult:
    market: str
    trades: int
    winning_trades: int
    losing_trades: int
    win_rate_percent: Optional[Decimal]
    gross_pnl: Decimal
    charges: Decimal
    net_pnl: Decimal
    data_quality: ReplayDataQuality


@dataclass
class ReplaySessionRecord:
    id: str
    trading_date: str
    state: str  # QUEUED | CHECKING_CALENDAR | CHECKING_DATA | PROCESSING_MARKETS | COMPLETED | INCOMPLETE | BLOCKED | FAILED
    progress_percent: int
    started_at: str
    completed_at: Optional[str]
    scheduled_for_ist: str
    overall_data_quality: ReplayDataQuality
    markets: List[ReplayMarketProgress]
    total_trades: int
    net_pnl: Decimal
    errors: List[str]
    warnings: List[str]
    session_key: str
    checkpoints: Dict[str, str] = field(default_factory=dict)


@dataclass
class ReplayReportRecord:
    session_id: str
    trading_date: str
    state: str
    overall_result_label: str
    starting_capital: Decimal
    ending_capital: Decimal
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate_percent: Optional[Decimal]
    gross_pnl: Decimal
    total_charges: Decimal
    net_pnl: Decimal
    max_drawdown: Optional[Decimal]
    data_quality: ReplayDataQuality
    market_results: List[ReplayMarketResult]
    trades: List[PaperTrade]
    execution_assumptions: List[str]
    generated_at: str


class FullReplayEngine:
    """
    Consolidated Previous Trading Day Replay across NIFTY, SENSEX, BANKNIFTY, and BANKEX.

    Strict integrity guarantees:
    - Uses ONLY the latest completed exchange trading session (calendar-aware).
    - Runs the EXACT SAME ApexPulse V13 Python brain as Live Paper.
    - Uses ONLY actual historical option-contract 1m candles (NEVER synthesizes or estimates).
    - Missing required historical option data marks the market and overall session
      INCOMPLETE or BLOCKED — NEVER COMPLETED.
    - Strictly isolated inside the REPLAY broker account (NEVER touches LIVE_PAPER).
    - Retains latest 15 consolidated reports in accessible history.
    """

    def __init__(
        self,
        calendar: ExchangeCalendar,
        min_coverage_pct: Decimal = Decimal("90.00"),
        slippage_bps: Decimal = Decimal("10"),
        scheduled_for_ist: str = DEFAULT_REPLAY_SCHEDULE_IST,
        fill_on_next_bar: bool = True,
        entry_cutoff_seconds: int = 0,
        strategy_id: str = PRIMARY_STRATEGY_ID,
        sizing_policy: str = LOCKED_SIZING_POLICY,
    ) -> None:
        self.calendar = calendar
        self.min_coverage_pct = min_coverage_pct
        self.slippage_bps = slippage_bps
        self.scheduled_for_ist = scheduled_for_ist
        self.fill_on_next_bar = fill_on_next_bar
        self.entry_cutoff_seconds = entry_cutoff_seconds
        self.strategy_id = strategy_id
        self.sizing_policy = sizing_policy
        if strategy_id == BOLLINGER_10M_STRATEGY_ID:
            self.strategy_version = BOLLINGER_10M_STRATEGY_VERSION
            self.strategy_timeframe = BOLLINGER_10M_TIMEFRAME
        elif strategy_id == BOLLINGER_STRATEGY_ID:
            self.strategy_version = BOLLINGER_STRATEGY_VERSION
            self.strategy_timeframe = BOLLINGER_TIMEFRAME
        elif strategy_id == DONCHIAN_STRATEGY_ID:
            self.strategy_version = DONCHIAN_STRATEGY_VERSION
            self.strategy_timeframe = DONCHIAN_TIMEFRAME
        else:
            self.strategy_version = "apexpulse-v13.1m"
            self.strategy_timeframe = "1m"
        self.sessions: Dict[str, ReplaySessionRecord] = {}
        self.reports: Dict[str, ReplayReportRecord] = {}
        self.history_order: List[str] = []

    def _apply_slippage(self, price: Decimal, side: str) -> Decimal:
        """Conservative modeled fill price from actual option candle (never synthetic option series)."""
        factor = self.slippage_bps / Decimal("10000")
        if side == "BUY":
            return _q2(price * (Decimal("1") + factor))
        return _q2(max(Decimal("0.05"), price * (Decimal("1") - factor)))

    def run_consolidated_replay(
        self,
        underlying_bars_by_market: Dict[str, List[OHLCVBar]],
        option_contracts_by_market: Dict[str, List[OptionContract]],
        option_bars_by_token: Dict[str, List[OHLCVBar]],
        trading_date: Optional[date] = None,
        now_utc: Optional[datetime] = None,
        warmup_bars_by_market: Optional[Dict[str, List[OHLCVBar]]] = None,
        provider_errors_by_market: Optional[Dict[str, List[str]]] = None,
        existing_checkpoints: Optional[Dict[str, str]] = None,
    ) -> tuple[ReplaySessionRecord, ReplayReportRecord]:
        now = now_utc or datetime.now(timezone.utc)
        target_day = trading_date or self.calendar.latest_completed_trading_day(now)
        trading_date_str = target_day.isoformat()
        open_utc, force_close_utc, close_utc = self.calendar.session_bounds_utc(target_day)
        force_close_epoch = int(force_close_utc.timestamp())

        session_id = f"rpl-{target_day.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8]}"
        session_key = f"REPLAY:{trading_date_str}:{self.strategy_version}"

        # Strictly isolated REPLAY broker instance
        replay_broker = PaperBroker(sizing_policy=self.sizing_policy)
        replay_broker.reset_replay_account()
        replay_acct = replay_broker.get_account("REPLAY")

        market_progress: List[ReplayMarketProgress] = []
        market_results: List[ReplayMarketResult] = []
        all_missing_contracts: List[str] = []
        all_warnings: List[str] = []
        all_errors: List[str] = []
        checkpoints: Dict[str, str] = dict(existing_checkpoints or {})

        # Pre-validate underlying & option series per market
        validated_underlying: Dict[str, List[OHLCVBar]] = {}
        validated_options: Dict[str, Dict[int, OHLCVBar]] = {}
        market_dq: Dict[str, ReplayDataQuality] = {}
        market_expected: Dict[str, int] = {}

        for market in PRIORITY_ORDER:
            raw_u = underlying_bars_by_market.get(market, [])
            p_errs = list((provider_errors_by_market or {}).get(market, []))
            clean_u, u_report = validate_and_clean_candles(
                raw_bars=raw_u,
                interval_seconds=60,
                session_start_utc=open_utc,
                session_end_utc=close_utc,
                now_utc=now,
                min_coverage_pct=self.min_coverage_pct,
            )
            validated_underlying[market] = clean_u
            market_expected[market] = u_report.expected_bars

            if not u_report.valid:
                market_dq[market] = ReplayDataQuality(
                    status="PROVIDER_ERROR" if p_errs else "BLOCKED_MISSING_DATA",
                    underlying_data_verified=False,
                    option_data_verified=False,
                    coverage_percent=u_report.coverage_pct,
                    warnings=list(u_report.warnings),
                    provider_errors=p_errs + list(u_report.errors),
                )
            else:
                market_dq[market] = ReplayDataQuality(
                    status="INDEX_ONLY",
                    underlying_data_verified=True,
                    option_data_verified=False,
                    coverage_percent=u_report.coverage_pct,
                    warnings=list(u_report.warnings),
                    provider_errors=p_errs,
                )

        # Build chronological simulation per market using active strategy brain
        # Respect one-position-at-a-time strictly chronologically across all 4 markets!
        if self.strategy_id == BOLLINGER_10M_STRATEGY_ID:
            adapters: Dict[str, object] = {
                m: Bollinger20x2x10mBrain(market=m, account_mode="REPLAY")
                for m in PRIORITY_ORDER
            }
            agg_15m: Optional[object] = TenMinuteCandleAggregator()
            # Feed warmup candles aggregated to exact 10m buckets (strictly prior to session open)
            open_epoch = int(open_utc.timestamp())
            for market in PRIORITY_ORDER:
                warmup = [
                    wb for wb in sorted((warmup_bars_by_market or {}).get(market, []), key=lambda b: b.time)
                    if wb.time < open_epoch
                ]
                for wb10 in aggregate_1m_to_10m_bars(warmup):
                    adapters[market].process_bar(wb10, confirmed=True)
        elif self.strategy_id in (BOLLINGER_STRATEGY_ID, DONCHIAN_STRATEGY_ID):
            brain_cls = Bollinger20x2x15mBrain if self.strategy_id == BOLLINGER_STRATEGY_ID else Donchian10x15mBrain
            adapters: Dict[str, object] = {
                m: brain_cls(market=m, account_mode="REPLAY")
                for m in PRIORITY_ORDER
            }
            agg_15m = FifteenMinuteCandleAggregator()
            # Feed warmup candles aggregated to exact 15m buckets (strictly prior to session open)
            open_epoch = int(open_utc.timestamp())
            for market in PRIORITY_ORDER:
                warmup = [
                    wb for wb in sorted((warmup_bars_by_market or {}).get(market, []), key=lambda b: b.time)
                    if wb.time < open_epoch
                ]
                for wb15 in aggregate_1m_to_15m_bars(warmup):
                    adapters[market].process_bar(wb15, confirmed=True)
        else:
            adapters = {
                m: ApexPulseAdapter(market=m, account_mode="REPLAY", htf_mode="tv_historical")
                for m in PRIORITY_ORDER
            }
            agg_15m = None
            open_epoch = int(open_utc.timestamp())
            for market in PRIORITY_ORDER:
                warmup = sorted(
                    (warmup_bars_by_market or {}).get(market, []),
                    key=lambda b: b.time,
                )
                for wb in warmup:
                    if wb.time < open_epoch:
                        adapters[market].process_bar(wb, confirmed=True)

        # Index all session bars by timestamp across all 4 markets
        bars_by_ts: Dict[int, Dict[str, OHLCVBar]] = {}
        for market, bars in validated_underlying.items():
            for bar in bars:
                bars_by_ts.setdefault(bar.time, {})[market] = bar

        # Index option bars by token -> epoch -> bar (validated, NO interpolation; keep report for P1-10)
        for token, raw_opt_bars in option_bars_by_token.items():
            clean_opt, opt_report = validate_and_clean_candles(
                raw_bars=raw_opt_bars,
                interval_seconds=60,
                session_start_utc=open_utc,
                session_end_utc=close_utc,
                now_utc=now,
                min_coverage_pct=Decimal("0.00"),
            )
            validated_options[token] = {b.time: b for b in clean_opt}
            if opt_report.warnings or opt_report.errors:
                for w in opt_report.warnings:
                    all_warnings.append(f"OPTION[{token}]:{w}")
                for e in opt_report.errors:
                    all_warnings.append(f"OPTION[{token}]:{e}")

        equity_curve: List[Decimal] = [LOCKED_STARTING_CAPITAL_INR]
        market_signals_count: Dict[str, int] = {m: 0 for m in PRIORITY_ORDER}
        market_missing: Dict[str, List[str]] = {m: [] for m in PRIORITY_ORDER}
        market_opt_verified: Dict[str, bool] = {m: False for m in PRIORITY_ORDER}
        market_opt_attempted: Dict[str, bool] = {m: False for m in PRIORITY_ORDER}
        market_blocked_by_priority: Dict[str, int] = {m: 0 for m in PRIORITY_ORDER}

        for ts in sorted(bars_by_ts.keys()):
            slice_bars = bars_by_ts[ts]
            ts_iso = datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()

            # Force close at 15:20 IST using actual option candle close (if available)
            if ts >= force_close_epoch:
                if replay_acct.open_position is not None:
                    pos = replay_acct.open_position
                    opt_map = validated_options.get(pos.option_token, {})
                    exit_bar = opt_map.get(ts)
                    if exit_bar is not None:
                        exit_raw = exit_bar.close
                    else:
                        exit_raw = pos.current_price
                        market_dq[pos.market].warnings.append(
                            f"FORCE_CLOSE_USED_LAST_ACTUAL_CANDLE:{pos.option_symbol}"
                        )
                    exit_fill = self._apply_slippage(exit_raw, "SELL")
                    replay_broker.close_position(
                        account_mode="REPLAY",
                        exit_price=exit_fill,
                        exit_reason="FORCE_CLOSE_1520_IST",
                        force_closed=True,
                        exit_time_utc=ts_iso,
                        replay_session_id=session_id,
                    )
                    equity_curve.append(replay_acct.current_balance)
                # P1-3: Still advance strategy adapters during 15:20-15:29 IST; only gate new entries.
                for market in PRIORITY_ORDER:
                    bar = slice_bars.get(market)
                    if bar is not None:
                        if agg_15m is not None:
                            closed_15m = agg_15m.ingest_confirmed_1m(market, bar)
                            if closed_15m is not None:
                                adapters[market].process_bar(closed_15m, confirmed=True)
                        else:
                            adapters[market].process_bar(bar, confirmed=True)
                continue

            # Update mark-to-market on open position if actual candle exists
            if replay_acct.open_position is not None:
                opt_bar = validated_options.get(replay_acct.open_position.option_token, {}).get(ts)
                if opt_bar is not None:
                    replay_acct.open_position.current_price = opt_bar.close
                    replay_acct.open_position.updated_at = ts_iso

            # Process markets in exact priority order: NIFTY > SENSEX > BANKNIFTY > BANKEX
            for market in PRIORITY_ORDER:
                bar = slice_bars.get(market)
                if bar is None:
                    continue
                if agg_15m is not None:
                    closed_15m = agg_15m.ingest_confirmed_1m(market, bar)
                    if closed_15m is None:
                        continue
                    sig = adapters[market].process_bar(closed_15m, confirmed=True)
                else:
                    sig = adapters[market].process_bar(bar, confirmed=True)
                if sig.action not in ("BUY", "SELL"):
                    continue
                market_signals_count[market] += 1

                # Handle opposite signal in same market (Solution 1 + Solution 2)
                if (
                    replay_acct.open_position is not None
                    and replay_acct.open_position.market == market
                    and replay_acct.open_position.option_type != sig.option_type
                ):
                    pos = replay_acct.open_position
                    opt_map_exit = validated_options.get(pos.option_token, {})
                    if self.fill_on_next_bar:
                        exit_bar = _next_actual_bar(opt_map_exit, ts)
                        exit_px_raw = exit_bar.open if exit_bar is not None else None
                        exit_ts_iso = exit_bar.timestamp.isoformat() if exit_bar is not None else ts_iso
                    else:
                        exit_bar = opt_map_exit.get(ts)
                        exit_px_raw = exit_bar.close if exit_bar is not None else None
                        exit_ts_iso = ts_iso

                    if exit_bar is not None and exit_px_raw is not None:
                        replay_broker.close_position(
                            account_mode="REPLAY",
                            exit_price=self._apply_slippage(exit_px_raw, "SELL"),
                            exit_reason=f"OPPOSITE_SIGNAL_{sig.action}",
                            force_closed=False,
                            exit_time_utc=exit_ts_iso,
                            replay_session_id=session_id,
                        )
                        equity_curve.append(replay_acct.current_balance)
                    else:
                        market_dq[market].warnings.append(f"REVERSAL_EXIT_UNPRICED:{pos.option_symbol}")

                if replay_acct.open_position is not None:
                    market_blocked_by_priority[market] += 1
                    continue

                # Optional entry cut-off variant (Solution 5, default 0 = disabled)
                if (
                    self.entry_cutoff_seconds > 0
                    and (force_close_epoch - ts) <= self.entry_cutoff_seconds
                ):
                    market_dq[market].warnings.append(f"ENTRY_CUTOFF:{sig.action}:{ts}")
                    continue

                # Resolve real option contract eligible at trade time
                market_opt_attempted[market] = True
                contract = select_near_atm_option_contract(
                    contracts=option_contracts_by_market.get(market, []),
                    underlying=market,
                    option_type=sig.option_type or "CE",
                    spot_price=sig.close_price,
                    trade_date_iso=trading_date_str,
                )
                if contract is None:
                    missing_label = f"{market} {sig.option_type} near {sig.close_price} ({trading_date_str})"
                    market_missing[market].append(missing_label)
                    continue

                # P1-1 / Solution 1: Earliest executable fill after signal confirmation = NEXT minute open
                opt_map = validated_options.get(contract.token, {})
                if self.fill_on_next_bar:
                    entry_bar = _next_actual_bar(opt_map, ts)
                    if entry_bar is None:
                        market_missing[market].append(contract.symbol)
                        continue
                    if int(entry_bar.time) >= force_close_epoch:
                        continue
                    fill_price = self._apply_slippage(entry_bar.open, "BUY")
                else:
                    next_ts_candidates = sorted(t for t in opt_map.keys() if t >= ts)
                    if not next_ts_candidates:
                        market_missing[market].append(contract.symbol)
                        continue
                    entry_bar = opt_map[next_ts_candidates[0]]
                    fill_price = self._apply_slippage(
                        entry_bar.open if next_ts_candidates[0] > ts else entry_bar.close,
                        "BUY",
                    )

                market_opt_verified[market] = True
                opened_pos, open_reason = replay_broker.open_position(
                    account_mode="REPLAY",
                    contract=contract,
                    entry_price=fill_price,
                    idempotency_key=f"{session_id}:{sig.idempotency_key}",
                    entry_time_utc=entry_bar.timestamp.isoformat(),
                )
                if opened_pos is None and open_reason not in ("DUPLICATE_SIGNAL_IGNORED", "MAX_ONE_OPEN_POSITION_REACHED"):
                    market_dq[market].warnings.append(f"ENTRY_SKIPPED:{contract.symbol}:{open_reason}")

        # Ensure zero overnight positions if session ended with an open trade
        if replay_acct.open_position is not None:
            pos = replay_acct.open_position
            replay_broker.close_position(
                account_mode="REPLAY",
                exit_price=self._apply_slippage(pos.current_price, "SELL"),
                exit_reason="SESSION_END_FORCE_CLOSE",
                force_closed=True,
                exit_time_utc=close_utc.isoformat(),
                replay_session_id=session_id,
            )
            equity_curve.append(replay_acct.current_balance)

        # Compute max drawdown from equity curve
        peak = equity_curve[0]
        max_dd = Decimal("0.00")
        for eq in equity_curve:
            if eq > peak:
                peak = eq
            dd = eq - peak
            if dd < max_dd:
                max_dd = dd

        # Assemble per-market progress, data quality, and results
        trades_by_market: Dict[str, List[PaperTrade]] = {m: [] for m in PRIORITY_ORDER}
        for trd in replay_acct.trades:
            trades_by_market[trd.market].append(trd)

        any_blocked = False
        any_incomplete = False
        all_verified = True

        for market in PRIORITY_ORDER:
            dq = market_dq[market]
            missing = sorted(set(market_missing[market]))
            all_missing_contracts.extend(missing)
            m_trades = trades_by_market[market]
            wins = sum(1 for t in m_trades if t.result == "WIN")
            losses = sum(1 for t in m_trades if t.result == "LOSS")
            gross = _q2(sum((t.gross_pnl for t in m_trades), Decimal("0.00")))
            chg = _q2(sum((t.charges for t in m_trades), Decimal("0.00")))
            net = _q2(sum((t.net_pnl for t in m_trades), Decimal("0.00")))
            wr = _q2(Decimal(wins) * Decimal("100") / Decimal(len(m_trades))) if m_trades else None

            if not dq.underlying_data_verified:
                m_state = "BLOCKED"
                any_blocked = True
                all_verified = False
                m_msg = "Underlying 1m data missing or failed quality checks."
                all_errors.extend(dq.provider_errors)
            elif missing:
                m_state = "INCOMPLETE"
                any_incomplete = True
                all_verified = False
                dq.status = "MISSING_OPTION_DATA"
                dq.option_data_verified = False
                dq.missing_contracts = missing
                dq.warnings.append(
                    "Missing real historical option-contract candles. Synthetic prices are forbidden."
                )
                m_msg = f"Missing option data for {len(missing)} contract(s)."
            elif market_opt_attempted[market] and market_opt_verified[market]:
                m_state = "COMPLETED"
                dq.status = "VERIFIED_ACTUAL"
                dq.option_data_verified = True
                m_msg = f"Verified {len(validated_underlying[market])} 1m candles and actual option fills."
            elif market_signals_count[market] == 0:
                m_state = "COMPLETED"
                dq.status = "VERIFIED_ACTUAL"
                dq.option_data_verified = True
                m_msg = "Verified underlying 1m session; zero ApexPulse flip signals emitted."
            elif (
                market_blocked_by_priority[market] == market_signals_count[market]
                and not market_opt_attempted[market]
                and any(
                    c.token in validated_options and bool(validated_options[c.token])
                    for c in option_contracts_by_market.get(market, [])
                )
            ):
                m_state = "COMPLETED"
                dq.status = "VERIFIED_ACTUAL"
                dq.option_data_verified = True
                m_msg = (
                    f"Verified {len(validated_underlying[market])} 1m candles and real option bars; "
                    f"{market_blocked_by_priority[market]} signal(s) skipped due to higher-priority open position."
                )
            else:
                m_state = "INCOMPLETE"
                any_incomplete = True
                all_verified = False
                dq.status = "INDEX_ONLY"
                dq.option_data_verified = False
                m_msg = "Option contract data not verified."

            all_warnings.extend(dq.warnings)
            checkpoints[market] = m_state

            market_progress.append(
                ReplayMarketProgress(
                    market=market,
                    state=m_state,
                    progress_percent=100,
                    candles_processed=len(validated_underlying[market]),
                    candles_expected=market_expected[market],
                    trades_count=len(m_trades),
                    data_quality=dq,
                    message=m_msg,
                    updated_at=now.isoformat(),
                )
            )
            market_results.append(
                ReplayMarketResult(
                    market=market,
                    trades=len(m_trades),
                    winning_trades=wins,
                    losing_trades=losses,
                    win_rate_percent=wr,
                    gross_pnl=gross,
                    charges=chg,
                    net_pnl=net,
                    data_quality=dq,
                )
            )

        # NEVER mark overall session COMPLETED if any market is incomplete or blocked!
        if any_blocked and not any(mp.state == "COMPLETED" for mp in market_progress):
            overall_state = "BLOCKED"
            overall_dq_status = "BLOCKED_MISSING_DATA"
            overall_label = "Blocked — Required historical market data unavailable"
        elif any_blocked or any_incomplete:
            overall_state = "INCOMPLETE"
            overall_dq_status = "PARTIAL_COVERAGE" if not all_missing_contracts else "MISSING_OPTION_DATA"
            overall_label = "Incomplete — Missing required historical option data"
        else:
            overall_state = "COMPLETED"
            overall_dq_status = "VERIFIED_ACTUAL"
            overall_label = "Completed — Verified actual underlying & option candles"

        overall_dq = ReplayDataQuality(
            status=overall_dq_status,
            underlying_data_verified=all(mp.data_quality.underlying_data_verified for mp in market_progress),
            option_data_verified=all_verified,
            coverage_percent=_q2(
                sum((mp.data_quality.coverage_percent or Decimal("0") for mp in market_progress), Decimal("0"))
                / Decimal(len(market_progress))
            ),
            missing_contracts=sorted(set(all_missing_contracts)),
            warnings=sorted(set(all_warnings)),
            provider_errors=sorted(set(all_errors)),
        )

        gross_total = _q2(sum((t.gross_pnl for t in replay_acct.trades), Decimal("0.00")))
        net_total = _q2(sum((t.net_pnl for t in replay_acct.trades), Decimal("0.00")))
        charges_total = _q2(sum((t.charges for t in replay_acct.trades), Decimal("0.00")))
        win_rate = replay_acct.win_rate_percent

        session = ReplaySessionRecord(
            id=session_id,
            trading_date=trading_date_str,
            state=overall_state,
            progress_percent=100,
            started_at=now.isoformat(),
            completed_at=now.isoformat(),
            scheduled_for_ist=self.scheduled_for_ist,
            overall_data_quality=overall_dq,
            markets=market_progress,
            total_trades=replay_acct.total_trades,
            net_pnl=net_total,
            errors=sorted(set(all_errors)),
            warnings=sorted(set(all_warnings)),
            session_key=session_key,
            checkpoints=checkpoints,
        )

        report = ReplayReportRecord(
            session_id=session_id,
            trading_date=trading_date_str,
            state=overall_state,
            overall_result_label=overall_label,
            starting_capital=replay_acct.starting_capital,
            ending_capital=replay_acct.current_balance,
            total_trades=replay_acct.total_trades,
            winning_trades=replay_acct.winning_trades,
            losing_trades=replay_acct.losing_trades,
            win_rate_percent=win_rate,
            gross_pnl=gross_total,
            total_charges=charges_total,
            net_pnl=net_total,
            max_drawdown=_q2(max_dd),
            data_quality=overall_dq,
            market_results=market_results,
            trades=list(replay_acct.trades),
            execution_assumptions=[
                f"Strategy: {self.strategy_id} ({self.strategy_version}, {self.strategy_timeframe} completed candles).",
                f"Sizing policy: {self.sizing_policy} (whole lots only; ₹30,000 starting capital, ₹5,000 reserved).",
                f"Slippage assumption: {self.slippage_bps} bps conservative fill on actual option candles (no bid/ask history).",
                "Fee schedule: IN_OPT_2025_V1 (Decimal-exact Indian F&O charges).",
                "Strict prohibition: ZERO synthetic or interpolated option prices used.",
                "Force-close: 15:20 IST (no overnight positions).",
            ],
            generated_at=now.isoformat(),
        )

        self.sessions[session_id] = session
        self.reports[session_id] = report
        self.history_order.insert(0, session_id)
        # Keep latest 15 replay sessions accessible in memory
        if len(self.history_order) > 15:
            evicted = self.history_order.pop()
            self.sessions.pop(evicted, None)
            self.reports.pop(evicted, None)

        return session, report
