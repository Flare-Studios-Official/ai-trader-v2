/**
 * AI Trader V2 — Frontend/Backend Integration Contract Types
 *
 * IMPORTANT:
 * - These types define the PROPOSED contract for the separately developed backend.
 * - Backend timestamps MUST be ISO 8601 UTC strings (e.g. "2026-12-21T09:15:00Z").
 *   The frontend displays them in Asia/Kolkata (IST).
 * - Money values are decimal-safe strings (e.g. "30000.00", "-412.50") to avoid
 *   IEEE-754 floating-point drift. The frontend never calculates authoritative P&L.
 * - Real-money trading is NOT part of V2 and is permanently DISABLED.
 */

export type MarketSymbol = 'NIFTY' | 'SENSEX' | 'BANKNIFTY' | 'BANKEX';

export const MARKET_PRIORITY_ORDER: readonly MarketSymbol[] = [
  'NIFTY',
  'SENSEX',
  'BANKNIFTY',
  'BANKEX',
] as const;

export const AUTO_TRADE_MENU_MARKET_ORDER: readonly MarketSymbol[] = [
  'NIFTY',
  'SENSEX',
  'BANKEX',
  'BANKNIFTY',
] as const;

/** Decimal-safe numeric string supplied by backend (e.g. "24567.85", "-125.50"). */
export type DecimalString = string;

/** ISO 8601 UTC timestamp string (e.g. "2026-12-21T09:30:00Z"). */
export type IsoTimestamp = string;

/** Trading mode — completely separate accounts, positions, ledgers and reports. */
export type AccountMode = 'LIVE_PAPER' | 'REPLAY';

/** Signal values produced exclusively by the backend ApexPulse V13 1m engine. */
export type SignalAction = 'BUY' | 'SELL' | 'HOLD';

/** BUY maps to CE option; SELL maps to PE option. */
export type OptionType = 'CE' | 'PE';

/** Candle chart timeframe controls. Strategy input is always 1m on backend. */
export type Timeframe = '1m' | '5m' | '15m';

export type HealthState = 'HEALTHY' | 'DEGRADED' | 'DISCONNECTED' | 'STOPPED' | 'UNKNOWN';

export type DataFreshness = 'FRESH' | 'STALE' | 'DELAYED' | 'UNAVAILABLE';

export type MarketSessionState = 'OPEN' | 'PRE_OPEN' | 'POST_CLOSE' | 'CLOSED' | 'HOLIDAY' | 'UNKNOWN';

export interface ApiError {
  code: string;
  message: string;
  details?: Record<string, unknown>;
  status?: number;
  requestId?: string;
  timestamp?: IsoTimestamp;
}

export interface AccountSummary {
  accountMode: AccountMode;
  currency: 'INR';
  startingCapital: DecimalString;
  currentBalance: DecimalString;
  availableCapital: DecimalString;
  reservedCapital: DecimalString;
  realizedPnl: DecimalString;
  unrealizedPnl: DecimalString;
  todayPnl: DecimalString;
  totalCharges: DecimalString;
  winningTrades: number;
  losingTrades: number;
  totalTrades: number;
  winRatePercent: DecimalString | null;
  lotSizingMode: 'WHOLE_LOT';
  compoundingEnabled: boolean;
  realTradingEnabled: false;
  updatedAt: IsoTimestamp | null;
}

export interface MarketSession {
  market: MarketSymbol;
  exchange: 'NSE' | 'BSE';
  state: MarketSessionState;
  tradingDate: string | null; // YYYY-MM-DD in IST
  isHoliday: boolean;
  holidayName: string | null;
  openTime: IsoTimestamp | null;
  closeTime: IsoTimestamp | null;
  nextOpenTime: IsoTimestamp | null;
  forceCloseTime: IsoTimestamp | null; // 15:20 IST
  source: 'EXCHANGE_CALENDAR';
}

export interface Signal {
  id: string;
  market: MarketSymbol;
  action: SignalAction;
  optionType: OptionType | null; // BUY -> CE, SELL -> PE, HOLD -> null
  signalTime: IsoTimestamp;
  candleTime: IsoTimestamp;
  strategyName: string; // e.g., "ApexPulse V13"
  timeframe: '1m';
  validity: 'VALID' | 'EXPIRED' | 'SUPPRESSED' | 'INVALID' | 'PENDING';
  qualityLabel?: string | null;
  qualityScore?: DecimalString | null;
  explanation?: string | null;
  metadata?: Record<string, string | number | boolean | null>;
}

export interface MarketSnapshot {
  market: MarketSymbol;
  exchange: 'NSE' | 'BSE';
  lastPrice: DecimalString | null;
  absoluteChange: DecimalString | null;
  percentChange: DecimalString | null;
  session: MarketSession;
  freshness: DataFreshness;
  lastUpdatedAt: IsoTimestamp | null;
  currentSignal: Signal | null;
  optionDirection: OptionType | null;
  dayHigh?: DecimalString | null;
  dayLow?: DecimalString | null;
  previousClose?: DecimalString | null;
  atmStrike?: number | null;
  notes?: string | null;
}

export interface Candle {
  /** Unix epoch seconds (for lightweight-charts) derived from backend ISO UTC timestamp. */
  time: number;
  timestamp: IsoTimestamp;
  open: number;
  high: number;
  low: number;
  close: number;
  volume?: number | null;
}

export interface ChartMarker {
  id: string;
  timestamp: IsoTimestamp;
  time: number;
  kind: 'BUY_SIGNAL' | 'SELL_SIGNAL' | 'ENTRY' | 'EXIT';
  price: DecimalString;
  label: string;
}

export interface IndicatorSeries {
  id: string;
  name: string;
  color?: string;
  points: Array<{ time: number; timestamp: IsoTimestamp; value: number }>;
}

export interface MarketCandlesResponse {
  market: MarketSymbol;
  timeframe: Timeframe;
  source: 'BACKEND_LIVE' | 'BACKEND_HISTORICAL' | 'UNAVAILABLE';
  baseInputTimeframe: '1m';
  candles: Candle[];
  markers: ChartMarker[];
  overlays: IndicatorSeries[];
  lastUpdatedAt: IsoTimestamp | null;
  message?: string | null;
}

export interface Position {
  id: string;
  accountMode: AccountMode;
  market: MarketSymbol;
  optionSymbol: string;
  optionType: OptionType;
  strikePrice: number;
  expiryDate: string; // YYYY-MM-DD
  lots: number;
  lotSize: number;
  quantity: number;
  entryPrice: DecimalString;
  currentPrice: DecimalString | null;
  stopLoss: DecimalString | null;
  targetPrice: DecimalString | null;
  exitInfo: string | null;
  unrealizedPnl: DecimalString | null;
  charges: DecimalString;
  status: 'OPEN' | 'CLOSING' | 'EXIT_PENDING' | 'CLOSED';
  entryTime: IsoTimestamp;
  updatedAt: IsoTimestamp;
}

export interface Trade {
  id: string;
  accountMode: AccountMode;
  market: MarketSymbol;
  optionSymbol: string;
  optionType: OptionType;
  strikePrice: number;
  expiryDate: string;
  lots: number;
  lotSize: number;
  quantity: number;
  entryTime: IsoTimestamp;
  exitTime: IsoTimestamp | null;
  entryPrice: DecimalString;
  exitPrice: DecimalString | null;
  grossPnl: DecimalString | null;
  charges: DecimalString;
  netPnl: DecimalString | null;
  result: 'WIN' | 'LOSS' | 'BREAKEVEN' | 'OPEN';
  status: 'COMPLETED' | 'OPEN' | 'CANCELLED' | 'FORCE_CLOSED';
  exitReason?: string | null;
  replaySessionId?: string | null;
}

export interface Transaction {
  id: string;
  accountMode: AccountMode;
  timestamp: IsoTimestamp;
  type:
    | 'INITIAL_CAPITAL'
    | 'TRADE_ENTRY_MARGIN'
    | 'TRADE_EXIT_PNL'
    | 'CHARGES'
    | 'RESERVE_ALLOCATION'
    | 'ADJUSTMENT';
  description: string;
  market?: MarketSymbol | null;
  tradeId?: string | null;
  amount: DecimalString;
  balanceAfter: DecimalString;
}

export interface ActivityEvent {
  id: string;
  timestamp: IsoTimestamp;
  accountMode?: AccountMode | null;
  category:
    | 'SIGNAL'
    | 'ENTRY'
    | 'EXIT'
    | 'TRADE_COMPLETE'
    | 'REPLAY'
    | 'CONNECTION_WARNING'
    | 'SYSTEM';
  severity: 'INFO' | 'SUCCESS' | 'WARNING' | 'ERROR';
  market?: MarketSymbol | null;
  title: string;
  detail?: string | null;
}

/**
 * Exact Auto Trade selection policies matching the 7-choice menu:
 * 1-4: SINGLE_MARKET (NIFTY, SENSEX, BANKEX, BANKNIFTY)
 * 5:   CHOOSE_BEST
 * 6:   AUTO_SELECT_ON_OPEN
 * 7:   SELECTED_MARKETS_ON_OPEN (second popup multi-select)
 */
export type AutoTradePolicy =
  | 'SINGLE_MARKET'
  | 'CHOOSE_BEST'
  | 'AUTO_SELECT_ON_OPEN'
  | 'SELECTED_MARKETS_ON_OPEN';

export interface AutoTradeConfig {
  policy: AutoTradePolicy;
  selectedMarket?: MarketSymbol | null;
  selectedMarkets?: MarketSymbol[];
}

export type AutoTradeRunState =
  | 'OFF'
  | 'ARMED_WAITING_OPEN'
  | 'ACTIVE'
  | 'MARKET_UNAVAILABLE'
  | 'DISABLED_WITH_OPEN_POSITION'
  | 'ERROR';

export interface AutoTradeStatus {
  enabled: boolean;
  state: AutoTradeRunState;
  policy: AutoTradePolicy | null;
  activeMarket: MarketSymbol | null;
  configuredMarkets: MarketSymbol[];
  nextEligibleSession: IsoTimestamp | null;
  hasOpenPosition: boolean;
  priorityOrder: readonly MarketSymbol[];
  statusMessage: string;
  updatedAt: IsoTimestamp | null;
}

export interface AutoTradeActionResponse {
  ok: boolean;
  status: AutoTradeStatus;
  message: string;
}

export type ReplayJobState =
  | 'IDLE'
  | 'QUEUED'
  | 'CHECKING_CALENDAR'
  | 'CHECKING_DATA'
  | 'DOWNLOADING_CANDLES'
  | 'PROCESSING_MARKETS'
  | 'PROCESSING_TRADES'
  | 'SAVING_RESULTS'
  | 'COMPLETED'
  | 'INCOMPLETE'
  | 'BLOCKED'
  | 'FAILED';

export type DataQualityStatus =
  | 'VERIFIED_ACTUAL'
  | 'INDEX_ONLY'
  | 'PARTIAL_COVERAGE'
  | 'MISSING_OPTION_DATA'
  | 'RATE_LIMITED'
  | 'PROVIDER_ERROR'
  | 'BLOCKED_MISSING_DATA'
  | 'UNAVAILABLE';

export interface DataQuality {
  status: DataQualityStatus;
  underlyingDataVerified: boolean;
  optionDataVerified: boolean;
  coveragePercent: DecimalString | null;
  missingContracts: string[];
  warnings: string[];
  providerErrors: string[];
}

export interface ReplayMarketProgress {
  market: MarketSymbol;
  state: ReplayJobState;
  progressPercent: number;
  candlesProcessed: number | null;
  candlesExpected: number | null;
  tradesCount: number | null;
  dataQuality: DataQuality;
  message: string | null;
  updatedAt: IsoTimestamp | null;
}

export interface ReplaySession {
  id: string;
  tradingDate: string; // YYYY-MM-DD (latest completed exchange trading session)
  state: ReplayJobState;
  progressPercent: number;
  startedAt: IsoTimestamp | null;
  completedAt: IsoTimestamp | null;
  scheduledForIst: string; // Default intended ~18:00 IST
  overallDataQuality: DataQuality;
  markets: ReplayMarketProgress[];
  totalTrades: number | null;
  netPnl: DecimalString | null;
  errors: string[];
  warnings: string[];
}

export interface ReplayMarketResult {
  market: MarketSymbol;
  trades: number;
  winningTrades: number;
  losingTrades: number;
  winRatePercent: DecimalString | null;
  grossPnl: DecimalString;
  charges: DecimalString;
  netPnl: DecimalString;
  dataQuality: DataQuality;
}

export interface ReplayReport {
  sessionId: string;
  tradingDate: string;
  state: ReplayJobState;
  overallResultLabel: string;
  startingCapital: DecimalString;
  endingCapital: DecimalString;
  totalTrades: number;
  winningTrades: number;
  losingTrades: number;
  winRatePercent: DecimalString | null;
  grossPnl: DecimalString;
  totalCharges: DecimalString;
  netPnl: DecimalString;
  maxDrawdown: DecimalString | null;
  dataQuality: DataQuality;
  marketResults: ReplayMarketResult[];
  trades: Trade[];
  executionAssumptions: string[];
  generatedAt: IsoTimestamp;
}

export interface ReplayHistoryItem {
  id: string;
  tradingDate: string;
  state: ReplayJobState;
  totalTrades: number | null;
  netPnl: DecimalString | null;
  dataQualityStatus: DataQualityStatus;
  completedAt: IsoTimestamp | null;
}

export interface AnalyticsSnapshot {
  accountMode: AccountMode;
  range: '7D' | '30D' | '90D' | 'ALL';
  pnlOverTime: Array<{ date: string; netPnl: number; cumulativePnl: number }>;
  dailyPerformance: Array<{ date: string; netPnl: number; trades: number }>;
  winLossDistribution: Array<{ label: string; count: number }>;
  marketPerformance: Array<{
    market: MarketSymbol;
    trades: number;
    netPnl: number;
    winRatePercent: number | null;
  }>;
  chargesOverTime: Array<{ date: string; charges: number }>;
  drawdownSeries: Array<{ date: string; drawdown: number }>;
  averageWin: DecimalString | null;
  averageLoss: DecimalString | null;
  totalTrades: number;
  updatedAt: IsoTimestamp | null;
}

export interface BackendTradingSettings {
  startingVirtualCapital: DecimalString;
  reservedCapital: DecimalString;
  maxOpenPositions: 1;
  lotSizing: 'WHOLE_LOT';
  compoundingEnabled: boolean;
  forceCloseTimeIst: '15:20';
  replayScheduleIst: '18:00';
  schedulerIntervalSeconds: 7;
  marketPriorityOrder: readonly MarketSymbol[];
  timezone: 'Asia/Kolkata';
  realTradingEnabled: false;
  dailyLossLimitConfigured: false;
  maxTradesPerDayConfigured: false;
  strategyName: string;
  marketDataProvider: 'Angel One SmartAPI';
  providerConnectionState: HealthState;
  lastDataUpdateAt: IsoTimestamp | null;
  dataFreshness: DataFreshness;
  dataErrors: string[];
  historicalDataAvailable: boolean | null;
}

export interface SystemComponentStatus {
  id: string;
  name: string;
  status: HealthState;
  detail: string;
  lastCheckedAt: IsoTimestamp | null;
}

export interface SystemHealth {
  overall: HealthState;
  apiStatus: HealthState;
  databaseStatus: HealthState;
  angelOneStatus: HealthState;
  websocketStatus: HealthState;
  marketDataFreshness: DataFreshness;
  tradingEngineStatus: HealthState;
  schedulerStatus: HealthState;
  replayEngineStatus: HealthState;
  schedulerIntervalSeconds: 7;
  lastSchedulerRunAt: IsoTimestamp | null;
  lastDataSyncAt: IsoTimestamp | null;
  latestError: string | null;
  latestWarning: string | null;
  version: string | null;
  buildId: string | null;
  components: SystemComponentStatus[];
  checkedAt: IsoTimestamp;
}

export interface DashboardSnapshot {
  accountMode: AccountMode;
  account: AccountSummary;
  markets: MarketSnapshot[];
  openPosition: Position | null;
  autoTrade: AutoTradeStatus;
  recentActivity: ActivityEvent[];
  systemHealth: Pick<
    SystemHealth,
    | 'overall'
    | 'apiStatus'
    | 'angelOneStatus'
    | 'websocketStatus'
    | 'marketDataFreshness'
    | 'lastDataSyncAt'
    | 'schedulerIntervalSeconds'
  >;
  marketSessionSummary: {
    label: string;
    state: MarketSessionState;
    source: 'EXCHANGE_CALENDAR';
  };
  fetchedAt: IsoTimestamp;
}

/**
 * Proposed WebSocket / SSE event envelope for live updates.
 * Backend pushes these messages; frontend only renders them.
 */
export type RealtimeEventType =
  | 'market.quote'
  | 'signal.updated'
  | 'position.updated'
  | 'auto_trade.updated'
  | 'system.health'
  | 'replay.progress';

export interface RealtimeEvent<T = unknown> {
  type: RealtimeEventType;
  timestamp: IsoTimestamp;
  payload: T;
}
