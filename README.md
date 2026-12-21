# AI Trader V2 — Frontend

Sleek, responsive, API-ready React + TypeScript + Vite frontend for **AI Trader V2** (Indian index options paper-trading terminal for `NIFTY`, `SENSEX`, `BANKNIFTY`, and `BANKEX`).

> **Important:** This repository currently contains the **frontend only**. The backend (trading engine, ApexPulse V13 strategy, Angel One SmartAPI integration, paper broker, scheduler, and replay engine) is being developed separately by Claude against [`BACKEND_INTEGRATION_CONTRACT.md`](./BACKEND_INTEGRATION_CONTRACT.md). Real-money trading is permanently **DISABLED**.

## Tech Stack
- React 19 + TypeScript 5.8 + Vite 6
- Tailwind CSS v4 (Dark / Light / System themes with restrained Liquid Glass styling)
- React Router v7
- TradingView `lightweight-charts` v5 (interactive candlestick chart)
- Recharts (analytics visualizations)
- Lucide React icons
- Vitest (unit tests)

## Getting Started

1. **Install dependencies:**
   ```bash
   npm install
   ```
   *(On Windows PowerShell with restricted script execution policy, use `npm.cmd install`.)*

2. **Configure environment (optional for backend connection):**
   Copy `.env.example` to `.env.local`:
   ```env
   VITE_API_BASE_URL=
   VITE_WS_URL=
   VITE_DATA_MODE=disconnected
   ```
   - Leave `VITE_API_BASE_URL` blank to run in **Disconnected Mode** (no fabricated live data).
   - You can toggle **Preview Demo Data** inside the UI to inspect populated screens with clearly labeled `DEMO DATA · PREVIEW` payloads.
   - **Never** add Angel One API keys, PINs, TOTP secrets, or backend credentials to frontend env vars.

3. **Run development server:**
   ```bash
   npm run dev
   ```

4. **Type-check, lint, test, and build:**
   ```bash
   npm run typecheck
   npm run lint
   npm run test
   npm run build
   ```

## Documentation
- [`PROJECT_CONTEXT.md`](./PROJECT_CONTEXT.md) — Product scope & locked V2 requirements
- [`FRONTEND_DESIGN_SPEC.md`](./FRONTEND_DESIGN_SPEC.md) — Visual system, themes, responsiveness & Auto Trade UX
- [`BACKEND_INTEGRATION_CONTRACT.md`](./BACKEND_INTEGRATION_CONTRACT.md) — Proposed REST & WebSocket contract for Claude
- [`FRONTEND_COMPONENT_MAP.md`](./FRONTEND_COMPONENT_MAP.md) — Routes, pages, and component organization
