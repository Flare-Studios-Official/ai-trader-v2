# AI Trader V2 — Operations (`OPERATIONS.md`)

## Quick Start (Local)
1. Configure secrets securely:
   ```bash
   python scripts/configure_secrets.py
   ```
2. Start FastAPI REST API:
   ```bash
   cd backend
   uvicorn main:app --host 0.0.0.0 --port 8000 --reload
   ```
3. Start persistent 7-second trading worker (separate terminal / container):
   ```bash
   cd backend
   python worker.py
   ```
4. Connect frontend by setting `VITE_API_BASE_URL=http://localhost:8000` in `.env.local`.

## Monitoring Checklist
- `GET /api/v1/health` — Verify `apiStatus`, `databaseStatus`, `angelOneStatus`, `websocketStatus`, `schedulerStatus`, and `lastSchedulerRunAt`.
- Confirm `schedulerIntervalSeconds` is always `7`.
- Confirm `latestWarning` clears only when a real worker heartbeat is fresh (< 21 seconds old).
