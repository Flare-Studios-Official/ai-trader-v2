import { useEffect, useState } from 'react';
import { CalendarClock, Check, ChevronRight, Sparkles, Target } from 'lucide-react';
import {
  AUTO_TRADE_MENU_MARKET_ORDER,
  MARKET_PRIORITY_ORDER,
  type AutoTradeConfig,
  type MarketSnapshot,
  type MarketSymbol,
} from '../../types/api';
import { cn } from '../../lib/utils';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import { Modal } from '../ui/Modal';

interface AutoTradeMenuProps {
  open: boolean;
  onClose: () => void;
  markets: MarketSnapshot[];
  submitting: boolean;
  errorMessage: string | null;
  onConfirmConfig: (config: AutoTradeConfig) => void;
}

/**
 * Exact 7-choice Auto Trade selection menu + second multi-select popup for Choice 7.
 *
 * Menu order matches specification strictly:
 * 1. NIFTY
 * 2. SENSEX
 * 3. BANKEX
 * 4. BANKNIFTY
 * 5. Choose the best
 * 6. Trade when market is open with auto select
 * 7. Trade when market open  -> opens second popup with NIFTY, SENSEX, BANKNIFTY, BANKEX
 */
export function AutoTradeMenu({
  open,
  onClose,
  markets,
  submitting,
  errorMessage,
  onConfirmConfig,
}: AutoTradeMenuProps) {
  const [showMarketPicker, setShowMarketPicker] = useState(false);
  const [pickedMarkets, setPickedMarkets] = useState<MarketSymbol[]>([]);

  useEffect(() => {
    if (!open) {
      setShowMarketPicker(false);
      setPickedMarkets([]);
    }
  }, [open]);

  const getMarketSnapshot = (symbol: MarketSymbol): MarketSnapshot | undefined =>
    markets.find((m) => m.market === symbol);

  const togglePickedMarket = (symbol: MarketSymbol) => {
    setPickedMarkets((prev) =>
      prev.includes(symbol) ? prev.filter((item) => item !== symbol) : [...prev, symbol]
    );
  };

  const handleCloseAll = () => {
    if (submitting) return;
    setShowMarketPicker(false);
    setPickedMarkets([]);
    onClose();
  };

  return (
    <>
      {/* Primary popup: EXACTLY 7 choices */}
      <Modal
        open={open && !showMarketPicker}
        onClose={handleCloseAll}
        title="Turn on Auto Trade"
        subtitle="Select how the backend should choose eligible markets. Market availability and ranking are determined solely by the backend."
        maxWidthClass="max-w-md"
        footer={
          <div className="flex w-full items-center justify-between gap-3">
            <span className="text-[11px] text-[var(--text-muted)]">
              Priority: {MARKET_PRIORITY_ORDER.join(' > ')}
            </span>
            <Button variant="ghost" size="sm" onClick={handleCloseAll} disabled={submitting}>
              Cancel
            </Button>
          </div>
        }
      >
        <div className="space-y-1.5" role="menu" aria-label="Auto Trade selection options">
          {/* Choices 1–4: NIFTY, SENSEX, BANKEX, BANKNIFTY */}
          {AUTO_TRADE_MENU_MARKET_ORDER.map((symbol) => {
            const snapshot = getMarketSnapshot(symbol);
            const sessionState = snapshot?.session.state ?? 'UNKNOWN';
            const isOpen = sessionState === 'OPEN';

            return (
              <button
                key={symbol}
                type="button"
                role="menuitem"
                disabled={submitting}
                onClick={() =>
                  onConfirmConfig({
                    policy: 'SINGLE_MARKET',
                    selectedMarket: symbol,
                    selectedMarkets: [symbol],
                  })
                }
                className="flex min-h-[52px] w-full cursor-pointer items-center justify-between gap-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-3.5 py-2.5 text-left transition hover:border-[var(--accent-border)] hover:bg-[var(--bg-hover)] disabled:cursor-not-allowed disabled:opacity-55"
              >
                <div className="flex items-center gap-3">
                  <Target className="h-4 w-4 shrink-0 text-[var(--accent)]" aria-hidden="true" />
                  <div>
                    <p className="text-sm font-medium text-[var(--text-primary)]">{symbol}</p>
                    <p className="text-[11px] text-[var(--text-secondary)]">
                      {isOpen
                        ? 'Eligible — backend confirms immediate trading'
                        : sessionState === 'UNKNOWN'
                          ? 'Availability pending backend check'
                          : `${sessionState} — unavailable for immediate trading`}
                    </p>
                  </div>
                </div>
                <Badge tone={isOpen ? 'positive' : 'neutral'}>{sessionState}</Badge>
              </button>
            );
          })}

          <div className="my-2 border-t border-[var(--border-subtle)]" />

          {/* Choice 5: Choose the best */}
          <button
            type="button"
            role="menuitem"
            disabled={submitting}
            onClick={() =>
              onConfirmConfig({
                policy: 'CHOOSE_BEST',
              })
            }
            className="flex min-h-[56px] w-full cursor-pointer items-center justify-between gap-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-3.5 py-2.5 text-left transition hover:border-[var(--accent-border)] hover:bg-[var(--bg-hover)] disabled:cursor-not-allowed disabled:opacity-55"
          >
            <div className="flex items-center gap-3">
              <Sparkles className="h-4 w-4 shrink-0 text-[var(--accent)]" aria-hidden="true" />
              <div>
                <p className="text-sm font-medium text-[var(--text-primary)]">Choose the best</p>
                <p className="text-[11px] text-[var(--text-secondary)]">
                  Automatic selection by backend among currently open markets
                </p>
              </div>
            </div>
            <Badge tone="accent">Auto</Badge>
          </button>

          {/* Choice 6: Trade when market is open with auto select */}
          <button
            type="button"
            role="menuitem"
            disabled={submitting}
            onClick={() =>
              onConfirmConfig({
                policy: 'AUTO_SELECT_ON_OPEN',
              })
            }
            className="flex min-h-[56px] w-full cursor-pointer items-center justify-between gap-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-3.5 py-2.5 text-left transition hover:border-[var(--accent-border)] hover:bg-[var(--bg-hover)] disabled:cursor-not-allowed disabled:opacity-55"
          >
            <div className="flex items-center gap-3">
              <CalendarClock className="h-4 w-4 shrink-0 text-[var(--accent)]" aria-hidden="true" />
              <div>
                <p className="text-sm font-medium text-[var(--text-primary)]">
                  Trade when market is open with auto select
                </p>
                <p className="text-[11px] text-[var(--text-secondary)]">
                  Arm for next valid session and auto-select on open
                </p>
              </div>
            </div>
            <Badge tone="warning">Scheduled</Badge>
          </button>

          {/* Choice 7: Trade when market open (opens second popup) */}
          <button
            type="button"
            role="menuitem"
            disabled={submitting}
            onClick={() => setShowMarketPicker(true)}
            className="flex min-h-[56px] w-full cursor-pointer items-center justify-between gap-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-3.5 py-2.5 text-left transition hover:border-[var(--accent-border)] hover:bg-[var(--bg-hover)] disabled:cursor-not-allowed disabled:opacity-55"
          >
            <div className="flex items-center gap-3">
              <CalendarClock className="h-4 w-4 shrink-0 text-[var(--accent)]" aria-hidden="true" />
              <div>
                <p className="text-sm font-medium text-[var(--text-primary)]">
                  Trade when market open
                </p>
                <p className="text-[11px] text-[var(--text-secondary)]">
                  Pick one or more specific markets to trade when they open
                </p>
              </div>
            </div>
            <ChevronRight className="h-4 w-4 shrink-0 text-[var(--text-muted)]" aria-hidden="true" />
          </button>
        </div>

        {errorMessage && (
          <div
            role="alert"
            className="mt-3 rounded-xl border border-[var(--negative-border)] bg-[var(--negative-soft)] px-3 py-2.5 text-xs text-[var(--text-primary)]"
          >
            {errorMessage}
          </div>
        )}
      </Modal>

      {/* Second popup for Choice 7: Multi-select markets */}
      <Modal
        open={open && showMarketPicker}
        onClose={() => {
          if (!submitting) setShowMarketPicker(false);
        }}
        title="Trade when market open"
        subtitle="Select one or more markets. The backend will wait for the selected markets to open and will never add unselected markets."
        maxWidthClass="max-w-sm"
        footer={
          <>
            <Button
              variant="ghost"
              size="sm"
              disabled={submitting}
              onClick={() => setShowMarketPicker(false)}
            >
              Cancel
            </Button>
            <Button
              variant="primary"
              size="sm"
              loading={submitting}
              disabled={pickedMarkets.length === 0 || submitting}
              onClick={() =>
                onConfirmConfig({
                  policy: 'SELECTED_MARKETS_ON_OPEN',
                  selectedMarkets: pickedMarkets,
                })
              }
            >
              Confirm ({pickedMarkets.length})
            </Button>
          </>
        }
      >
        <div className="space-y-2" role="group" aria-label="Select markets for scheduled trading">
          {MARKET_PRIORITY_ORDER.map((symbol) => {
            const selected = pickedMarkets.includes(symbol);
            const snapshot = getMarketSnapshot(symbol);
            const state = snapshot?.session.state ?? 'UNKNOWN';

            return (
              <button
                key={symbol}
                type="button"
                role="checkbox"
                aria-checked={selected}
                onClick={() => togglePickedMarket(symbol)}
                className={cn(
                  'flex min-h-[48px] w-full cursor-pointer items-center justify-between rounded-xl border px-3.5 py-2.5 text-left transition',
                  selected
                    ? 'border-[var(--accent-border)] bg-[var(--accent-soft)]'
                    : 'border-[var(--border-subtle)] bg-[var(--bg-subtle)] hover:bg-[var(--bg-hover)]'
                )}
              >
                <div className="flex items-center gap-3">
                  <span
                    className={cn(
                      'flex h-5 w-5 items-center justify-center rounded-md border transition',
                      selected
                        ? 'border-[var(--accent)] bg-[var(--accent)] text-white'
                        : 'border-[var(--border-strong)] bg-transparent'
                    )}
                    aria-hidden="true"
                  >
                    {selected && <Check className="h-3.5 w-3.5" />}
                  </span>
                  <div>
                    <p className="text-sm font-medium text-[var(--text-primary)]">{symbol}</p>
                    <p className="text-[11px] text-[var(--text-muted)]">
                      {snapshot?.exchange ?? (symbol === 'NIFTY' || symbol === 'BANKNIFTY' ? 'NSE' : 'BSE')}
                    </p>
                  </div>
                </div>
                <Badge tone={state === 'OPEN' ? 'positive' : 'neutral'}>{state}</Badge>
              </button>
            );
          })}
        </div>

        {errorMessage && (
          <div
            role="alert"
            className="mt-3 rounded-xl border border-[var(--negative-border)] bg-[var(--negative-soft)] px-3 py-2.5 text-xs text-[var(--text-primary)]"
          >
            {errorMessage}
          </div>
        )}
      </Modal>
    </>
  );
}
