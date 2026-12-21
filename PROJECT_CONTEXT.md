# AI Trader V2 — Project Context

## Purpose
AI Trader V2 is a personal, Indian-market, options-focused **paper-trading** platform built as a fresh repository (`Flare-Studios-Official/ai-trader-v2`), separate from the legacy MathHub.pro AI Trader.

## Division of Responsibility
- **Frontend (this repository / Antigravity):** UI/UX, responsive pages, charts, forms, state management, typed API contract, API client adapter, isolated Demo Preview mode, and integration documentation.
- **Backend (developed separately by Claude):** Trading engine, ApexPulse V13 (1m) execution, Angel One SmartAPI market data, candle reconstruction, paper broker, ledger, database, scheduler, full-session replay engine, risk controls, and exchange calendar.
- **Later Integration:** Connect Claude's backend via `VITE_API_BASE_URL` (and optional `VITE_WS_URL`) without redesigning the frontend.

## Locked V2 Product Requirements
1. **Markets supported:** `NIFTY`, `SENSEX`, `BANKNIFTY`, `BANKEX`.
2. **Simultaneous opportunity priority:** `NIFTY > SENSEX > BANKNIFTY > BANKEX` (enforced by backend).
3. **Trading modes (strictly separate accounts, positions, ledgers, and reports):**
   - **Live Paper Trading**
   - **Previous Trading Day Replay** (one consolidated full-session replay across all four markets)
4. **Paper trading only:** Real-money trading is permanently **DISABLED**. No real order controls or broker credentials in the frontend.
5. **Account initial design:**
   - Starting virtual capital: `₹30,000`
   - Reserved capital: `₹5,000`
   - Whole-lot sizing and compounding managed by backend
   - Maximum **1 open position system-wide**
6. **Session & execution rules:**
   - Force-close time: `3:20 PM IST` (no overnight positions)
   - Exchange-calendar-aware sessions and holidays (backend source of truth)
   - **Scheduler interval:** `7 seconds` (locked V2 requirement, replacing legacy 5 seconds; backend-managed only)
   - No arbitrary daily loss limit or max-trades-per-day cap added without explicit decision
7. **Strategy:** ApexPulse V13 1-minute strategy (backend only).
   - `BUY` → buy `CE` option
   - `SELL` → buy `PE` option
   - `HOLD` → no entry
8. **Auto Trade Menu:** Exact 7-choice menu + second multi-select popup for Choice 7 (`Trade when market open`).
9. **Replay Data Integrity:** Never fabricate synthetic option prices. Missing required historical option contracts must mark a replay `INCOMPLETE` or `BLOCKED`.
10. **Timezone:** Backend uses ISO 8601 UTC; frontend displays in `Asia/Kolkata (IST)`.
