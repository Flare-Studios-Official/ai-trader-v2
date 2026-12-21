# AI Trader V2 — Locked 7-Second Scheduler (`SCHEDULER.md`)

- **Locked Interval:** Exactly **7 seconds** (replaces legacy 5-second interval). Enforced in code (`SevenSecondScheduler` raises `ValueError` for any interval ≠ 7) and database (`CHECK (scheduler_interval_seconds = 7)`).
- **Clock:** Uses `time.monotonic()` to avoid wall-clock drift.
- **Safety:** Overlap prevention lock, missed-tick counter, error counter, conditional execution (skips heavy work when Auto Trade is OFF and no position is open), and heartbeat persistence to `engine_heartbeats`.

## Honest Free-Tier Hosting Feasibility
| Platform | Plan | Can run continuous 7s worker? | Role in V2 |
|---|---|---|---|
| **Vercel** | Hobby (Free) | **NO** (serverless functions freeze; Cron is 1×/day max on Hobby) | Hosts FastAPI REST API (`/api/v1/*`) at ₹0 |
| **Supabase** | Free (`xuuqwhgckjjzuxfhqtlu`) | **NO** (`pg_cron` minimum resolution is 60s; Edge Functions are stateless) | Hosts PostgreSQL 17 DB, RLS, heartbeats at ₹0 |
| **Persistent Container** | Docker / VPS / Render worker | **YES** (runs `python backend/worker.py` continuously) | Required to run the true 7s scheduler + Angel One WebSocket 2.0 |

Until `backend/worker.py` is actively running and updating `engine_heartbeats`, `/api/v1/health` honestly reports `schedulerStatus: "STOPPED"` and `tradingEngineStatus: "DISCONNECTED"`.
