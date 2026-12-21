# AI Trader V2 — Frontend Component Map

## Routes & Pages (`src/pages/`)
- `/` → `DashboardPage.tsx` — Top status strip, account summary (12 metrics), 4 market cards, active position (0/1 or 1/1), Auto Trade control, recent activity.
- `/live-paper` → `LivePaperPage.tsx` — Market selector, TradingView candlestick chart (`1m`/`5m`/`15m`), signal details panel, Auto Trade control, active position, recent live paper trades.
- `/replay` → `FullReplayPage.tsx` — Run Full Replay trigger, consolidated session progress with per-market breakdown & data-quality warnings, consolidated report, latest 15 session history.
- `/positions` → `PositionsTradesPage.tsx` — Tabs for Open Position, Trade History (with mode/market/result/status/date filters), and Ledger Events.
- `/analytics` → `AnalyticsPage.tsx` — Mode-separated Recharts suite (Cumulative Net P&L, Daily Performance, Market-Wise Performance, Win/Loss Distribution, Charges Over Time, Drawdown).
- `/settings` → `SettingsPage.tsx` — Theme, IST timezone display, dashboard density, read-only V2 backend config (7s scheduler, ₹30k/₹5k, 15:20 force close), provider status, safety notice.
- `/health` → `SystemHealthPage.tsx` — Subsystem status matrix (API, DB, Angel One, WebSocket, Trading Engine, 7s Scheduler, Replay Engine), diagnostics, alerts.

## Key Reusable Modules
- **Layout (`src/components/layout/`):** `AppShell`, `Sidebar`, `TopHeader`, `ThemeToggle`.
- **UI Primitives (`src/components/ui/`):** `Badge`, `Button`, `Card`, `EmptyState`, `ErrorState`, `Modal`, `Skeleton`, `StatusDot`, `Tabs`.
- **Dashboard (`src/components/dashboard/`):** `StatusStrip`, `AccountSummaryGrid`, `MarketOverviewCard`, `ActivePositionPanel`, `RecentActivityList`.
- **Charts (`src/components/charts/`):** `CandlestickChart` (`lightweight-charts` v5), `AnalyticsCharts` (`recharts`).
- **Trading (`src/components/trading/`):** `AutoTradeControl`, `AutoTradeMenu` (exact 7 choices + multi-select modal), `SignalDetailsPanel`.
- **Replay (`src/components/replay/`):** `ReplayProgressView`, `ReplayReportView`, `ReplayHistoryTable`.
- **Hooks / Context (`src/hooks/`):** `useTheme`, `useAppMode`, `useAsyncData`, `useToast`.
- **API Layer (`src/lib/api/`):** `config.ts`, `endpoints.ts`, `provider.ts`, `client.ts` (`BackendApiClient` & `DisconnectedApiProvider`).
- **Isolated Demo Provider (`src/mock/`):** `demoProvider.ts` (clearly labeled preview payloads; blocks fake Auto Trade & Replay execution).
- **Formatting (`src/lib/formatting/`):** `formatters.ts` (INR formatting, IST date/time conversion, decimal-safe display helpers).
- **Contract Types (`src/types/`):** `api.ts`.
