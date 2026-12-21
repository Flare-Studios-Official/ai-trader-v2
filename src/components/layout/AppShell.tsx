import { useState, type ReactNode } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import { cn } from '../../lib/utils';
import { NAV_ITEMS, SidebarContent } from './Sidebar';
import { TopHeader } from './TopHeader';

const ROUTE_TITLES: Record<string, string> = {
  '/': 'Dashboard',
  '/live-paper': 'Live Paper Trading',
  '/replay': 'Full Previous Day Replay',
  '/positions': 'Positions & Trades',
  '/analytics': 'Analytics',
  '/settings': 'Settings',
  '/health': 'System Health',
};

const MOBILE_TABS = NAV_ITEMS.slice(0, 5); // Home, Live, Replay, Trades, Analytics

export function AppShell({ children }: { children: ReactNode }) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const location = useLocation();
  const pageTitle = ROUTE_TITLES[location.pathname] ?? 'AI Trader V2';

  return (
    <div className="flex min-h-screen w-full">
      {/* Desktop persistent sidebar */}
      <aside className="surface-glass sticky top-0 hidden h-screen w-[248px] shrink-0 border-y-0 border-l-0 lg:block">
        <SidebarContent />
      </aside>

      {/* Tablet/Mobile slide-over drawer */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true" aria-label="Navigation menu">
          <div
            className="absolute inset-0 bg-black/60 backdrop-blur-xs"
            onClick={() => setMobileMenuOpen(false)}
            aria-hidden="true"
          />
          <aside className="surface-elevated relative z-10 h-full w-[272px] max-w-[82vw] border-y-0 border-l-0">
            <SidebarContent onNavigate={() => setMobileMenuOpen(false)} />
          </aside>
        </div>
      )}

      {/* Main area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <TopHeader pageTitle={pageTitle} onOpenMobileMenu={() => setMobileMenuOpen(true)} />

        <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 pt-5 pb-24 sm:px-6 lg:pb-8">
          {children}
        </main>
      </div>

      {/* Compact mobile bottom navigation (phones only) */}
      <nav
        aria-label="Quick navigation"
        className="surface-elevated pb-safe fixed right-0 bottom-0 left-0 z-30 border-x-0 border-b-0 md:hidden"
      >
        <div className="grid grid-cols-5 px-1 pt-1.5">
          {MOBILE_TABS.map(({ to, shortLabel, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                cn(
                  'flex min-h-[48px] flex-col items-center justify-center gap-0.5 rounded-xl px-1 text-[10px] font-medium transition-colors',
                  isActive ? 'text-[var(--accent)]' : 'text-[var(--text-muted)]'
                )
              }
            >
              <Icon className="h-4.5 w-4.5" aria-hidden="true" />
              <span>{shortLabel}</span>
            </NavLink>
          ))}
        </div>
      </nav>
    </div>
  );
}
