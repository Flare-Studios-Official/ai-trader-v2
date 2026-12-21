import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react';
import { BackendApiClient, DisconnectedApiProvider } from '../lib/api/client';
import { getApiEnvConfig, type DataSourceMode } from '../lib/api/config';
import type { TradingApiProvider } from '../lib/api/provider';
import { DemoPreviewProvider } from '../mock/demoProvider';
import type { AccountMode } from '../types/api';

interface AppContextValue {
  accountMode: AccountMode;
  setAccountMode: (mode: AccountMode) => void;
  dataSourceMode: DataSourceMode;
  isBackendConfigured: boolean;
  apiBaseUrl: string;
  setPreviewDemoEnabled: (enabled: boolean) => void;
  provider: TradingApiProvider;
  preferredDashboardView: 'overview' | 'compact';
  setPreferredDashboardView: (view: 'overview' | 'compact') => void;
}

const PREVIEW_STORAGE_KEY = 'ai-trader-v2-preview-demo';
const DASHBOARD_VIEW_KEY = 'ai-trader-v2-dashboard-view';

const AppContext = createContext<AppContextValue | null>(null);

export function AppModeProvider({ children }: { children: ReactNode }) {
  const envConfig = useMemo(() => getApiEnvConfig(), []);
  const [accountMode, setAccountMode] = useState<AccountMode>('LIVE_PAPER');

  const [previewEnabled, setPreviewEnabled] = useState<boolean>(() => {
    if (envConfig.isBackendConfigured) return false;
    if (envConfig.configuredDataMode === 'demo') return true;
    try {
      return window.localStorage.getItem(PREVIEW_STORAGE_KEY) === 'true';
    } catch {
      return false;
    }
  });

  const [preferredDashboardView, setPreferredDashboardViewState] = useState<'overview' | 'compact'>(() => {
    try {
      return window.localStorage.getItem(DASHBOARD_VIEW_KEY) === 'compact' ? 'compact' : 'overview';
    } catch {
      return 'overview';
    }
  });

  const dataSourceMode: DataSourceMode = envConfig.isBackendConfigured
    ? 'backend'
    : previewEnabled
      ? 'demo'
      : 'disconnected';

  const provider = useMemo<TradingApiProvider>(() => {
    if (dataSourceMode === 'backend') {
      return new BackendApiClient(envConfig.baseUrl);
    }
    if (dataSourceMode === 'demo') {
      return new DemoPreviewProvider();
    }
    return new DisconnectedApiProvider();
  }, [dataSourceMode, envConfig.baseUrl]);

  const setPreviewDemoEnabled = useCallback(
    (enabled: boolean) => {
      if (envConfig.isBackendConfigured) return;
      setPreviewEnabled(enabled);
      try {
        window.localStorage.setItem(PREVIEW_STORAGE_KEY, String(enabled));
      } catch {
        // ignore storage errors
      }
    },
    [envConfig.isBackendConfigured]
  );

  const setPreferredDashboardView = useCallback((view: 'overview' | 'compact') => {
    setPreferredDashboardViewState(view);
    try {
      window.localStorage.setItem(DASHBOARD_VIEW_KEY, view);
    } catch {
      // ignore storage errors
    }
  }, []);

  const value = useMemo<AppContextValue>(
    () => ({
      accountMode,
      setAccountMode,
      dataSourceMode,
      isBackendConfigured: envConfig.isBackendConfigured,
      apiBaseUrl: envConfig.baseUrl,
      setPreviewDemoEnabled,
      provider,
      preferredDashboardView,
      setPreferredDashboardView,
    }),
    [
      accountMode,
      dataSourceMode,
      envConfig.isBackendConfigured,
      envConfig.baseUrl,
      setPreviewDemoEnabled,
      provider,
      preferredDashboardView,
      setPreferredDashboardView,
    ]
  );

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

export function useAppMode(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useAppMode must be used inside AppModeProvider');
  return ctx;
}
