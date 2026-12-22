from __future__ import annotations

import logging
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request

from app.calendar.exchange_calendar import (
    IST,
    MARKET_EXCHANGE,
    MARKET_INDEX_TOKENS,
    ExchangeCalendar,
)
from app.config import (
    APP_VERSION,
    LOCKED_SCHEDULER_INTERVAL_SECONDS,
    PRIORITY_ORDER,
    Settings,
)
from app.database.repository import SupabaseRepository
from app.database.store import SupabaseRestClient
from app.instruments.resolver import select_near_atm_option_contract
from app.market_data.angel_one import AngelOneError, AngelOneSmartApiClient
from app.paper_broker.broker import PaperBroker
from app.replay.engine import FullReplayEngine, ReplayReportRecord, ReplaySessionRecord
from app.schemas import (
    AccountMode,
    AccountSummarySchema,
    ActivityEventSchema,
    AnalyticsSnapshotSchema,
    AutoTradeActionResponseSchema,
    AutoTradeConfigRequest,
    AutoTradeStatusSchema,
    BackendTradingSettingsSchema,
    CandleSchema,
    DashboardHealthSummarySchema,
    DashboardSnapshotSchema,
    DataQualitySchema,
    MarketCandlesResponseSchema,
    MarketSessionSchema,
    MarketSessionSummarySchema,
    MarketSnapshotSchema,
    MarketSymbol,
    PositionSchema,
    ReplayHistoryItemSchema,
    ReplayMarketProgressSchema,
    ReplayMarketResultSchema,
    ReplayReportSchema,
    ReplaySessionSchema,
    SignalSchema,
    SystemComponentStatusSchema,
    SystemHealthSchema,
    Timeframe,
    TradeSchema,
    TransactionSchema,
    fmt_dec,
)
from app.strategy.adapter import ApexPulseAdapter, load_manifest, verify_vendor_integrity
from app.strategy.timeframe import reconstruct_higher_timeframe
from app.trading.auto_trade import AutoTradeManager
from app.trading.engine import LivePaperTradingEngine

logger = logging.getLogger(__name__)


class AppRuntime:
    """Container holding backend runtime dependencies (testable via dependency injection)."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or Settings()
        self.calendar = ExchangeCalendar()
        self.broker = PaperBroker()
        self.auto_trade = AutoTradeManager(self.calendar)
        self.engine = LivePaperTradingEngine(self.calendar, self.broker, self.auto_trade)
        self.replay = FullReplayEngine(
            calendar=self.calendar,
            min_coverage_pct=self.settings.replay_min_coverage_pct,
            slippage_bps=self.settings.replay_slippage_bps,
            scheduled_for_ist=self.settings.replay_schedule_ist,
        )
        self.angel = AngelOneSmartApiClient(self.settings)
        self.db = SupabaseRestClient(self.settings)
        self.repo = SupabaseRepository(self.db)
        self.worker_last_heartbeat: Optional[datetime] = None


def get_runtime(request: Request) -> AppRuntime:
    return request.app.state.runtime


def verify_admin_token(
    request: Request,
    x_admin_token: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
) -> None:
    """
    Fail-closed authentication guard for every state-changing endpoint.

    - If API_ADMIN_TOKEN is NOT configured on the server -> reject with 503 (never expose mutating controls publicly!).
    - If header token is missing or invalid -> reject with 401 (constant-time comparison).
    """
    rt: AppRuntime = request.app.state.runtime
    expected = rt.settings.api_admin_token
    if not expected:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "AUTH_NOT_CONFIGURED",
                "message": "State-changing endpoints are locked until API_ADMIN_TOKEN is configured on the server.",
            },
        )
    bearer = (
        authorization.replace("Bearer ", "", 1).strip()
        if authorization and authorization.startswith("Bearer ")
        else ""
    )
    candidate = x_admin_token or bearer
    if not candidate or not secrets.compare_digest(candidate, expected):
        raise HTTPException(
            status_code=401,
            detail={"code": "UNAUTHORIZED", "message": "Valid admin token required."},
        )


def _auto_trade_to_schema(rt: AppRuntime) -> AutoTradeStatusSchema:
    s = rt.auto_trade.state
    has_open = rt.broker.get_account("LIVE_PAPER").open_position is not None
    return AutoTradeStatusSchema(
        enabled=s.enabled,
        state=s.state,  # type: ignore[arg-type]
        policy=s.policy,  # type: ignore[arg-type]
        active_market=s.active_market,  # type: ignore[arg-type]
        configured_markets=s.configured_markets,  # type: ignore[arg-type]
        next_eligible_session=s.next_eligible_session,
        has_open_position=has_open,
        priority_order=list(PRIORITY_ORDER),  # type: ignore[arg-type]
        status_message=s.status_message,
        updated_at=s.updated_at,
    )


def _account_to_schema(rt: AppRuntime, mode: AccountMode) -> AccountSummarySchema:
    a = rt.broker.get_account(mode)
    today_ist = datetime.now(timezone.utc).astimezone(IST).date().isoformat()
    today_realized = Decimal("0.00")
    for t in a.trades:
        ref_ts = t.exit_time or t.entry_time
        try:
            t_date = datetime.fromisoformat(ref_ts.replace("Z", "+00:00")).astimezone(IST).date().isoformat()
        except ValueError:
            t_date = ""
        if t_date == today_ist:
            today_realized += t.net_pnl
    return AccountSummarySchema(
        account_mode=mode,
        starting_capital=fmt_dec(a.starting_capital) or "30000.00",
        current_balance=fmt_dec(a.current_balance) or "30000.00",
        available_capital=fmt_dec(a.available_capital) or "25000.00",
        reserved_capital=fmt_dec(a.reserved_capital) or "5000.00",
        realized_pnl=fmt_dec(a.realized_pnl) or "0.00",
        unrealized_pnl=fmt_dec(a.unrealized_pnl) or "0.00",
        today_pnl=fmt_dec(today_realized + a.unrealized_pnl) or "0.00",
        total_charges=fmt_dec(a.total_charges) or "0.00",
        winning_trades=a.winning_trades,
        losing_trades=a.losing_trades,
        total_trades=a.total_trades,
        win_rate_percent=fmt_dec(a.win_rate_percent),
        updated_at=a.updated_at,
    )


async def _hydrate_read_state(rt: AppRuntime) -> None:
    """Refresh API in-memory view from Supabase when configured (P0-7)."""
    if not rt.repo.enabled:
        return
    try:
        await rt.repo.hydrate_broker(rt.broker)
        await rt.repo.hydrate_auto_trade_state(rt.auto_trade)
    except Exception as exc:
        logger.warning("API read-hydration from Supabase failed (serving last-known state): %s", exc)


def _pos_to_schema(pos: Any) -> Optional[PositionSchema]:
    if pos is None:
        return None
    return PositionSchema(
        id=pos.id,
        account_mode=pos.account_mode,
        market=pos.market,
        option_symbol=pos.option_symbol,
        option_type=pos.option_type,
        strike_price=pos.strike_price,
        expiry_date=pos.expiry_date,
        lots=pos.lots,
        lot_size=pos.lot_size,
        quantity=pos.quantity,
        entry_price=fmt_dec(pos.entry_price) or "0.00",
        current_price=fmt_dec(pos.current_price),
        stop_loss=None,
        target_price=None,
        exit_info="Opposite confirmed ApexPulse signal or 3:20 PM IST force-close",
        unrealized_pnl=fmt_dec(pos.unrealized_pnl),
        charges=fmt_dec(pos.charges) or "0.00",
        status=pos.status,
        entry_time=pos.entry_time,
        updated_at=pos.updated_at,
    )


def _trade_to_schema(t: Any) -> TradeSchema:
    return TradeSchema(
        id=t.id,
        account_mode=t.account_mode,
        market=t.market,
        option_symbol=t.option_symbol,
        option_type=t.option_type,
        strike_price=t.strike_price,
        expiry_date=t.expiry_date,
        lots=t.lots,
        lot_size=t.lot_size,
        quantity=t.quantity,
        entry_time=t.entry_time,
        exit_time=t.exit_time,
        entry_price=fmt_dec(t.entry_price) or "0.00",
        exit_price=fmt_dec(t.exit_price),
        gross_pnl=fmt_dec(t.gross_pnl),
        charges=fmt_dec(t.charges) or "0.00",
        net_pnl=fmt_dec(t.net_pnl),
        result=t.result,
        status=t.status,
        exit_reason=t.exit_reason,
        replay_session_id=t.replay_session_id,
    )


def _replay_session_to_schema(s: ReplaySessionRecord) -> ReplaySessionSchema:
    return ReplaySessionSchema(
        id=s.id,
        trading_date=s.trading_date,
        state=s.state,  # type: ignore[arg-type]
        progress_percent=s.progress_percent,
        started_at=s.started_at,
        completed_at=s.completed_at,
        scheduled_for_ist=s.scheduled_for_ist,
        overall_data_quality=DataQualitySchema(
            status=s.overall_data_quality.status,  # type: ignore[arg-type]
            underlying_data_verified=s.overall_data_quality.underlying_data_verified,
            option_data_verified=s.overall_data_quality.option_data_verified,
            coverage_percent=fmt_dec(s.overall_data_quality.coverage_percent),
            missing_contracts=s.overall_data_quality.missing_contracts,
            warnings=s.overall_data_quality.warnings,
            provider_errors=s.overall_data_quality.provider_errors,
        ),
        markets=[
            ReplayMarketProgressSchema(
                market=m.market,  # type: ignore[arg-type]
                state=m.state,  # type: ignore[arg-type]
                progress_percent=m.progress_percent,
                candles_processed=m.candles_processed,
                candles_expected=m.candles_expected,
                trades_count=m.trades_count,
                data_quality=DataQualitySchema(
                    status=m.data_quality.status,  # type: ignore[arg-type]
                    underlying_data_verified=m.data_quality.underlying_data_verified,
                    option_data_verified=m.data_quality.option_data_verified,
                    coverage_percent=fmt_dec(m.data_quality.coverage_percent),
                    missing_contracts=m.data_quality.missing_contracts,
                    warnings=m.data_quality.warnings,
                    provider_errors=m.data_quality.provider_errors,
                ),
                message=m.message,
                updated_at=m.updated_at,
            )
            for m in s.markets
        ],
        total_trades=s.total_trades,
        net_pnl=fmt_dec(s.net_pnl),
        errors=s.errors,
        warnings=s.warnings,
    )


def _replay_report_to_schema(r: ReplayReportRecord) -> ReplayReportSchema:
    return ReplayReportSchema(
        session_id=r.session_id,
        trading_date=r.trading_date,
        state=r.state,  # type: ignore[arg-type]
        overall_result_label=r.overall_result_label,
        starting_capital=fmt_dec(r.starting_capital) or "30000.00",
        ending_capital=fmt_dec(r.ending_capital) or "30000.00",
        total_trades=r.total_trades,
        winning_trades=r.winning_trades,
        losing_trades=r.losing_trades,
        win_rate_percent=fmt_dec(r.win_rate_percent),
        gross_pnl=fmt_dec(r.gross_pnl) or "0.00",
        total_charges=fmt_dec(r.total_charges) or "0.00",
        net_pnl=fmt_dec(r.net_pnl) or "0.00",
        max_drawdown=fmt_dec(r.max_drawdown),
        data_quality=DataQualitySchema(
            status=r.data_quality.status,  # type: ignore[arg-type]
            underlying_data_verified=r.data_quality.underlying_data_verified,
            option_data_verified=r.data_quality.option_data_verified,
            coverage_percent=fmt_dec(r.data_quality.coverage_percent),
            missing_contracts=r.data_quality.missing_contracts,
            warnings=r.data_quality.warnings,
            provider_errors=r.data_quality.provider_errors,
        ),
        market_results=[
            ReplayMarketResultSchema(
                market=m.market,  # type: ignore[arg-type]
                trades=m.trades,
                winning_trades=m.winning_trades,
                losing_trades=m.losing_trades,
                win_rate_percent=fmt_dec(m.win_rate_percent),
                gross_pnl=fmt_dec(m.gross_pnl) or "0.00",
                charges=fmt_dec(m.charges) or "0.00",
                net_pnl=fmt_dec(m.net_pnl) or "0.00",
                data_quality=DataQualitySchema(
                    status=m.data_quality.status,  # type: ignore[arg-type]
                    underlying_data_verified=m.data_quality.underlying_data_verified,
                    option_data_verified=m.data_quality.option_data_verified,
                    coverage_percent=fmt_dec(m.data_quality.coverage_percent),
                    missing_contracts=m.data_quality.missing_contracts,
                    warnings=m.data_quality.warnings,
                    provider_errors=m.data_quality.provider_errors,
                ),
            )
            for m in r.market_results
        ],
        trades=[_trade_to_schema(t) for t in r.trades],
        execution_assumptions=r.execution_assumptions,
        generated_at=r.generated_at,
    )


def build_router() -> APIRouter:
    router = APIRouter(prefix="/api/v1")

    async def _build_health(rt: AppRuntime) -> SystemHealthSchema:
        now = datetime.now(timezone.utc)
        db_ok = await rt.db.ping() if rt.db.enabled else False
        db_status = "HEALTHY" if db_ok else ("DISCONNECTED" if rt.db.enabled else "UNKNOWN")
        angel_status = (
            "HEALTHY"
            if rt.angel.last_success_at and rt.angel.ws_connected
            else ("DEGRADED" if rt.settings.angel_configured else "DISCONNECTED")
        )
        ws_status = "HEALTHY" if rt.angel.ws_connected else "DISCONNECTED"

        # Honest worker health: check DB heartbeat as well as local heartbeat!
        hb_ts = rt.worker_last_heartbeat
        if hb_ts is None and rt.repo.enabled:
            db_hb = await rt.repo.load_latest_heartbeat()
            if db_hb and db_hb.get("updated_at"):
                try:
                    hb_ts = datetime.fromisoformat(str(db_hb["updated_at"]).replace("Z", "+00:00"))
                except ValueError:
                    hb_ts = None
        hb_fresh = False
        if hb_ts is not None:
            hb_fresh = (now - hb_ts).total_seconds() <= 21
        scheduler_status = "HEALTHY" if hb_fresh else "STOPPED"
        engine_status = "HEALTHY" if hb_fresh else "DISCONNECTED"

        if db_status == "HEALTHY" and hb_fresh and angel_status == "HEALTHY":
            overall = "HEALTHY"
        else:
            overall = "DEGRADED"

        ok_hash, sha = verify_vendor_integrity()
        freshness = "FRESH" if (rt.angel.ws_last_tick_at and (now - rt.angel.ws_last_tick_at).total_seconds() <= rt.settings.quote_stale_seconds) else "UNAVAILABLE"

        return SystemHealthSchema(
            overall=overall,  # type: ignore[arg-type]
            api_status="HEALTHY",
            database_status=db_status,  # type: ignore[arg-type]
            angel_one_status=angel_status,  # type: ignore[arg-type]
            websocket_status=ws_status,  # type: ignore[arg-type]
            market_data_freshness=freshness,  # type: ignore[arg-type]
            trading_engine_status=engine_status,  # type: ignore[arg-type]
            scheduler_status=scheduler_status,  # type: ignore[arg-type]
            replay_engine_status="HEALTHY" if ok_hash else "DEGRADED",
            scheduler_interval_seconds=LOCKED_SCHEDULER_INTERVAL_SECONDS,
            last_scheduler_run_at=rt.worker_last_heartbeat.isoformat() if rt.worker_last_heartbeat else None,
            last_data_sync_at=rt.angel.last_success_at.isoformat() if rt.angel.last_success_at else None,
            latest_error=rt.angel.last_error,
            latest_warning=(
                None
                if hb_fresh
                else "Persistent 7-second Python worker is NOT currently sending heartbeats. Serverless API responds normally, but continuous Live Paper trading requires running backend/worker.py on a persistent host."
            ),
            version=APP_VERSION,
            build_id=rt.settings.build_id,
            components=[
                SystemComponentStatusSchema(id="api", name="FastAPI Server", status="HEALTHY", detail="Serving /api/v1/*", last_checked_at=now.isoformat()),
                SystemComponentStatusSchema(id="db", name="Supabase PostgreSQL 17", status=db_status, detail="Connected to V2 database" if db_ok else "Set SUPABASE_URL & SUPABASE_SERVICE_ROLE_KEY", last_checked_at=now.isoformat()),  # type: ignore[arg-type]
                SystemComponentStatusSchema(id="brain", name="ApexPulse V13 Python Brain", status="HEALTHY" if ok_hash else "DEGRADED", detail=f"SHA-256 verified ({sha[:12]}…)" if ok_hash else sha, last_checked_at=now.isoformat()),
                SystemComponentStatusSchema(id="angel-one", name="Angel One SmartAPI", status=angel_status, detail="Credentials configured" if rt.settings.angel_configured else "Angel One credentials not configured", last_checked_at=now.isoformat()),  # type: ignore[arg-type]
                SystemComponentStatusSchema(id="ws", name="Angel One WebSocket 2.0", status=ws_status, detail="Connected" if rt.angel.ws_connected else "Requires persistent worker running", last_checked_at=now.isoformat()),  # type: ignore[arg-type]
                SystemComponentStatusSchema(id="scheduler", name="Scheduler (7s locked)", status=scheduler_status, detail="Fresh heartbeat received" if hb_fresh else "Worker stopped — no active 7s heartbeat", last_checked_at=now.isoformat()),  # type: ignore[arg-type]
            ],
            checked_at=now.isoformat(),
        )

    @router.get("/health", response_model=SystemHealthSchema)
    async def health(rt: AppRuntime = Depends(get_runtime)):
        return await _build_health(rt)

    @router.get("/system/status", response_model=SystemHealthSchema)
    async def system_status(rt: AppRuntime = Depends(get_runtime)):
        return await _build_health(rt)

    @router.get("/system/engine")
    async def system_engine(rt: AppRuntime = Depends(get_runtime)):
        manifest = load_manifest()
        return {
            "strategyName": manifest["strategy_name"],
            "strategyVersion": manifest["strategy_version"],
            "sha256": manifest["sha256_hashes"]["apexpulse.py"],
            "schedulerIntervalSeconds": LOCKED_SCHEDULER_INTERVAL_SECONDS,
            "lastProcessedCandles": rt.engine.last_processed_candle,
            "workerHeartbeatAt": rt.worker_last_heartbeat.isoformat() if rt.worker_last_heartbeat else None,
        }

    @router.get("/system/scheduler")
    async def system_scheduler(rt: AppRuntime = Depends(get_runtime)):
        now = datetime.now(timezone.utc)
        fresh = rt.worker_last_heartbeat is not None and (now - rt.worker_last_heartbeat).total_seconds() <= 21
        return {
            "intervalSeconds": LOCKED_SCHEDULER_INTERVAL_SECONDS,
            "status": "HEALTHY" if fresh else "STOPPED",
            "lastHeartbeatAt": rt.worker_last_heartbeat.isoformat() if rt.worker_last_heartbeat else None,
            "serverSideOnly": True,
        }

    def _market_snapshots(rt: AppRuntime) -> List[MarketSnapshotSchema]:
        now = datetime.now(timezone.utc)
        items: List[MarketSnapshotSchema] = []
        for market in PRIORITY_ORDER:
            sess = rt.calendar.get_session(market, now)
            sig = rt.engine.last_signals.get(market)
            sig_schema = (
                SignalSchema(
                    id=sig.idempotency_key,
                    market=market,  # type: ignore[arg-type]
                    action=sig.action,  # type: ignore[arg-type]
                    option_type=sig.option_type,  # type: ignore[arg-type]
                    signal_time=sig.candle_time_utc,
                    candle_time=sig.candle_time_utc,
                    strategy_name="ApexPulse V13 (1m)",
                    validity="VALID",
                    quality_label=sig.quality_tier,
                    quality_score=str(sig.quality_score) if sig.quality_score is not None else None,
                    explanation=sig.fuel_state,
                    metadata=sig.raw_values,
                )
                if sig
                else None
            )
            items.append(
                MarketSnapshotSchema(
                    market=market,  # type: ignore[arg-type]
                    exchange=MARKET_EXCHANGE[market],  # type: ignore[arg-type]
                    last_price=None,
                    absolute_change=None,
                    percent_change=None,
                    session=MarketSessionSchema(
                        market=market,  # type: ignore[arg-type]
                        exchange=sess.exchange,  # type: ignore[arg-type]
                        state=sess.state,  # type: ignore[arg-type]
                        trading_date=sess.trading_date,
                        is_holiday=sess.is_holiday,
                        holiday_name=sess.holiday_name,
                        open_time=sess.open_time_utc,
                        close_time=sess.close_time_utc,
                        next_open_time=sess.next_open_time_utc,
                        force_close_time=sess.force_close_time_utc,
                    ),
                    freshness="UNAVAILABLE",
                    last_updated_at=None,
                    current_signal=sig_schema,
                    option_direction=sig.option_type if sig else None,  # type: ignore[arg-type]
                    notes=(
                        None
                        if rt.settings.angel_configured
                        else "Angel One credentials not configured — no live quotes available."
                    ),
                )
            )
        return items

    @router.get("/dashboard", response_model=DashboardSnapshotSchema)
    async def dashboard(
        account_mode: AccountMode = Query(default="LIVE_PAPER", alias="accountMode"),
        rt: AppRuntime = Depends(get_runtime),
    ):
        await _hydrate_read_state(rt)
        health_full = await _build_health(rt)
        nifty_sess = rt.calendar.get_session("NIFTY")
        return DashboardSnapshotSchema(
            account_mode=account_mode,
            account=_account_to_schema(rt, account_mode),
            markets=_market_snapshots(rt),
            open_position=_pos_to_schema(rt.broker.get_account(account_mode).open_position),
            auto_trade=_auto_trade_to_schema(rt),
            recent_activity=[
                ActivityEventSchema(
                    id="sys-boot",
                    timestamp=datetime.now(timezone.utc).isoformat(),
                    account_mode=account_mode,
                    category="CONNECTION_WARNING" if not rt.settings.angel_configured else "SYSTEM",
                    severity="WARNING" if not rt.settings.angel_configured else "INFO",
                    title=(
                        "Angel One credentials not configured"
                        if not rt.settings.angel_configured
                        else "Backend API connected"
                    ),
                    detail=(
                        "Run scripts/configure_secrets.py to configure Angel One SmartAPI credentials."
                        if not rt.settings.angel_configured
                        else f"Scheduler locked to {LOCKED_SCHEDULER_INTERVAL_SECONDS}s."
                    ),
                )
            ],
            system_health=DashboardHealthSummarySchema(
                overall=health_full.overall,
                api_status=health_full.api_status,
                angel_one_status=health_full.angel_one_status,
                websocket_status=health_full.websocket_status,
                market_data_freshness=health_full.market_data_freshness,
                last_data_sync_at=health_full.last_data_sync_at,
                scheduler_interval_seconds=LOCKED_SCHEDULER_INTERVAL_SECONDS,
            ),
            market_session_summary=MarketSessionSummarySchema(
                label=f"{nifty_sess.state} ({nifty_sess.trading_date})",
                state=nifty_sess.state,  # type: ignore[arg-type]
            ),
            fetched_at=datetime.now(timezone.utc).isoformat(),
        )

    @router.get("/account/summary", response_model=AccountSummarySchema)
    async def account_summary(
        account_mode: AccountMode = Query(default="LIVE_PAPER", alias="accountMode"),
        rt: AppRuntime = Depends(get_runtime),
    ):
        await _hydrate_read_state(rt)
        return _account_to_schema(rt, account_mode)

    @router.get("/markets", response_model=List[MarketSnapshotSchema])
    async def markets(rt: AppRuntime = Depends(get_runtime)):
        return _market_snapshots(rt)

    @router.get("/markets/{market}/candles", response_model=MarketCandlesResponseSchema)
    async def market_candles(
        market: MarketSymbol,
        timeframe: Timeframe = Query(default="1m"),
        rt: AppRuntime = Depends(get_runtime),
    ):
        if not rt.settings.angel_configured:
            return MarketCandlesResponseSchema(
                market=market,
                timeframe=timeframe,
                source="UNAVAILABLE",
                candles=[],
                markers=[],
                overlays=[],
                message="Angel One SmartAPI credentials are not configured yet. No candles invented.",
            )
        target_day = rt.calendar.latest_completed_trading_day()
        open_utc, _, close_utc = rt.calendar.session_bounds_utc(target_day)
        try:
            bars_1m = await rt.angel.get_historical_1m_candles(
                exchange=MARKET_EXCHANGE[market],
                token=MARKET_INDEX_TOKENS[market],
                from_dt_utc=open_utc,
                to_dt_utc=close_utc,
            )
        except AngelOneError as exc:
            return MarketCandlesResponseSchema(
                market=market,
                timeframe=timeframe,
                source="UNAVAILABLE",
                candles=[],
                message=exc.message,
            )

        tf_mins = {"1m": 1, "5m": 5, "15m": 15}[timeframe]
        bars = reconstruct_higher_timeframe(bars_1m, tf_mins)
        return MarketCandlesResponseSchema(
            market=market,
            timeframe=timeframe,
            source="BACKEND_HISTORICAL",
            candles=[
                CandleSchema(
                    time=b.time,
                    timestamp=b.timestamp.isoformat(),
                    open=float(b.open),
                    high=float(b.high),
                    low=float(b.low),
                    close=float(b.close),
                    volume=float(b.volume),
                )
                for b in bars
            ],
            last_updated_at=datetime.now(timezone.utc).isoformat(),
        )

    @router.get("/signals", response_model=List[SignalSchema])
    async def signals(
        market: Optional[MarketSymbol] = Query(default=None),
        rt: AppRuntime = Depends(get_runtime),
    ):
        out: List[SignalSchema] = []
        for m, sig in rt.engine.last_signals.items():
            if market and m != market:
                continue
            out.append(
                SignalSchema(
                    id=sig.idempotency_key,
                    market=m,  # type: ignore[arg-type]
                    action=sig.action,  # type: ignore[arg-type]
                    option_type=sig.option_type,  # type: ignore[arg-type]
                    signal_time=sig.candle_time_utc,
                    candle_time=sig.candle_time_utc,
                    strategy_name="ApexPulse V13 (1m)",
                    validity="VALID",
                    quality_label=sig.quality_tier,
                    quality_score=str(sig.quality_score) if sig.quality_score is not None else None,
                    explanation=sig.fuel_state,
                    metadata=sig.raw_values,
                )
            )
        return out

    @router.get("/positions/open", response_model=Optional[PositionSchema])
    async def open_position(
        account_mode: AccountMode = Query(default="LIVE_PAPER", alias="accountMode"),
        rt: AppRuntime = Depends(get_runtime),
    ):
        await _hydrate_read_state(rt)
        return _pos_to_schema(rt.broker.get_account(account_mode).open_position)

    @router.get("/trades", response_model=List[TradeSchema])
    async def trades(
        account_mode: Optional[AccountMode] = Query(default=None, alias="accountMode"),
        market: Optional[MarketSymbol] = Query(default=None),
        result: Optional[str] = Query(default=None),
        status: Optional[str] = Query(default=None),
        date_from: Optional[str] = Query(default=None, alias="dateFrom"),
        date_to: Optional[str] = Query(default=None, alias="dateTo"),
        rt: AppRuntime = Depends(get_runtime),
    ):
        await _hydrate_read_state(rt)
        modes = [account_mode] if account_mode else ["LIVE_PAPER", "REPLAY"]
        rows = []
        for mode in modes:
            for t in rt.broker.get_account(mode).trades:
                if market and t.market != market:
                    continue
                if result and t.result != result:
                    continue
                if status and t.status != status:
                    continue
                trade_ist_date = datetime.fromisoformat(
                    t.entry_time.replace("Z", "+00:00")
                ).astimezone(IST).date().isoformat()
                if date_from and trade_ist_date < date_from:
                    continue
                if date_to and trade_ist_date > date_to:
                    continue
                rows.append(_trade_to_schema(t))
        return rows

    @router.get("/transactions", response_model=List[TransactionSchema])
    async def transactions(
        account_mode: AccountMode = Query(default="LIVE_PAPER", alias="accountMode"),
        rt: AppRuntime = Depends(get_runtime),
    ):
        await _hydrate_read_state(rt)
        return [
            TransactionSchema(
                id=txn.id,
                account_mode=txn.account_mode,  # type: ignore[arg-type]
                timestamp=txn.timestamp,
                type=txn.type,  # type: ignore[arg-type]
                description=txn.description,
                market=txn.market,  # type: ignore[arg-type]
                trade_id=txn.trade_id,
                amount=fmt_dec(txn.amount) or "0.00",
                balance_after=fmt_dec(txn.balance_after) or "0.00",
            )
            for txn in rt.broker.get_account(account_mode).transactions
        ]

    @router.get("/analytics", response_model=AnalyticsSnapshotSchema)
    async def analytics(
        account_mode: AccountMode = Query(default="LIVE_PAPER", alias="accountMode"),
        range_key: str = Query(default="30D", alias="range"),
        rt: AppRuntime = Depends(get_runtime),
    ):
        await _hydrate_read_state(rt)
        acct = rt.broker.get_account(account_mode)
        resolved_range = range_key if range_key in ("7D", "30D", "90D", "ALL") else "30D"
        cutoff_date: Optional[str] = None
        if resolved_range != "ALL":
            days = {"7D": 7, "30D": 30, "90D": 90}[resolved_range]
            cutoff_date = (datetime.now(timezone.utc).astimezone(IST).date() - timedelta(days=days)).isoformat()

        filtered_trades = []
        for t in sorted(acct.trades, key=lambda x: x.exit_time or x.entry_time):
            t_date = datetime.fromisoformat(
                (t.exit_time or t.entry_time).replace("Z", "+00:00")
            ).astimezone(IST).date().isoformat()
            if cutoff_date and t_date < cutoff_date:
                continue
            filtered_trades.append((t_date, t))

        wins = [t.net_pnl for _, t in filtered_trades if t.net_pnl > 0]
        losses = [t.net_pnl for _, t in filtered_trades if t.net_pnl < 0]
        avg_win = (sum(wins, Decimal("0")) / Decimal(len(wins))) if wins else None
        avg_loss = (sum(losses, Decimal("0")) / Decimal(len(losses))) if losses else None

        by_date: Dict[str, Dict[str, Any]] = {}
        for t_date, t in filtered_trades:
            bucket = by_date.setdefault(
                t_date,
                {"netPnl": Decimal("0"), "charges": Decimal("0"), "trades": 0},
            )
            bucket["netPnl"] += t.net_pnl
            bucket["charges"] += t.charges
            bucket["trades"] += 1

        pnl_over_time: List[Dict[str, Any]] = []
        daily_performance: List[Dict[str, Any]] = []
        charges_over_time: List[Dict[str, Any]] = []
        drawdown_series: List[Dict[str, Any]] = []
        cumulative = Decimal("0")
        peak = Decimal("0")
        for d_key in sorted(by_date.keys()):
            d_net: Decimal = by_date[d_key]["netPnl"]
            d_chg: Decimal = by_date[d_key]["charges"]
            d_cnt: int = by_date[d_key]["trades"]
            cumulative += d_net
            if cumulative > peak:
                peak = cumulative
            dd = cumulative - peak
            pnl_over_time.append({"date": d_key, "netPnl": float(d_net), "cumulativePnl": float(cumulative)})
            daily_performance.append({"date": d_key, "netPnl": float(d_net), "trades": d_cnt})
            charges_over_time.append({"date": d_key, "charges": float(d_chg)})
            drawdown_series.append({"date": d_key, "drawdown": float(dd)})

        by_market: Dict[str, List[Any]] = {m: [] for m in PRIORITY_ORDER}
        for _, t in filtered_trades:
            by_market[t.market].append(t)

        win_count = sum(1 for _, t in filtered_trades if t.result == "WIN")
        loss_count = sum(1 for _, t in filtered_trades if t.result == "LOSS")

        return AnalyticsSnapshotSchema(
            account_mode=account_mode,
            range=resolved_range,  # type: ignore[arg-type]
            pnl_over_time=pnl_over_time,
            daily_performance=daily_performance,
            win_loss_distribution=[
                {"label": "Wins", "count": win_count},
                {"label": "Losses", "count": loss_count},
            ],
            market_performance=[
                {
                    "market": m,
                    "trades": len(by_market[m]),
                    "netPnl": float(sum((x.net_pnl for x in by_market[m]), Decimal("0"))),
                    "winRatePercent": (
                        round(100.0 * sum(1 for x in by_market[m] if x.result == "WIN") / len(by_market[m]), 2)
                        if by_market[m]
                        else None
                    ),
                }
                for m in PRIORITY_ORDER
            ],
            charges_over_time=charges_over_time,
            drawdown_series=drawdown_series,
            average_win=fmt_dec(avg_win),
            average_loss=fmt_dec(avg_loss),
            total_trades=len(filtered_trades),
            updated_at=acct.updated_at,
        )

    @router.get("/settings", response_model=BackendTradingSettingsSchema)
    async def settings_endpoint(rt: AppRuntime = Depends(get_runtime)):
        manifest = load_manifest()
        return BackendTradingSettingsSchema(
            starting_virtual_capital=fmt_dec(rt.settings.starting_capital_inr) or "30000.00",
            reserved_capital=fmt_dec(rt.settings.reserved_capital_inr) or "5000.00",
            replay_schedule_ist=rt.settings.replay_schedule_ist,
            scheduler_interval_seconds=LOCKED_SCHEDULER_INTERVAL_SECONDS,
            strategy_name=manifest["strategy_name"],
            provider_connection_state="DEGRADED" if rt.settings.angel_configured else "DISCONNECTED",
            last_data_update_at=rt.angel.last_success_at.isoformat() if rt.angel.last_success_at else None,
            data_freshness="UNAVAILABLE",
            data_errors=(
                []
                if rt.settings.angel_configured
                else ["Angel One credentials not configured in backend environment."]
            ),
            historical_data_available=None,
        )

    @router.get("/auto-trade/status", response_model=AutoTradeStatusSchema)
    async def auto_trade_status(rt: AppRuntime = Depends(get_runtime)):
        await _hydrate_read_state(rt)
        return _auto_trade_to_schema(rt)

    @router.post(
        "/auto-trade/enable",
        response_model=AutoTradeActionResponseSchema,
        dependencies=[Depends(verify_admin_token)],
    )
    async def auto_trade_enable(
        payload: AutoTradeConfigRequest,
        rt: AppRuntime = Depends(get_runtime),
    ):
        ok, msg, _ = rt.auto_trade.enable(
            policy=payload.policy,
            selected_market=payload.selected_market,
            selected_markets=payload.selected_markets,
        )
        if ok and rt.repo.enabled:
            try:
                await rt.repo.persist_auto_trade_state(rt.auto_trade.state)
            except Exception as exc:
                logger.error("Failed to persist Auto Trade enable state: %s", exc)
                return AutoTradeActionResponseSchema(
                    ok=False,
                    status=_auto_trade_to_schema(rt),
                    message=f"Auto Trade persistence failed: {exc}",
                )
        return AutoTradeActionResponseSchema(
            ok=ok,
            status=_auto_trade_to_schema(rt),
            message=msg,
        )

    @router.post(
        "/auto-trade/disable",
        response_model=AutoTradeActionResponseSchema,
        dependencies=[Depends(verify_admin_token)],
    )
    async def auto_trade_disable(rt: AppRuntime = Depends(get_runtime)):
        has_open = rt.broker.get_account("LIVE_PAPER").open_position is not None
        ok, msg, _ = rt.auto_trade.disable(has_open_position=has_open)
        if ok and rt.repo.enabled:
            try:
                await rt.repo.persist_auto_trade_state(rt.auto_trade.state)
            except Exception as exc:
                logger.error("Failed to persist Auto Trade disable state: %s", exc)
                return AutoTradeActionResponseSchema(
                    ok=False,
                    status=_auto_trade_to_schema(rt),
                    message=f"Auto Trade persistence failed: {exc}",
                )
        return AutoTradeActionResponseSchema(
            ok=ok,
            status=_auto_trade_to_schema(rt),
            message=msg,
        )

    async def _run_replay(rt: AppRuntime) -> ReplaySessionSchema:
        target_day = rt.calendar.latest_completed_trading_day()
        open_utc, _, close_utc = rt.calendar.session_bounds_utc(target_day)
        warmup_from_utc = open_utc - timedelta(days=10)
        warmup_to_utc = open_utc - timedelta(minutes=1)
        u_bars: Dict[str, List[Any]] = {}
        warmup_bars_by_mkt: Dict[str, List[Any]] = {}
        p_errors: Dict[str, List[str]] = {}
        contracts_by_mkt: Dict[str, List[Any]] = {}
        opt_bars_by_token: Dict[str, List[Any]] = {}

        if rt.settings.angel_configured:
            for market in PRIORITY_ORDER:
                try:
                    warmup_bars = await rt.angel.get_historical_1m_candles(
                        exchange=MARKET_EXCHANGE[market],
                        token=MARKET_INDEX_TOKENS[market],
                        from_dt_utc=warmup_from_utc,
                        to_dt_utc=warmup_to_utc,
                    )
                    warmup_bars_by_mkt[market] = warmup_bars
                except AngelOneError as exc:
                    warmup_bars_by_mkt[market] = []
                    p_errors.setdefault(market, []).append(f"WARMUP_{exc.code}: {exc.message}")

                try:
                    bars = await rt.angel.get_historical_1m_candles(
                        exchange=MARKET_EXCHANGE[market],
                        token=MARKET_INDEX_TOKENS[market],
                        from_dt_utc=open_utc,
                        to_dt_utc=close_utc,
                    )
                    u_bars[market] = bars
                except AngelOneError as exc:
                    u_bars[market] = []
                    p_errors.setdefault(market, []).append(f"{exc.code}: {exc.message}")
                    continue

                if not bars:
                    continue

                try:
                    all_contracts = await rt.angel.fetch_option_contracts(market)
                    contracts_by_mkt[market] = all_contracts
                    adapter = ApexPulseAdapter(market=market, account_mode="REPLAY", htf_mode="tv_historical")
                    open_epoch = int(open_utc.timestamp())
                    for wb in sorted(warmup_bars_by_mkt.get(market, []), key=lambda b: b.time):
                        if wb.time < open_epoch:
                            adapter.process_bar(wb, confirmed=True)
                    sigs = [sg for sg in adapter.process_bars(bars) if sg.action in ("BUY", "SELL")]
                    fetched_tokens: set[str] = set()
                    for sg in sigs:
                        c = select_near_atm_option_contract(
                            all_contracts,
                            market,
                            sg.option_type or "CE",
                            sg.close_price,
                            target_day.isoformat(),
                        )
                        if c is None or c.token in fetched_tokens:
                            continue
                        fetched_tokens.add(c.token)
                        try:
                            ob = await rt.angel.get_historical_1m_candles(
                                exchange=c.exchange,
                                token=c.token,
                                from_dt_utc=open_utc,
                                to_dt_utc=close_utc,
                            )
                            if ob:
                                opt_bars_by_token[c.token] = ob
                        except AngelOneError as exc:
                            p_errors.setdefault(market, []).append(f"{c.symbol}: {exc.code}")
                except Exception as exc:
                    p_errors.setdefault(market, []).append(f"OPTION_FETCH_ERROR: {exc}")
        else:
            for market in PRIORITY_ORDER:
                u_bars[market] = []
                p_errors[market] = ["ANGEL_NOT_CONFIGURED: Configure Angel One credentials to run verified replay."]

        session, report = rt.replay.run_consolidated_replay(
            underlying_bars_by_market=u_bars,
            option_contracts_by_market=contracts_by_mkt,
            option_bars_by_token=opt_bars_by_token,
            trading_date=target_day,
            warmup_bars_by_market=warmup_bars_by_mkt,
            provider_errors_by_market=p_errors,
        )
        if rt.repo.enabled:
            try:
                await rt.repo.persist_replay_session(session, report)
                for tr in report.trades:
                    c_list = contracts_by_mkt.get(tr.market, [])
                    matched = next((c for c in c_list if c.symbol == tr.option_symbol), None)
                    await rt.repo.persist_closed_trade(
                        trade=tr,
                        exchange=matched.exchange if matched else MARKET_EXCHANGE[tr.market],
                        token=matched.token if matched else "",
                        idempotency_key=f"REPLAY:{session.id}:{tr.id}",
                    )
            except Exception as exc:
                logger.warning("Failed to persist replay session %s to Supabase: %s", session.id, exc)
        return _replay_session_to_schema(session)

    @router.post(
        "/replay/start",
        response_model=ReplaySessionSchema,
        dependencies=[Depends(verify_admin_token)],
    )
    async def replay_start(rt: AppRuntime = Depends(get_runtime)):
        return await _run_replay(rt)

    @router.post(
        "/replay/full",
        response_model=ReplaySessionSchema,
        dependencies=[Depends(verify_admin_token)],
    )
    async def replay_full(rt: AppRuntime = Depends(get_runtime)):
        return await _run_replay(rt)

    @router.get("/replay/current", response_model=Optional[ReplaySessionSchema])
    async def replay_current(rt: AppRuntime = Depends(get_runtime)):
        if not rt.replay.history_order:
            return None
        latest_id = rt.replay.history_order[0]
        return _replay_session_to_schema(rt.replay.sessions[latest_id])

    @router.get("/replay/history", response_model=List[ReplayHistoryItemSchema])
    async def replay_history(rt: AppRuntime = Depends(get_runtime)):
        items: List[ReplayHistoryItemSchema] = []
        for sid in rt.replay.history_order[:15]:
            s = rt.replay.sessions[sid]
            items.append(
                ReplayHistoryItemSchema(
                    id=s.id,
                    trading_date=s.trading_date,
                    state=s.state,  # type: ignore[arg-type]
                    total_trades=s.total_trades,
                    net_pnl=fmt_dec(s.net_pnl),
                    data_quality_status=s.overall_data_quality.status,  # type: ignore[arg-type]
                    completed_at=s.completed_at,
                )
            )
        return items

    @router.get("/replay/{session_id}", response_model=ReplaySessionSchema)
    async def replay_detail(session_id: str, rt: AppRuntime = Depends(get_runtime)):
        s = rt.replay.sessions.get(session_id)
        if s is None:
            raise HTTPException(
                status_code=404,
                detail={"code": "REPLAY_NOT_FOUND", "message": f"Replay session {session_id} not found."},
            )
        return _replay_session_to_schema(s)

    @router.get("/replay/{session_id}/report", response_model=ReplayReportSchema)
    async def replay_report(session_id: str, rt: AppRuntime = Depends(get_runtime)):
        r = rt.replay.reports.get(session_id)
        if r is None:
            raise HTTPException(
                status_code=404,
                detail={"code": "REPLAY_REPORT_NOT_FOUND", "message": f"Report for {session_id} not found."},
            )
        return _replay_report_to_schema(r)

    return router
