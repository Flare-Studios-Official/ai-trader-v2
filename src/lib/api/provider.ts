import type {
  AccountMode,
  AccountSummary,
  AnalyticsSnapshot,
  ApiError,
  AutoTradeActionResponse,
  AutoTradeConfig,
  AutoTradeStatus,
  BackendTradingSettings,
  DashboardSnapshot,
  MarketCandlesResponse,
  MarketSnapshot,
  MarketSymbol,
  Position,
  ReplayHistoryItem,
  ReplayReport,
  ReplaySession,
  Signal,
  SystemHealth,
  Timeframe,
  Trade,
  Transaction,
} from '../../types/api';

export interface TradeFilters {
  accountMode?: AccountMode | 'ALL';
  market?: MarketSymbol | 'ALL';
  result?: 'ALL' | 'WIN' | 'LOSS' | 'BREAKEVEN';
  status?: 'ALL' | 'COMPLETED' | 'OPEN' | 'FORCE_CLOSED' | 'CANCELLED';
  dateFrom?: string;
  dateTo?: string;
}

export interface TradingApiProvider {
  readonly mode: 'backend' | 'demo' | 'disconnected';
  readonly label: string;

  getSystemHealth(): Promise<SystemHealth>;
  getDashboard(accountMode: AccountMode): Promise<DashboardSnapshot>;
  getAccountSummary(accountMode: AccountMode): Promise<AccountSummary>;
  getMarkets(): Promise<MarketSnapshot[]>;
  getMarketCandles(market: MarketSymbol, timeframe: Timeframe): Promise<MarketCandlesResponse>;
  getSignals(market?: MarketSymbol): Promise<Signal[]>;
  getOpenPosition(accountMode: AccountMode): Promise<Position | null>;
  getTrades(filters?: TradeFilters): Promise<Trade[]>;
  getTransactions(accountMode: AccountMode): Promise<Transaction[]>;
  getAnalytics(
    accountMode: AccountMode,
    range: '7D' | '30D' | '90D' | 'ALL'
  ): Promise<AnalyticsSnapshot>;
  getSettings(): Promise<BackendTradingSettings>;

  getAutoTradeStatus(): Promise<AutoTradeStatus>;
  enableAutoTrade(config: AutoTradeConfig): Promise<AutoTradeActionResponse>;
  disableAutoTrade(): Promise<AutoTradeActionResponse>;

  startFullReplay(): Promise<ReplaySession>;
  getCurrentReplay(): Promise<ReplaySession | null>;
  getReplayHistory(): Promise<ReplayHistoryItem[]>;
  getReplayDetail(sessionId: string): Promise<ReplaySession>;
  getReplayReport(sessionId: string): Promise<ReplayReport>;
}

export class ApiClientError extends Error {
  public readonly apiError: ApiError;

  constructor(apiError: ApiError) {
    super(apiError.message);
    this.name = 'ApiClientError';
    this.apiError = apiError;
  }
}

export function createBackendUnavailableError(operation: string): ApiClientError {
  return new ApiClientError({
    code: 'BACKEND_NOT_CONNECTED',
    message: `Backend API is not connected (VITE_API_BASE_URL is not configured). Cannot perform "${operation}".`,
    status: 503,
    timestamp: new Date().toISOString(),
  });
}

export function createDemoActionBlockedError(operation: string, endpoint: string): ApiClientError {
  return new ApiClientError({
    code: 'DEMO_MODE_ACTION_BLOCKED',
    message: `Demo preview mode does not simulate "${operation}". Connect the real backend (${endpoint}) to execute this action.`,
    status: 409,
    timestamp: new Date().toISOString(),
  });
}
