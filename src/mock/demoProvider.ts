import type {
  AccountMode,
  AccountSummary,
  ActivityEvent,
  AnalyticsSnapshot,
  AutoTradeActionResponse,
  AutoTradeConfig,
  AutoTradeStatus,
  BackendTradingSettings,
  Candle,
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
} from '../types/api';
import {
  createDemoActionBlockedError,
  type TradeFilters,
  type TradingApiProvider,
} from '../lib/api/provider';

/**
 * ISOLATED DEMO / PREVIEW DATA PROVIDER
 *
 * Used strictly for visually inspecting UI layouts before the backend is connected.
 * All screens displaying this data MUST render a persistent "DEMO DATA · PREVIEW" badge.
 *
 * IMPORTANT:
 * - Does NOT compute real trading signals or financial P&L.
 * - Does NOT simulate successful Auto Trade activation.
 * - Does NOT simulate genuine historical Replay execution.
 */

const BASE_TIME_ISO = '2026-12-18T09:45:00Z'; // 3:15 PM IST sample timestamp

const SAMPLE_LIVE_ACCOUNT: AccountSummary = {
  accountMode: 'LIVE_PAPER',
  currency: 'INR',
  startingCapital: '30000.00',
  currentBalance: '31485.40',
  availableCapital: '26485.40',
  reservedCapital: '5000.00',
  realizedPnl: '1485.40',
  unrealizedPnl: '0.00',
  todayPnl: '624.20',
  totalCharges: '198.60',
  winningTrades: 5,
  losingTrades: 2,
  totalTrades: 7,
  winRatePercent: '71.43',
  lotSizingMode: 'WHOLE_LOT',
  compoundingEnabled: true,
  realTradingEnabled: false,
  updatedAt: BASE_TIME_ISO,
};

const SAMPLE_REPLAY_ACCOUNT: AccountSummary = {
  accountMode: 'REPLAY',
  currency: 'INR',
  startingCapital: '30000.00',
  currentBalance: '30892.15',
  availableCapital: '25892.15',
  reservedCapital: '5000.00',
  realizedPnl: '892.15',
  unrealizedPnl: '0.00',
  todayPnl: '892.15',
  totalCharges: '142.35',
  winningTrades: 3,
  losingTrades: 1,
  totalTrades: 4,
  winRatePercent: '75.00',
  lotSizingMode: 'WHOLE_LOT',
  compoundingEnabled: true,
  realTradingEnabled: false,
  updatedAt: '2026-12-18T12:36:12Z',
};

const SAMPLE_SIGNALS: Record<MarketSymbol, Signal> = {
  NIFTY: {
    id: 'demo-sig-nifty',
    market: 'NIFTY',
    action: 'BUY',
    optionType: 'CE',
    signalTime: BASE_TIME_ISO,
    candleTime: '2026-12-18T09:44:00Z',
    strategyName: 'ApexPulse V13 (PREVIEW)',
    timeframe: '1m',
    validity: 'VALID',
    qualityLabel: 'Demo Preview',
    explanation:
      'Sample preview payload illustrating how backend-confirmed ApexPulse V13 BUY → CE metadata will appear.',
    metadata: { source: 'DEMO_PREVIEW', backendConfirmed: false },
  },
  SENSEX: {
    id: 'demo-sig-sensex',
    market: 'SENSEX',
    action: 'HOLD',
    optionType: null,
    signalTime: BASE_TIME_ISO,
    candleTime: '2026-12-18T09:44:00Z',
    strategyName: 'ApexPulse V13 (PREVIEW)',
    timeframe: '1m',
    validity: 'VALID',
    explanation: 'Sample HOLD signal preview. No directional entry requested.',
    metadata: { source: 'DEMO_PREVIEW', backendConfirmed: false },
  },
  BANKNIFTY: {
    id: 'demo-sig-banknifty',
    market: 'BANKNIFTY',
    action: 'SELL',
    optionType: 'PE',
    signalTime: BASE_TIME_ISO,
    candleTime: '2026-12-18T09:44:00Z',
    strategyName: 'ApexPulse V13 (PREVIEW)',
    timeframe: '1m',
    validity: 'VALID',
    qualityLabel: 'Demo Preview',
    explanation:
      'Sample preview payload illustrating how backend-confirmed ApexPulse V13 SELL → PE metadata will appear.',
    metadata: { source: 'DEMO_PREVIEW', backendConfirmed: false },
  },
  BANKEX: {
    id: 'demo-sig-bankex',
    market: 'BANKEX',
    action: 'HOLD',
    optionType: null,
    signalTime: BASE_TIME_ISO,
    candleTime: '2026-12-18T09:44:00Z',
    strategyName: 'ApexPulse V13 (PREVIEW)',
    timeframe: '1m',
    validity: 'PENDING',
    explanation: 'Sample preview waiting state.',
    metadata: { source: 'DEMO_PREVIEW', backendConfirmed: false },
  },
};

const SAMPLE_MARKETS: MarketSnapshot[] = [
  {
    market: 'NIFTY',
    exchange: 'NSE',
    lastPrice: '24812.35',
    absoluteChange: '142.80',
    percentChange: '0.58',
    session: {
      market: 'NIFTY',
      exchange: 'NSE',
      state: 'CLOSED',
      tradingDate: '2026-12-18',
      isHoliday: false,
      holidayName: null,
      openTime: '2026-12-18T03:45:00Z',
      closeTime: '2026-12-18T10:00:00Z',
      nextOpenTime: '2026-12-21T03:45:00Z',
      forceCloseTime: '2026-12-18T09:50:00Z',
      source: 'EXCHANGE_CALENDAR',
    },
    freshness: 'STALE',
    lastUpdatedAt: BASE_TIME_ISO,
    currentSignal: SAMPLE_SIGNALS.NIFTY,
    optionDirection: 'CE',
    dayHigh: '24865.10',
    dayLow: '24640.00',
    previousClose: '24669.55',
    atmStrike: 24800,
    notes: 'PREVIEW SAMPLE — Not live exchange data',
  },
  {
    market: 'SENSEX',
    exchange: 'BSE',
    lastPrice: '81642.10',
    absoluteChange: '318.45',
    percentChange: '0.39',
    session: {
      market: 'SENSEX',
      exchange: 'BSE',
      state: 'CLOSED',
      tradingDate: '2026-12-18',
      isHoliday: false,
      holidayName: null,
      openTime: '2026-12-18T03:45:00Z',
      closeTime: '2026-12-18T10:00:00Z',
      nextOpenTime: '2026-12-21T03:45:00Z',
      forceCloseTime: '2026-12-18T09:50:00Z',
      source: 'EXCHANGE_CALENDAR',
    },
    freshness: 'STALE',
    lastUpdatedAt: BASE_TIME_ISO,
    currentSignal: SAMPLE_SIGNALS.SENSEX,
    optionDirection: null,
    dayHigh: '81820.00',
    dayLow: '81210.50',
    previousClose: '81323.65',
    atmStrike: 81600,
    notes: 'PREVIEW SAMPLE — Not live exchange data',
  },
  {
    market: 'BANKNIFTY',
    exchange: 'NSE',
    lastPrice: '53118.60',
    absoluteChange: '-184.25',
    percentChange: '-0.35',
    session: {
      market: 'BANKNIFTY',
      exchange: 'NSE',
      state: 'CLOSED',
      tradingDate: '2026-12-18',
      isHoliday: false,
      holidayName: null,
      openTime: '2026-12-18T03:45:00Z',
      closeTime: '2026-12-18T10:00:00Z',
      nextOpenTime: '2026-12-21T03:45:00Z',
      forceCloseTime: '2026-12-18T09:50:00Z',
      source: 'EXCHANGE_CALENDAR',
    },
    freshness: 'STALE',
    lastUpdatedAt: BASE_TIME_ISO,
    currentSignal: SAMPLE_SIGNALS.BANKNIFTY,
    optionDirection: 'PE',
    dayHigh: '53490.00',
    dayLow: '53020.40',
    previousClose: '53302.85',
    atmStrike: 53100,
    notes: 'PREVIEW SAMPLE — Not live exchange data',
  },
  {
    market: 'BANKEX',
    exchange: 'BSE',
    lastPrice: '60422.80',
    absoluteChange: '-92.10',
    percentChange: '-0.15',
    session: {
      market: 'BANKEX',
      exchange: 'BSE',
      state: 'CLOSED',
      tradingDate: '2026-12-18',
      isHoliday: false,
      holidayName: null,
      openTime: '2026-12-18T03:45:00Z',
      closeTime: '2026-12-18T10:00:00Z',
      nextOpenTime: '2026-12-21T03:45:00Z',
      forceCloseTime: '2026-12-18T09:50:00Z',
      source: 'EXCHANGE_CALENDAR',
    },
    freshness: 'STALE',
    lastUpdatedAt: BASE_TIME_ISO,
    currentSignal: SAMPLE_SIGNALS.BANKEX,
    optionDirection: null,
    dayHigh: '60715.00',
    dayLow: '60310.25',
    previousClose: '60514.90',
    atmStrike: 60400,
    notes: 'PREVIEW SAMPLE — Not live exchange data',
  },
];

const SAMPLE_TRADES: Trade[] = [
  {
    id: 'demo-trd-101',
    accountMode: 'LIVE_PAPER',
    market: 'NIFTY',
    optionSymbol: 'NIFTY24DEC24800CE',
    optionType: 'CE',
    strikePrice: 24800,
    expiryDate: '2026-12-24',
    lots: 1,
    lotSize: 75,
    quantity: 75,
    entryTime: '2026-12-18T04:12:00Z',
    exitTime: '2026-12-18T04:46:00Z',
    entryPrice: '124.50',
    exitPrice: '138.20',
    grossPnl: '1027.50',
    charges: '58.30',
    netPnl: '969.20',
    result: 'WIN',
    status: 'COMPLETED',
    exitReason: 'Target / Strategy exit (preview)',
  },
  {
    id: 'demo-trd-102',
    accountMode: 'LIVE_PAPER',
    market: 'BANKNIFTY',
    optionSymbol: 'BANKNIFTY24DEC53200PE',
    optionType: 'PE',
    strikePrice: 53200,
    expiryDate: '2026-12-24',
    lots: 1,
    lotSize: 30,
    quantity: 30,
    entryTime: '2026-12-18T06:05:00Z',
    exitTime: '2026-12-18T06:34:00Z',
    entryPrice: '218.00',
    exitPrice: '208.40',
    grossPnl: '-288.00',
    charges: '57.00',
    netPnl: '-345.00',
    result: 'LOSS',
    status: 'COMPLETED',
    exitReason: 'Stop-loss triggered (preview)',
  },
  {
    id: 'demo-trd-103',
    accountMode: 'REPLAY',
    market: 'NIFTY',
    optionSymbol: 'NIFTY24DEC24750CE',
    optionType: 'CE',
    strikePrice: 24750,
    expiryDate: '2026-12-24',
    lots: 1,
    lotSize: 75,
    quantity: 75,
    entryTime: '2026-12-18T04:30:00Z',
    exitTime: '2026-12-18T05:10:00Z',
    entryPrice: '112.00',
    exitPrice: '125.80',
    grossPnl: '1035.00',
    charges: '56.80',
    netPnl: '978.20',
    result: 'WIN',
    status: 'COMPLETED',
    exitReason: 'Replay preview trade',
    replaySessionId: 'demo-replay-001',
  },
  {
    id: 'demo-trd-104',
    accountMode: 'REPLAY',
    market: 'SENSEX',
    optionSymbol: 'SENSEX24DEC81600PE',
    optionType: 'PE',
    strikePrice: 81600,
    expiryDate: '2026-12-24',
    lots: 1,
    lotSize: 20,
    quantity: 20,
    entryTime: '2026-12-18T07:15:00Z',
    exitTime: '2026-12-18T07:40:00Z',
    entryPrice: '310.00',
    exitPrice: '308.00',
    grossPnl: '-40.00',
    charges: '46.05',
    netPnl: '-86.05',
    result: 'LOSS',
    status: 'COMPLETED',
    exitReason: 'Replay preview trade',
    replaySessionId: 'demo-replay-001',
  },
];

const SAMPLE_TRANSACTIONS: Transaction[] = [
  {
    id: 'demo-txn-1',
    accountMode: 'LIVE_PAPER',
    timestamp: '2026-12-16T03:30:00Z',
    type: 'INITIAL_CAPITAL',
    description: 'Initial virtual paper capital (Preview)',
    amount: '30000.00',
    balanceAfter: '30000.00',
  },
  {
    id: 'demo-txn-2',
    accountMode: 'LIVE_PAPER',
    timestamp: '2026-12-18T04:46:00Z',
    type: 'TRADE_EXIT_PNL',
    description: 'Gross P&L — NIFTY24DEC24800CE (Preview)',
    market: 'NIFTY',
    tradeId: 'demo-trd-101',
    amount: '1027.50',
    balanceAfter: '31027.50',
  },
  {
    id: 'demo-txn-3',
    accountMode: 'LIVE_PAPER',
    timestamp: '2026-12-18T04:46:00Z',
    type: 'CHARGES',
    description: 'Paper brokerage & statutory charges (Preview)',
    market: 'NIFTY',
    tradeId: 'demo-trd-101',
    amount: '-58.30',
    balanceAfter: '30969.20',
  },
];

const SAMPLE_ACTIVITY: ActivityEvent[] = [
  {
    id: 'demo-act-1',
    timestamp: BASE_TIME_ISO,
    accountMode: 'LIVE_PAPER',
    category: 'CONNECTION_WARNING',
    severity: 'WARNING',
    title: 'Preview mode active — backend not connected',
    detail: 'All values on screen are static UI preview samples. Connect VITE_API_BASE_URL for live data.',
  },
  {
    id: 'demo-act-2',
    timestamp: '2026-12-18T09:44:00Z',
    accountMode: 'LIVE_PAPER',
    category: 'SIGNAL',
    severity: 'INFO',
    market: 'NIFTY',
    title: 'Sample BUY signal preview (CE)',
    detail: 'Demonstrates ApexPulse V13 signal display format.',
  },
  {
    id: 'demo-act-3',
    timestamp: '2026-12-18T06:34:00Z',
    accountMode: 'LIVE_PAPER',
    category: 'TRADE_COMPLETE',
    severity: 'WARNING',
    market: 'BANKNIFTY',
    title: 'Sample trade completed (Preview)',
    detail: 'BANKNIFTY24DEC53200PE closed · Net -₹345.00',
  },
  {
    id: 'demo-act-4',
    timestamp: '2026-12-18T12:36:12Z',
    accountMode: 'REPLAY',
    category: 'REPLAY',
    severity: 'INFO',
    title: 'Sample Replay record loaded (Preview)',
    detail: 'Preview shows how partial coverage warnings surface transparently.',
  },
];

function buildPreviewCandles(market: MarketSymbol, timeframe: Timeframe): Candle[] {
  const basePriceMap: Record<MarketSymbol, number> = {
    NIFTY: 24720,
    SENSEX: 81450,
    BANKNIFTY: 53280,
    BANKEX: 60540,
  };
  const stepSeconds = timeframe === '1m' ? 60 : timeframe === '5m' ? 300 : 900;
  const count = 60;
  const startEpoch = Math.floor(new Date('2026-12-18T04:00:00Z').getTime() / 1000);
  const base = basePriceMap[market];

  const candles: Candle[] = [];
  let prevClose = base;
  for (let i = 0; i < count; i += 1) {
    const time = startEpoch + i * stepSeconds;
    const wave = Math.sin(i * 0.35) * (base * 0.0008) + Math.cos(i * 0.14) * (base * 0.0005);
    const open = Number(prevClose.toFixed(2));
    const close = Number((open + wave).toFixed(2));
    const spread = base * 0.00045;
    const high = Number((Math.max(open, close) + spread).toFixed(2));
    const low = Number((Math.min(open, close) - spread * 0.9).toFixed(2));
    prevClose = close;
    candles.push({
      time,
      timestamp: new Date(time * 1000).toISOString(),
      open,
      high,
      low,
      close,
      volume: Math.round(12000 + Math.abs(Math.sin(i * 0.5)) * 18000),
    });
  }
  return candles;
}

const SAMPLE_REPLAY_SESSION: ReplaySession = {
  id: 'demo-replay-001',
  tradingDate: '2026-12-18',
  state: 'INCOMPLETE',
  progressPercent: 100,
  startedAt: '2026-12-18T12:30:00Z',
  completedAt: '2026-12-18T12:36:12Z',
  scheduledForIst: '18:00',
  overallDataQuality: {
    status: 'PARTIAL_COVERAGE',
    underlyingDataVerified: true,
    optionDataVerified: false,
    coveragePercent: '74.50',
    missingContracts: ['BANKEX24DEC60400CE (preview example)'],
    warnings: [
      'DEMO PREVIEW: This is NOT a genuine historical replay.',
      'Illustrates how missing option-contract data marks a replay INCOMPLETE rather than COMPLETED.',
    ],
    providerErrors: [],
  },
  markets: [
    {
      market: 'NIFTY',
      state: 'COMPLETED',
      progressPercent: 100,
      candlesProcessed: 375,
      candlesExpected: 375,
      tradesCount: 1,
      dataQuality: {
        status: 'VERIFIED_ACTUAL',
        underlyingDataVerified: true,
        optionDataVerified: true,
        coveragePercent: '100.00',
        missingContracts: [],
        warnings: [],
        providerErrors: [],
      },
      message: 'Preview — 375/375 1m candles',
      updatedAt: '2026-12-18T12:32:00Z',
    },
    {
      market: 'SENSEX',
      state: 'COMPLETED',
      progressPercent: 100,
      candlesProcessed: 375,
      candlesExpected: 375,
      tradesCount: 1,
      dataQuality: {
        status: 'VERIFIED_ACTUAL',
        underlyingDataVerified: true,
        optionDataVerified: true,
        coveragePercent: '100.00',
        missingContracts: [],
        warnings: [],
        providerErrors: [],
      },
      message: 'Preview — 375/375 1m candles',
      updatedAt: '2026-12-18T12:33:15Z',
    },
    {
      market: 'BANKNIFTY',
      state: 'COMPLETED',
      progressPercent: 100,
      candlesProcessed: 375,
      candlesExpected: 375,
      tradesCount: 0,
      dataQuality: {
        status: 'INDEX_ONLY',
        underlyingDataVerified: true,
        optionDataVerified: false,
        coveragePercent: '98.00',
        missingContracts: [],
        warnings: ['Preview warning: option chain snapshot incomplete for one strike'],
        providerErrors: [],
      },
      message: 'Preview — index verified',
      updatedAt: '2026-12-18T12:34:40Z',
    },
    {
      market: 'BANKEX',
      state: 'INCOMPLETE',
      progressPercent: 100,
      candlesProcessed: 260,
      candlesExpected: 375,
      tradesCount: 0,
      dataQuality: {
        status: 'MISSING_OPTION_DATA',
        underlyingDataVerified: true,
        optionDataVerified: false,
        coveragePercent: '0.00',
        missingContracts: ['BANKEX24DEC60400CE'],
        warnings: ['Synthetic option prices are forbidden; market marked incomplete.'],
        providerErrors: [],
      },
      message: 'Missing option-contract data (preview)',
      updatedAt: '2026-12-18T12:36:12Z',
    },
  ],
  totalTrades: 2,
  netPnl: '892.15',
  errors: [],
  warnings: ['DEMO PREVIEW ONLY — connect backend for verified exchange replay.'],
};

const SAMPLE_REPLAY_REPORT: ReplayReport = {
  sessionId: 'demo-replay-001',
  tradingDate: '2026-12-18',
  state: 'INCOMPLETE',
  overallResultLabel: 'Incomplete — Preview Data Only',
  startingCapital: '30000.00',
  endingCapital: '30892.15',
  totalTrades: 2,
  winningTrades: 1,
  losingTrades: 1,
  winRatePercent: '50.00',
  grossPnl: '995.00',
  totalCharges: '102.85',
  netPnl: '892.15',
  maxDrawdown: '-185.00',
  dataQuality: SAMPLE_REPLAY_SESSION.overallDataQuality,
  marketResults: [
    {
      market: 'NIFTY',
      trades: 1,
      winningTrades: 1,
      losingTrades: 0,
      winRatePercent: '100.00',
      grossPnl: '1035.00',
      charges: '56.80',
      netPnl: '978.20',
      dataQuality: SAMPLE_REPLAY_SESSION.markets[0].dataQuality,
    },
    {
      market: 'SENSEX',
      trades: 1,
      winningTrades: 0,
      losingTrades: 1,
      winRatePercent: '0.00',
      grossPnl: '-40.00',
      charges: '46.05',
      netPnl: '-86.05',
      dataQuality: SAMPLE_REPLAY_SESSION.markets[1].dataQuality,
    },
    {
      market: 'BANKNIFTY',
      trades: 0,
      winningTrades: 0,
      losingTrades: 0,
      winRatePercent: null,
      grossPnl: '0.00',
      charges: '0.00',
      netPnl: '0.00',
      dataQuality: SAMPLE_REPLAY_SESSION.markets[2].dataQuality,
    },
    {
      market: 'BANKEX',
      trades: 0,
      winningTrades: 0,
      losingTrades: 0,
      winRatePercent: null,
      grossPnl: '0.00',
      charges: '0.00',
      netPnl: '0.00',
      dataQuality: SAMPLE_REPLAY_SESSION.markets[3].dataQuality,
    },
  ],
  trades: SAMPLE_TRADES.filter((t) => t.accountMode === 'REPLAY'),
  executionAssumptions: [
    'DEMO PREVIEW: Real execution assumptions will be returned by the backend.',
    'Whole-lot sizing only; ₹5,000 capital reserve preserved.',
    'No synthetic option prices permitted for missing historical contracts.',
  ],
  generatedAt: '2026-12-18T12:36:12Z',
};

export class DemoPreviewProvider implements TradingApiProvider {
  public readonly mode = 'demo' as const;
  public readonly label = 'DEMO DATA · PREVIEW';

  async getSystemHealth(): Promise<SystemHealth> {
    return {
      overall: 'DISCONNECTED',
      apiStatus: 'DISCONNECTED',
      databaseStatus: 'UNKNOWN',
      angelOneStatus: 'UNKNOWN',
      websocketStatus: 'DISCONNECTED',
      marketDataFreshness: 'STALE',
      tradingEngineStatus: 'UNKNOWN',
      schedulerStatus: 'UNKNOWN',
      replayEngineStatus: 'UNKNOWN',
      schedulerIntervalSeconds: 7,
      lastSchedulerRunAt: null,
      lastDataSyncAt: BASE_TIME_ISO,
      latestError: null,
      latestWarning: 'Viewing UI Preview with static demo data. Backend is NOT connected.',
      version: '2.0.0-frontend-preview',
      buildId: 'demo-preview',
      components: [
        {
          id: 'api',
          name: 'Backend API',
          status: 'DISCONNECTED',
          detail: 'Preview mode active — no real backend connected',
          lastCheckedAt: null,
        },
        {
          id: 'db',
          name: 'Database',
          status: 'UNKNOWN',
          detail: 'Awaiting backend implementation',
          lastCheckedAt: null,
        },
        {
          id: 'angel-one',
          name: 'Angel One SmartAPI',
          status: 'UNKNOWN',
          detail: 'Server-side only — never exposed to browser',
          lastCheckedAt: null,
        },
        {
          id: 'ws',
          name: 'WebSocket Feed',
          status: 'DISCONNECTED',
          detail: 'Not connected in preview mode',
          lastCheckedAt: null,
        },
        {
          id: 'engine',
          name: 'Trading Engine (ApexPulse V13)',
          status: 'UNKNOWN',
          detail: 'Server-side only',
          lastCheckedAt: null,
        },
        {
          id: 'scheduler',
          name: 'Scheduler (7s interval)',
          status: 'UNKNOWN',
          detail: 'Configured target: 7 seconds (backend-managed)',
          lastCheckedAt: null,
        },
        {
          id: 'replay',
          name: 'Replay Engine',
          status: 'UNKNOWN',
          detail: 'Backend-managed historical session engine',
          lastCheckedAt: null,
        },
      ],
      checkedAt: new Date().toISOString(),
    };
  }

  async getDashboard(accountMode: AccountMode): Promise<DashboardSnapshot> {
    const account = accountMode === 'REPLAY' ? SAMPLE_REPLAY_ACCOUNT : SAMPLE_LIVE_ACCOUNT;
    return {
      accountMode,
      account,
      markets: SAMPLE_MARKETS,
      openPosition: null,
      autoTrade: await this.getAutoTradeStatus(),
      recentActivity: SAMPLE_ACTIVITY,
      systemHealth: {
        overall: 'DISCONNECTED',
        apiStatus: 'DISCONNECTED',
        angelOneStatus: 'UNKNOWN',
        websocketStatus: 'DISCONNECTED',
        marketDataFreshness: 'STALE',
        lastDataSyncAt: BASE_TIME_ISO,
        schedulerIntervalSeconds: 7,
      },
      marketSessionSummary: {
        label: 'Preview Snapshot (Backend Disconnected)',
        state: 'CLOSED',
        source: 'EXCHANGE_CALENDAR',
      },
      fetchedAt: new Date().toISOString(),
    };
  }

  async getAccountSummary(accountMode: AccountMode): Promise<AccountSummary> {
    return accountMode === 'REPLAY' ? SAMPLE_REPLAY_ACCOUNT : SAMPLE_LIVE_ACCOUNT;
  }

  async getMarkets(): Promise<MarketSnapshot[]> {
    return SAMPLE_MARKETS;
  }

  async getMarketCandles(market: MarketSymbol, timeframe: Timeframe): Promise<MarketCandlesResponse> {
    const candles = buildPreviewCandles(market, timeframe);
    const sig = SAMPLE_SIGNALS[market];
    const markers =
      candles.length > 35
        ? [
            {
              id: 'm-1',
              timestamp: candles[18].timestamp,
              time: candles[18].time,
              kind: 'BUY_SIGNAL' as const,
              price: String(candles[18].low),
              label: sig.action === 'BUY' ? 'BUY (CE) Preview' : 'Sample Signal',
            },
            {
              id: 'm-2',
              timestamp: candles[34].timestamp,
              time: candles[34].time,
              kind: 'SELL_SIGNAL' as const,
              price: String(candles[34].high),
              label: 'SELL (PE) Preview',
            },
          ]
        : [];

    return {
      market,
      timeframe,
      source: 'UNAVAILABLE',
      baseInputTimeframe: '1m',
      candles,
      markers,
      overlays: [],
      lastUpdatedAt: BASE_TIME_ISO,
      message: 'DEMO PREVIEW candles for UI inspection only — not live exchange data.',
    };
  }

  async getSignals(market?: MarketSymbol): Promise<Signal[]> {
    const all = Object.values(SAMPLE_SIGNALS);
    return market ? all.filter((s) => s.market === market) : all;
  }

  async getOpenPosition(): Promise<Position | null> {
    return null;
  }

  async getTrades(filters?: TradeFilters): Promise<Trade[]> {
    return SAMPLE_TRADES.filter((trade) => {
      if (filters?.accountMode && filters.accountMode !== 'ALL' && trade.accountMode !== filters.accountMode) {
        return false;
      }
      if (filters?.market && filters.market !== 'ALL' && trade.market !== filters.market) {
        return false;
      }
      if (filters?.result && filters.result !== 'ALL' && trade.result !== filters.result) {
        return false;
      }
      if (filters?.status && filters.status !== 'ALL' && trade.status !== filters.status) {
        return false;
      }
      return true;
    });
  }

  async getTransactions(accountMode: AccountMode): Promise<Transaction[]> {
    return SAMPLE_TRANSACTIONS.filter((t) => t.accountMode === accountMode);
  }

  async getAnalytics(
    accountMode: AccountMode,
    range: '7D' | '30D' | '90D' | 'ALL'
  ): Promise<AnalyticsSnapshot> {
    if (accountMode === 'REPLAY') {
      return {
        accountMode: 'REPLAY',
        range,
        pnlOverTime: [
          { date: '16 Dec', netPnl: 310, cumulativePnl: 310 },
          { date: '17 Dec', netPnl: -120, cumulativePnl: 190 },
          { date: '18 Dec', netPnl: 892.15, cumulativePnl: 1082.15 },
        ],
        dailyPerformance: [
          { date: '16 Dec', netPnl: 310, trades: 2 },
          { date: '17 Dec', netPnl: -120, trades: 1 },
          { date: '18 Dec', netPnl: 892.15, trades: 2 },
        ],
        winLossDistribution: [
          { label: 'Wins', count: 3 },
          { label: 'Losses', count: 1 },
        ],
        marketPerformance: [
          { market: 'NIFTY', trades: 2, netPnl: 978.2, winRatePercent: 100 },
          { market: 'SENSEX', trades: 1, netPnl: -86.05, winRatePercent: 0 },
          { market: 'BANKNIFTY', trades: 0, netPnl: 0, winRatePercent: null },
          { market: 'BANKEX', trades: 0, netPnl: 0, winRatePercent: null },
        ],
        chargesOverTime: [
          { date: '16 Dec', charges: 54 },
          { date: '17 Dec', charges: 42 },
          { date: '18 Dec', charges: 102.85 },
        ],
        drawdownSeries: [
          { date: '16 Dec', drawdown: 0 },
          { date: '17 Dec', drawdown: -120 },
          { date: '18 Dec', drawdown: 0 },
        ],
        averageWin: '644.10',
        averageLoss: '-103.02',
        totalTrades: 4,
        updatedAt: BASE_TIME_ISO,
      };
    }

    return {
      accountMode: 'LIVE_PAPER',
      range,
      pnlOverTime: [
        { date: '14 Dec', netPnl: 420, cumulativePnl: 420 },
        { date: '15 Dec', netPnl: -180, cumulativePnl: 240 },
        { date: '16 Dec', netPnl: 621.2, cumulativePnl: 861.2 },
        { date: '17 Dec', netPnl: 0, cumulativePnl: 861.2 },
        { date: '18 Dec', netPnl: 624.2, cumulativePnl: 1485.4 },
      ],
      dailyPerformance: [
        { date: '14 Dec', netPnl: 420, trades: 2 },
        { date: '15 Dec', netPnl: -180, trades: 1 },
        { date: '16 Dec', netPnl: 621.2, trades: 2 },
        { date: '17 Dec', netPnl: 0, trades: 0 },
        { date: '18 Dec', netPnl: 624.2, trades: 2 },
      ],
      winLossDistribution: [
        { label: 'Wins', count: 5 },
        { label: 'Losses', count: 2 },
      ],
      marketPerformance: [
        { market: 'NIFTY', trades: 4, netPnl: 1520.4, winRatePercent: 75 },
        { market: 'SENSEX', trades: 1, netPnl: 310.0, winRatePercent: 100 },
        { market: 'BANKNIFTY', trades: 2, netPnl: -345.0, winRatePercent: 50 },
        { market: 'BANKEX', trades: 0, netPnl: 0, winRatePercent: null },
      ],
      chargesOverTime: [
        { date: '14 Dec', charges: 52 },
        { date: '15 Dec', charges: 31.3 },
        { date: '16 Dec', charges: 58 },
        { date: '18 Dec', charges: 57.3 },
      ],
      drawdownSeries: [
        { date: '14 Dec', drawdown: 0 },
        { date: '15 Dec', drawdown: -180 },
        { date: '16 Dec', drawdown: 0 },
        { date: '17 Dec', drawdown: 0 },
        { date: '18 Dec', drawdown: 0 },
      ],
      averageWin: '412.20',
      averageLoss: '-287.80',
      totalTrades: 7,
      updatedAt: BASE_TIME_ISO,
    };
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
      lastDataUpdateAt: BASE_TIME_ISO,
      dataFreshness: 'STALE',
      dataErrors: ['Preview mode active — backend is not connected'],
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
      nextEligibleSession: '2026-12-21T03:45:00Z',
      hasOpenPosition: false,
      priorityOrder: ['NIFTY', 'SENSEX', 'BANKNIFTY', 'BANKEX'],
      statusMessage:
        'Demo preview mode — Auto Trade cannot be activated without a connected backend.',
      updatedAt: BASE_TIME_ISO,
    };
  }

  async enableAutoTrade(_config: AutoTradeConfig): Promise<AutoTradeActionResponse> {
    throw createDemoActionBlockedError('Enable Auto Trade', 'POST /api/v1/auto-trade/enable');
  }

  async disableAutoTrade(): Promise<AutoTradeActionResponse> {
    throw createDemoActionBlockedError('Disable Auto Trade', 'POST /api/v1/auto-trade/disable');
  }

  async startFullReplay(): Promise<ReplaySession> {
    throw createDemoActionBlockedError('Run Full Replay', 'POST /api/v1/replay/start');
  }

  async getCurrentReplay(): Promise<ReplaySession | null> {
    return SAMPLE_REPLAY_SESSION;
  }

  async getReplayHistory(): Promise<ReplayHistoryItem[]> {
    return [
      {
        id: 'demo-replay-001',
        tradingDate: '2026-12-18',
        state: 'INCOMPLETE',
        totalTrades: 2,
        netPnl: '892.15',
        dataQualityStatus: 'PARTIAL_COVERAGE',
        completedAt: '2026-12-18T12:36:12Z',
      },
      {
        id: 'demo-replay-002',
        tradingDate: '2026-12-17',
        state: 'BLOCKED',
        totalTrades: 0,
        netPnl: null,
        dataQualityStatus: 'BLOCKED_MISSING_DATA',
        completedAt: '2026-12-17T12:31:05Z',
      },
    ];
  }

  async getReplayDetail(): Promise<ReplaySession> {
    return SAMPLE_REPLAY_SESSION;
  }

  async getReplayReport(): Promise<ReplayReport> {
    return SAMPLE_REPLAY_REPORT;
  }
}
