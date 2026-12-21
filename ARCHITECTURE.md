# AI Trader V2 — System Architecture

## Overview
AI Trader V2 separates concerns cleanly across four components:

1. **Frontend (React + TypeScript + Vite)** — Deployed on GitHub Pages (hash routing + relative base). Consumes `/api/v1/*` via `VITE_API_BASE_URL`.
2. **Backend REST API (Python FastAPI)** — Exposed via `backend/main.py` (local / Docker / Render) and `api/index.py` (Vercel Python Serverless Function). Handles queries, Auto Trade state, Replay triggers, health checks, and OpenAPI schema.
3. **Persistent Trading Worker (`backend/worker.py`)** — Portable Python worker running the **locked 7-second monotonic scheduler**, single managed Angel One WebSocket 2.0 connection, ApexPulse V13 Python brain, Live Paper execution, 15:20 IST force-close, and DB heartbeats.
4. **Database (Supabase PostgreSQL 17, project `xuuqwhgckjjzuxfhqtlu`)** — Authoritative storage for accounts, positions, ledger transactions, signals, candles, replay reports, heartbeats, and audit logs. RLS enabled on all 17 tables.

## Strict Separation Rules
- **Live Paper vs Replay:** Completely separate `paper_accounts` rows, positions, trades, and ledger transactions.
- **Strategy Authority:** Exact unmodified `backend/app/strategy/vendor/apexpulse.py` is the single source of BUY/SELL signals for both Live Paper and Replay.
- **No Real-Money Orders:** Permanently disabled in schema (`CHECK (real_trading_enabled = FALSE)`), config, API, and frontend.
