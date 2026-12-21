export type DataSourceMode = 'backend' | 'demo' | 'disconnected';

export interface ApiEnvConfig {
  baseUrl: string;
  wsUrl: string;
  configuredDataMode: 'disconnected' | 'demo';
  isBackendConfigured: boolean;
}

export function getApiEnvConfig(): ApiEnvConfig {
  const baseUrl = (import.meta.env.VITE_API_BASE_URL ?? '').trim().replace(/\/+$/, '');
  const wsUrl = (import.meta.env.VITE_WS_URL ?? '').trim().replace(/\/+$/, '');
  const rawMode = (import.meta.env.VITE_DATA_MODE ?? '').trim().toLowerCase();
  const configuredDataMode: 'disconnected' | 'demo' = rawMode === 'demo' ? 'demo' : 'disconnected';

  return {
    baseUrl,
    wsUrl,
    configuredDataMode,
    isBackendConfigured: baseUrl.length > 0,
  };
}
