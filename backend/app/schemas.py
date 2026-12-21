from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


def to_camel(snake: str) -> str:
    parts = snake.split("_")
    return parts[0] + "".join(p.capitalize() for p in parts[1:])


class ApiModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


def fmt_dec(value: Optional[Decimal], places: int = 2) -> Optional[str]:
    if value is None:
        return None
    return str(value.quantize(Decimal(10) ** (-places)))


MarketSymbol = Literal["NIFTY", "SENSEX", "BANKNIFTY", "BANKEX"]
AccountMode = Literal["LIVE_PAPER", "REPLAY"]
SignalAction = Literal["BUY", "SELL", "HOLD"]
OptionType = Literal["CE", "PE"]
Timeframe = Literal["1m", "5m", "15m"]
HealthState = Literal["HEALTHY", "DEGRADED", "DISCONNECTED", "STOPPED", "UNKNOWN"]
DataFreshness = Literal["FRESH", "STALE", "DELAYED", "UNAVAILABLE"]
MarketSessionState = Literal["OPEN", "PRE_OPEN", "POST_CLOSE", "CLOSED", "HOLIDAY", "UNKNOWN"]
AutoTradePolicy = Literal["SINGLE_MARKET", "CHOOSE_BEST", "AUTO_SELECT_ON_OPEN", "SELECTED_MARKETS_ON_OPEN"]
AutoTradeRunState = Literal["OFF", "ARMED_WAITING_OPEN", "ACTIVE", "MARKET_UNAVAILABLE", "DISABLED_WITH_OPEN_POSITION", "ERROR"]
ReplayJobState = Literal[
    "IDLE", "QUEUED", "CHECKING_CALENDAR", "CHECKING_DATA", "DOWNLOADING_CANDLES",
    "PROCESSING_MARKETS", "PROCESSING_TRADES", "SAVING_RESULTS",
    "COMPLETED", "INCOMPLETE", "BLOCKED", "FAILED",
]
DataQualityStatus = Literal[
    "VERIFIED_ACTUAL", "INDEX_ONLY", "PARTIAL_COVERAGE", "MISSING_OPTION_DATA",
    "RATE_LIMITED", "PROVIDER_ERROR", "BLOCKED_MISSING_DATA", "UNAVAILABLE",
]


class AccountSummarySchema(ApiModel):
    account_mode: AccountMode
    currency: Literal["INR"] = "INR"
    starting_capital: str
    current_balance: str
    available_capital: str
    reserved_capital: str
    realized_pnl: str
    unrealized_pnl: str
    today_pnl: str
    total_charges: str
    winning_trades: int
    losing_trades: int
    total_trades: int
    win_rate_percent: Optional[str] = None
    lot_sizing_mode: Literal["WHOLE_LOT"] = "WHOLE_LOT"
    compounding_enabled: bool = True
    real_trading_enabled: Literal[False] = False
    updated_at: Optional[str] = None


class MarketSessionSchema(ApiModel):
    market: MarketSymbol
    exchange: Literal["NSE", "BSE"]
    state: MarketSessionState
    trading_date: Optional[str] = None
    is_holiday: bool = False
    holiday_name: Optional[str] = None
    open_time: Optional[str] = None
    close_time: Optional[str] = None
    next_open_time: Optional[str] = None
    force_close_time: Optional[str] = None
    source: Literal["EXCHANGE_CALENDAR"] = "EXCHANGE_CALENDAR"


class SignalSchema(ApiModel):
    id: str
    market: MarketSymbol
    action: SignalAction
    option_type: Optional[OptionType] = None
    signal_time: str
    candle_time: str
    strategy_name: str
    timeframe: Literal["1m"] = "1m"
    validity: Literal["VALID", "EXPIRED", "SUPPRESSED", "INVALID", "PENDING"] = "VALID"
    quality_label: Optional[str] = None
    quality_score: Optional[str] = None
    explanation: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class MarketSnapshotSchema(ApiModel):
    market: MarketSymbol
    exchange: Literal["NSE", "BSE"]
    last_price: Optional[str] = None
    absolute_change: Optional[str] = None
    percent_change: Optional[str] = None
    session: MarketSessionSchema
    freshness: DataFreshness
    last_updated_at: Optional[str] = None
    current_signal: Optional[SignalSchema] = None
    option_direction: Optional[OptionType] = None
    day_high: Optional[str] = None
    day_low: Optional[str] = None
    previous_close: Optional[str] = None
    atm_strike: Optional[int] = None
    notes: Optional[str] = None


class CandleSchema(ApiModel):
    time: int
    timestamp: str
    open: float
    high: float
    low: float
    close: float
    volume: Optional[float] = None


class ChartMarkerSchema(ApiModel):
    id: str
    timestamp: str
    time: int
    kind: Literal["BUY_SIGNAL", "SELL_SIGNAL", "ENTRY", "EXIT"]
    price: str
    label: str


class IndicatorSeriesPointSchema(ApiModel):
    time: int
    timestamp: str
    value: float


class IndicatorSeriesSchema(ApiModel):
    id: str
    name: str
    color: Optional[str] = None
    points: List[IndicatorSeriesPointSchema] = Field(default_factory=list)


class MarketCandlesResponseSchema(ApiModel):
    market: MarketSymbol
    timeframe: Timeframe
    source: Literal["BACKEND_LIVE", "BACKEND_HISTORICAL", "UNAVAILABLE"]
    base_input_timeframe: Literal["1m"] = "1m"
    candles: List[CandleSchema] = Field(default_factory=list)
    markers: List[ChartMarkerSchema] = Field(default_factory=list)
    overlays: List[IndicatorSeriesSchema] = Field(default_factory=list)
    last_updated_at: Optional[str] = None
    message: Optional[str] = None


class PositionSchema(ApiModel):
    id: str
    account_mode: AccountMode
    market: MarketSymbol
    option_symbol: str
    option_type: OptionType
    strike_price: int
    expiry_date: str
    lots: int
    lot_size: int
    quantity: int
    entry_price: str
    current_price: Optional[str] = None
    stop_loss: Optional[str] = None
    target_price: Optional[str] = None
    exit_info: Optional[str] = None
    unrealized_pnl: Optional[str] = None
    charges: str
    status: Literal["OPEN", "CLOSING", "EXIT_PENDING", "CLOSED"]
    entry_time: str
    updated_at: str


class TradeSchema(ApiModel):
    id: str
    account_mode: AccountMode
    market: MarketSymbol
    option_symbol: str
    option_type: OptionType
    strike_price: int
    expiry_date: str
    lots: int
    lot_size: int
    quantity: int
    entry_time: str
    exit_time: Optional[str] = None
    entry_price: str
    exit_price: Optional[str] = None
    gross_pnl: Optional[str] = None
    charges: str
    net_pnl: Optional[str] = None
    result: Literal["WIN", "LOSS", "BREAKEVEN", "OPEN"]
    status: Literal["COMPLETED", "OPEN", "CANCELLED", "FORCE_CLOSED"]
    exit_reason: Optional[str] = None
    replay_session_id: Optional[str] = None


class TransactionSchema(ApiModel):
    id: str
    account_mode: AccountMode
    timestamp: str
    type: Literal["INITIAL_CAPITAL", "TRADE_ENTRY_MARGIN", "TRADE_EXIT_PNL", "CHARGES", "RESERVE_ALLOCATION", "ADJUSTMENT"]
    description: str
    market: Optional[MarketSymbol] = None
    trade_id: Optional[str] = None
    amount: str
    balance_after: str


class ActivityEventSchema(ApiModel):
    id: str
    timestamp: str
    account_mode: Optional[AccountMode] = None
    category: Literal["SIGNAL", "ENTRY", "EXIT", "TRADE_COMPLETE", "REPLAY", "CONNECTION_WARNING", "SYSTEM"]
    severity: Literal["INFO", "SUCCESS", "WARNING", "ERROR"]
    market: Optional[MarketSymbol] = None
    title: str
    detail: Optional[str] = None


class AutoTradeConfigRequest(ApiModel):
    policy: AutoTradePolicy
    selected_market: Optional[MarketSymbol] = None
    selected_markets: Optional[List[MarketSymbol]] = None


class AutoTradeStatusSchema(ApiModel):
    enabled: bool
    state: AutoTradeRunState
    policy: Optional[AutoTradePolicy] = None
    active_market: Optional[MarketSymbol] = None
    configured_markets: List[MarketSymbol] = Field(default_factory=list)
    next_eligible_session: Optional[str] = None
    has_open_position: bool = False
    priority_order: List[MarketSymbol] = Field(default_factory=lambda: ["NIFTY", "SENSEX", "BANKNIFTY", "BANKEX"])
    status_message: str
    updated_at: Optional[str] = None


class AutoTradeActionResponseSchema(ApiModel):
    ok: bool
    status: AutoTradeStatusSchema
    message: str


class DataQualitySchema(ApiModel):
    status: DataQualityStatus
    underlying_data_verified: bool
    option_data_verified: bool
    coverage_percent: Optional[str] = None
    missing_contracts: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    provider_errors: List[str] = Field(default_factory=list)


class ReplayMarketProgressSchema(ApiModel):
    market: MarketSymbol
    state: ReplayJobState
    progress_percent: int
    candles_processed: Optional[int] = None
    candles_expected: Optional[int] = None
    trades_count: Optional[int] = None
    data_quality: DataQualitySchema
    message: Optional[str] = None
    updated_at: Optional[str] = None


class ReplaySessionSchema(ApiModel):
    id: str
    trading_date: str
    state: ReplayJobState
    progress_percent: int
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    scheduled_for_ist: str = "18:00"
    overall_data_quality: DataQualitySchema
    markets: List[ReplayMarketProgressSchema] = Field(default_factory=list)
    total_trades: Optional[int] = None
    net_pnl: Optional[str] = None
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


class ReplayMarketResultSchema(ApiModel):
    market: MarketSymbol
    trades: int
    winning_trades: int
    losing_trades: int
    win_rate_percent: Optional[str] = None
    gross_pnl: str
    charges: str
    net_pnl: str
    data_quality: DataQualitySchema


class ReplayReportSchema(ApiModel):
    session_id: str
    trading_date: str
    state: ReplayJobState
    overall_result_label: str
    starting_capital: str
    ending_capital: str
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate_percent: Optional[str] = None
    gross_pnl: str
    total_charges: str
    net_pnl: str
    max_drawdown: Optional[str] = None
    data_quality: DataQualitySchema
    market_results: List[ReplayMarketResultSchema] = Field(default_factory=list)
    trades: List[TradeSchema] = Field(default_factory=list)
    execution_assumptions: List[str] = Field(default_factory=list)
    generated_at: str


class ReplayHistoryItemSchema(ApiModel):
    id: str
    trading_date: str
    state: ReplayJobState
    total_trades: Optional[int] = None
    net_pnl: Optional[str] = None
    data_quality_status: DataQualityStatus
    completed_at: Optional[str] = None


class AnalyticsSnapshotSchema(ApiModel):
    account_mode: AccountMode
    range: Literal["7D", "30D", "90D", "ALL"]
    pnl_over_time: List[Dict[str, Any]] = Field(default_factory=list)
    daily_performance: List[Dict[str, Any]] = Field(default_factory=list)
    win_loss_distribution: List[Dict[str, Any]] = Field(default_factory=list)
    market_performance: List[Dict[str, Any]] = Field(default_factory=list)
    charges_over_time: List[Dict[str, Any]] = Field(default_factory=list)
    drawdown_series: List[Dict[str, Any]] = Field(default_factory=list)
    average_win: Optional[str] = None
    average_loss: Optional[str] = None
    total_trades: int = 0
    updated_at: Optional[str] = None


class BackendTradingSettingsSchema(ApiModel):
    starting_virtual_capital: str
    reserved_capital: str
    max_open_positions: Literal[1] = 1
    lot_sizing: Literal["WHOLE_LOT"] = "WHOLE_LOT"
    compounding_enabled: bool = True
    force_close_time_ist: Literal["15:20"] = "15:20"
    replay_schedule_ist: str = "18:00"
    scheduler_interval_seconds: Literal[7] = 7
    market_priority_order: List[MarketSymbol] = Field(default_factory=lambda: ["NIFTY", "SENSEX", "BANKNIFTY", "BANKEX"])
    timezone: Literal["Asia/Kolkata"] = "Asia/Kolkata"
    real_trading_enabled: Literal[False] = False
    daily_loss_limit_configured: Literal[False] = False
    max_trades_per_day_configured: Literal[False] = False
    strategy_name: str
    market_data_provider: Literal["Angel One SmartAPI"] = "Angel One SmartAPI"
    provider_connection_state: HealthState
    last_data_update_at: Optional[str] = None
    data_freshness: DataFreshness
    data_errors: List[str] = Field(default_factory=list)
    historical_data_available: Optional[bool] = None


class SystemComponentStatusSchema(ApiModel):
    id: str
    name: str
    status: HealthState
    detail: str
    last_checked_at: Optional[str] = None


class SystemHealthSchema(ApiModel):
    overall: HealthState
    api_status: HealthState
    database_status: HealthState
    angel_one_status: HealthState
    websocket_status: HealthState
    market_data_freshness: DataFreshness
    trading_engine_status: HealthState
    scheduler_status: HealthState
    replay_engine_status: HealthState
    scheduler_interval_seconds: Literal[7] = 7
    last_scheduler_run_at: Optional[str] = None
    last_data_sync_at: Optional[str] = None
    latest_error: Optional[str] = None
    latest_warning: Optional[str] = None
    version: Optional[str] = None
    build_id: Optional[str] = None
    components: List[SystemComponentStatusSchema] = Field(default_factory=list)
    checked_at: str


class DashboardHealthSummarySchema(ApiModel):
    overall: HealthState
    api_status: HealthState
    angel_one_status: HealthState
    websocket_status: HealthState
    market_data_freshness: DataFreshness
    last_data_sync_at: Optional[str] = None
    scheduler_interval_seconds: Literal[7] = 7


class MarketSessionSummarySchema(ApiModel):
    label: str
    state: MarketSessionState
    source: Literal["EXCHANGE_CALENDAR"] = "EXCHANGE_CALENDAR"


class DashboardSnapshotSchema(ApiModel):
    account_mode: AccountMode
    account: AccountSummarySchema
    markets: List[MarketSnapshotSchema]
    open_position: Optional[PositionSchema] = None
    auto_trade: AutoTradeStatusSchema
    recent_activity: List[ActivityEventSchema]
    system_health: DashboardHealthSummarySchema
    market_session_summary: MarketSessionSummarySchema
    fetched_at: str
