import type { AccountMode, MarketSymbol } from '../../types/api';

/**
 * Proposed REST API route paths for the AI Trader V2 backend (Claude).
 * These routes are NOT implemented in this frontend repository.
 */
export const API_ENDPOINTS = {
  health: '/api/v1/health',
  dashboard: (mode: AccountMode) => `/api/v1/dashboard?accountMode=${encodeURIComponent(mode)}`,
  accountSummary: (mode: AccountMode) =>
    `/api/v1/account/summary?accountMode=${encodeURIComponent(mode)}`,
  markets: '/api/v1/markets',
  marketCandles: (market: MarketSymbol, timeframe: string) =>
    `/api/v1/markets/${encodeURIComponent(market)}/candles?timeframe=${encodeURIComponent(timeframe)}`,
  signals: (market?: MarketSymbol) =>
    market ? `/api/v1/signals?market=${encodeURIComponent(market)}` : '/api/v1/signals',
  openPosition: (mode: AccountMode) =>
    `/api/v1/positions/open?accountMode=${encodeURIComponent(mode)}`,
  trades: '/api/v1/trades',
  transactions: (mode: AccountMode) =>
    `/api/v1/transactions?accountMode=${encodeURIComponent(mode)}`,
  analytics: (mode: AccountMode, range: string) =>
    `/api/v1/analytics?accountMode=${encodeURIComponent(mode)}&range=${encodeURIComponent(range)}`,
  settings: '/api/v1/settings',
  autoTradeStatus: '/api/v1/auto-trade/status',
  autoTradeEnable: '/api/v1/auto-trade/enable',
  autoTradeDisable: '/api/v1/auto-trade/disable',
  replayStart: '/api/v1/replay/start',
  replayCurrent: '/api/v1/replay/current',
  replayHistory: '/api/v1/replay/history',
  replayDetail: (sessionId: string) => `/api/v1/replay/${encodeURIComponent(sessionId)}`,
  replayReport: (sessionId: string) =>
    `/api/v1/replay/${encodeURIComponent(sessionId)}/report`,
} as const;
