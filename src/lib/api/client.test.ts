import { describe, expect, it } from 'vitest';
import { DisconnectedApiProvider } from './client';
import { DemoPreviewProvider } from '../../mock/demoProvider';
import { AUTO_TRADE_MENU_MARKET_ORDER, MARKET_PRIORITY_ORDER } from '../../types/api';

describe('API provider contract & safety guarantees', () => {
  it('enforces exact priority and Auto Trade menu market order', () => {
    expect(MARKET_PRIORITY_ORDER).toEqual(['NIFTY', 'SENSEX', 'BANKNIFTY', 'BANKEX']);
    expect(AUTO_TRADE_MENU_MARKET_ORDER).toEqual(['NIFTY', 'SENSEX', 'BANKEX', 'BANKNIFTY']);
  });

  it('DisconnectedApiProvider never reports healthy or fakes Auto Trade activation', async () => {
    const provider = new DisconnectedApiProvider();
    const health = await provider.getSystemHealth();
    expect(health.overall).toBe('DISCONNECTED');
    expect(health.schedulerIntervalSeconds).toBe(7);

    await expect(
      provider.enableAutoTrade({ policy: 'CHOOSE_BEST' })
    ).rejects.toThrow(/Backend API is not connected/i);

    await expect(provider.startFullReplay()).rejects.toThrow(/Backend API is not connected/i);
  });

  it('DemoPreviewProvider blocks fake Auto Trade and Replay execution', async () => {
    const provider = new DemoPreviewProvider();
    const settings = await provider.getSettings();
    expect(settings.realTradingEnabled).toBe(false);
    expect(settings.schedulerIntervalSeconds).toBe(7);
    expect(settings.maxOpenPositions).toBe(1);

    await expect(
      provider.enableAutoTrade({ policy: 'SINGLE_MARKET', selectedMarket: 'NIFTY' })
    ).rejects.toThrow(/does not simulate/i);

    await expect(provider.startFullReplay()).rejects.toThrow(/does not simulate/i);
  });
});
