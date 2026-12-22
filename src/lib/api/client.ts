import type {
  AccountMode,
  AccountSummary,
  AnalyticsSnapshot,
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
import { API_ENDPOINTS } from './endpoints';
import {
  ApiClientError,
  createBackendUnavailableError,
  type TradeFilters,
  type TradingApiProvider,
} from './provider';

interface RequestOptions {
  method?: 'GET' | 'POST';
  body?: unknown;
  signal?: AbortSignal;
}

/**
 * Real HTTP client targeting the proposed Claude backend contract.
 * Does NOT contain any trading calculations or broker credentials.
 */
export class BackendApiClient implements TradingApiProvider {
  public readonly mode = 'backend' as const;
  public readonly label = 'Backend API';
  private readonly baseUrl: string;

  constructor(baseUrl: string) {
    this.baseUrl = baseUrl.replace(/\/+$/, '');
  }

  private async request<T>(path: string, options?: RequestOptions): Promise<T> {
    if (!this.baseUrl) {
      throw createBackendUnavailableError(path);
    }

    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 15000);

    try {
      const response = await fetch(`${this.baseUrl}${path}`, {
        method: options?.method ?? 'GET',
        headers: {
          Accept: 'application/json',
          ...(options?.body ? { 'Content-Type': 'application/json' } : {}),
        },
        body: options?.body ? JSON.stringify(options.body) : undefined,
        signal: options?.signal ?? controller.signal,
      });

      const contentType = response.headers.get('content-type') ?? '';
      const isJson = contentType.includes('application/json');

      if (!response.ok) {
        const errorBody = isJson ? ((await response.json().catch(() => null)) as Record<string, unknown> | null) : null;
        const rawDetail = errorBody?.detail;
        const detailObj =
          rawDetail && typeof rawDetail === 'object' && !Array.isArray(rawDetail)
            ? (rawDetail as Record<string, unknown>)
            : null;
        const detailMessage =
          typeof rawDetail === 'string'
            ? rawDetail
            : typeof detailObj?.message === 'string'
              ? detailObj.message
              : undefined;
        throw new ApiClientError({
          code:
            typeof errorBody?.code === 'string'
              ? errorBody.code
              : typeof detailObj?.code === 'string'
                ? detailObj.code
                : `HTTP_${response.status}`,
          message:
            typeof errorBody?.message === 'string'
              ? errorBody.message
              : detailMessage ?? `Backend request failed (${response.status} ${response.statusText})`,
          status: response.status,
          requestId: typeof errorBody?.requestId === 'string' ? errorBody.requestId : undefined,
          timestamp: new Date().toISOString(),
        });
      }

      if (!isJson) {
        throw new ApiClientError({
          code: 'INVALID_CONTENT_TYPE',
          message: 'Backend returned a non-JSON response.',
          status: response.status,
          timestamp: new Date().toISOString(),
        });
      }

      return (await response.json()) as T;
    } catch (error) {
      if (error instanceof ApiClientError) throw error;
      if (error instanceof DOMException && error.name === 'AbortError') {
        throw new ApiClientError({
          code: 'REQUEST_TIMEOUT',
          message: 'Request to backend timed out. Check backend health and try again.',
          status: 504,
          timestamp: new Date().toISOString(),
        });
      }
      throw new ApiClientError({
        code: 'NETWORK_ERROR',
        message: 'Unable to reach backend API. Verify the backend URL, CORS settings, and connectivity.',
        status: 0,
        timestamp: new Date().toISOString(),
      });
    } finally {
      window.clearTimeout(timeout);
    }
  }

  getSystemHealth(): Promise<SystemHealth> {
    return this.request<SystemHealth>(API_ENDPOINTS.health);
  }

  getDashboard(accountMode: AccountMode): Promise<DashboardSnapshot> {
    return this.request<DashboardSnapshot>(API_ENDPOINTS.dashboard(accountMode));
  }

  getAccountSummary(accountMode: AccountMode): Promise<AccountSummary> {
    return this.request<AccountSummary>(API_ENDPOINTS.accountSummary(accountMode));
  }

  getMarkets(): Promise<MarketSnapshot[]> {
    return this.request<MarketSnapshot[]>(API_ENDPOINTS.markets);
  }

  getMarketCandles(market: MarketSymbol, timeframe: Timeframe): Promise<MarketCandlesResponse> {
    return this.request<MarketCandlesResponse>(API_ENDPOINTS.marketCandles(market, timeframe));
  }

  getSignals(market?: MarketSymbol): Promise<Signal[]> {
    return this.request<Signal[]>(API_ENDPOINTS.signals(market));
  }

  getOpenPosition(accountMode: AccountMode): Promise<Position | null> {
    return this.request<Position | null>(API_ENDPOINTS.openPosition(accountMode));
  }

  getTrades(filters?: TradeFilters): Promise<Trade[]> {
    const params = new URLSearchParams();
    if (filters?.accountMode && filters.accountMode !== 'ALL') {
      params.set('accountMode', filters.accountMode);
    }
    if (filters?.market && filters.market !== 'ALL') params.set('market', filters.market);
    if (filters?.result && filters.result !== 'ALL') params.set('result', filters.result);
    if (filters?.status && filters.status !== 'ALL') params.set('status', filters.status);
    if (filters?.dateFrom) params.set('dateFrom', filters.dateFrom);
    if (filters?.dateTo) params.set('dateTo', filters.dateTo);
    const qs = params.toString();
    return this.request<Trade[]>(qs ? `${API_ENDPOINTS.trades}?${qs}` : API_ENDPOINTS.trades);
  }

  getTransactions(accountMode: AccountMode): Promise<Transaction[]> {
    return this.request<Transaction[]>(API_ENDPOINTS.transactions(accountMode));
  }

  getAnalytics(
    accountMode: AccountMode,
    range: '7D' | '30D' | '90D' | 'ALL'
  ): Promise<AnalyticsSnapshot> {
    return this.request<AnalyticsSnapshot>(API_ENDPOINTS.analytics(accountMode, range));
  }

  getSettings(): Promise<BackendTradingSettings> {
    return this.request<BackendTradingSettings>(API_ENDPOINTS.settings);
  }

  getAutoTradeStatus(): Promise<AutoTradeStatus> {
    return this.request<AutoTradeStatus>(API_ENDPOINTS.autoTradeStatus);
  }

  enableAutoTrade(config: AutoTradeConfig): Promise<AutoTradeActionResponse> {
    return this.request<AutoTradeActionResponse>(API_ENDPOINTS.autoTradeEnable, {
      method: 'POST',
      body: config,
    });
  }

  disableAutoTrade(): Promise<AutoTradeActionResponse> {
    return this.request<AutoTradeActionResponse>(API_ENDPOINTS.autoTradeDisable, {
      method: 'POST',
    });
  }

  startFullReplay(): Promise<ReplaySession> {
    return this.request<ReplaySession>(API_ENDPOINTS.replayStart, { method: 'POST' });
  }

  getCurrentReplay(): Promise<ReplaySession | null> {
    return this.request<ReplaySession | null>(API_ENDPOINTS.replayCurrent);
  }

  getReplayHistory(): Promise<ReplayHistoryItem[]> {
    return this.request<ReplayHistoryItem[]>(API_ENDPOINTS.replayHistory);
  }

  getReplayDetail(sessionId: string): Promise<ReplaySession> {
    return this.request<ReplaySession>(API_ENDPOINTS.replayDetail(sessionId));
  }

  getReplayReport(sessionId: string): Promise<ReplayReport> {
    return this.request<ReplayReport>(API_ENDPOINTS.replayReport(sessionId));
  }
}

/**
 * Explicit disconnected provider used when VITE_API_BASE_URL is empty.
 * Never fabricates live market data or pretends the backend is healthy.
 */
export class DisconnectedApiProvider implements TradingApiProvider {
  public readonly mode = 'disconnected' as const;
  public readonly label = 'Disconnected';

  async getSystemHealth(): Promise<SystemHealth> {
    return {
      overall: 'DISCONNECTED',
      apiStatus: 'DISCONNECTED',
      databaseStatus: 'UNKNOWN',
      angelOneStatus: 'UNKNOWN',
      websocketStatus: 'DISCONNECTED',
      marketDataFreshness: 'UNAVAILABLE',
      tradingEngineStatus: 'UNKNOWN',
      schedulerStatus: 'UNKNOWN',
      replayEngineStatus: 'UNKNOWN',
      schedulerIntervalSeconds: 7,
      lastSchedulerRunAt: null,
      lastDataSyncAt: null,
      latestError: 'Backend API is not configured. Set VITE_API_BASE_URL to connect.',
      latestWarning: null,
      version: null,
      buildId: null,
      components: [
        {
          id: 'api',
          name: 'Backend API',
          status: 'DISCONNECTED',
          detail: 'Waiting for VITE_API_BASE_URL configuration',
          lastCheckedAt: null,
        },
        {
          id: 'db',
          name: 'Database',
          status: 'UNKNOWN',
          detail: 'Not checked — backend disconnected',
          lastCheckedAt: null,
        },
        {
          id: 'angel-one',
          name: 'Angel One SmartAPI',
          status: 'UNKNOWN',
          detail: 'Managed exclusively by the backend',
          lastCheckedAt: null,
        },
        {
          id: 'ws',
          name: 'WebSocket Feed',
          status: 'DISCONNECTED',
          detail: 'Not connected',
          lastCheckedAt: null,
        },
        {
          id: 'engine',
          name: 'Trading Engine (ApexPulse V13)',
          status: 'UNKNOWN',
          detail: 'Runs server-side only',
          lastCheckedAt: null,
        },
        {
          id: 'scheduler',
          name: 'Scheduler (7s interval)',
          status: 'UNKNOWN',
          detail: 'Backend scheduler status unavailable',
          lastCheckedAt: null,
        },
        {
          id: 'replay',
          name: 'Replay Engine',
          status: 'UNKNOWN',
          detail: 'Backend replay status unavailable',
          lastCheckedAt: null,
        },
      ],
      checkedAt: new Date().toISOString(),
    };
  }

  async getDashboard(): Promise<DashboardSnapshot> {
    throw createBackendUnavailableError('GET /api/v1/dashboard');
  }
  async getAccountSummary(): Promise<AccountSummary> {
    throw createBackendUnavailableError('GET /api/v1/account/summary');
  }
  async getMarkets(): Promise<MarketSnapshot[]> {
    throw createBackendUnavailableError('GET /api/v1/markets');
  }
  async getMarketCandles(): Promise<MarketCandlesResponse> {
    throw createBackendUnavailableError('GET /api/v1/markets/{market}/candles');
  }
  async getSignals(): Promise<Signal[]> {
    throw createBackendUnavailableError('GET /api/v1/signals');
  }
  async getOpenPosition(): Promise<Position | null> {
    throw createBackendUnavailableError('GET /api/v1/positions/open');
  }
  async getTrades(): Promise<Trade[]> {
    throw createBackendUnavailableError('GET /api/v1/trades');
  }
  async getTransactions(): Promise<Transaction[]> {
    throw createBackendUnavailableError('GET /api/v1/transactions');
  }
  async getAnalytics(): Promise<AnalyticsSnapshot> {
    throw createBackendUnavailableError('GET /api/v1/analytics');
  }
  async getSettings(): Promise<BackendTradingSettings> {
    return {
      startingVirtualCapital: '30000.00',
      reservedCapital: '5000.00',
      maxOpenPositions: 1,
      lotSizing: 'WHOLE_LOT',
      compoundingEnabled: true,
      forceCloseTimeIst: '15:20',
      replayScheduleIst: '18:00',
      schedulerIntervalSeconds: 7,
      marketPriorityOrder: ['NIFTY', 'SENSEX', 'BANKNIFTY', 'BANKEX'],
      timezone: 'Asia/Kolkata',
      realTradingEnabled: false,
      dailyLossLimitConfigured: false,
      maxTradesPerDayConfigured: false,
      strategyName: 'ApexPulse V13 (1m)',
      marketDataProvider: 'Angel One SmartAPI',
      providerConnectionState: 'DISCONNECTED',
      lastDataUpdateAt: null,
      dataFreshness: 'UNAVAILABLE',
      dataErrors: ['Backend not connected'],
      historicalDataAvailable: null,
    };
  }
  async getAutoTradeStatus(): Promise<AutoTradeStatus> {
    return {
      enabled: false,
      state: 'OFF',
      policy: null,
      activeMarket: null,
      configuredMarkets: [],
      nextEligibleSession: null,
      hasOpenPosition: false,
      priorityOrder: ['NIFTY', 'SENSEX', 'BANKNIFTY', 'BANKEX'],
      statusMessage: 'Backend disconnected. Connect backend to arm or enable Auto Trade.',
      updatedAt: null,
    };
  }
  async enableAutoTrade(_config: AutoTradeConfig): Promise<AutoTradeActionResponse> {
    throw createBackendUnavailableError('POST /api/v1/auto-trade/enable');
  }
  async disableAutoTrade(): Promise<AutoTradeActionResponse> {
    throw createBackendUnavailableError('POST /api/v1/auto-trade/disable');
  }
  async startFullReplay(): Promise<ReplaySession> {
    throw createBackendUnavailableError('POST /api/v1/replay/start');
  }
  async getCurrentReplay(): Promise<ReplaySession | null> {
    throw createBackendUnavailableError('GET /api/v1/replay/current');
  }
  async getReplayHistory(): Promise<ReplayHistoryItem[]> {
    throw createBackendUnavailableError('GET /api/v1/replay/history');
  }
  async getReplayDetail(): Promise<ReplaySession> {
    throw createBackendUnavailableError('GET /api/v1/replay/{sessionId}');
  }
  async getReplayReport(): Promise<ReplayReport> {
    throw createBackendUnavailableError('GET /api/v1/replay/{sessionId}/report');
  }
}
