# AI Trader V2 — Testing (`TESTING.md`)

## Backend Test Suites
- `pine-python/test_apexpulse.py` — 41 original internal self-consistency tests.
- `backend/tests/test_apexpulse_adapter.py` — Vendor SHA-256 integrity, zero extra filters, BUY→CE / SELL→PE, alternation, forming-bar rollback, restart state restore, 5m/15m reconstruction.
- `backend/tests/test_calendar.py` — Weekends, holidays, latest completed trading day, 15:20 IST force-close.
- `backend/tests/test_paper_broker.py` — ₹30k/₹5k reserve, whole lots, insufficient capital, compounding, Decimal charges, max 1 position, duplicate idempotency, LIVE_PAPER/REPLAY isolation.
- `backend/tests/test_auto_trade.py` — Exact 7-choice menu, multi-select never adds unselected markets, OFF preserves open position.
- `backend/tests/test_market_data_validator.py` — OHLC invariants, future bars, duplicates, ATM strike, contract resolver.
- `backend/tests/test_replay_engine.py` — Missing underlying → `BLOCKED`, missing option data → `INCOMPLETE`, verified real data → `COMPLETED`.
- `backend/tests/test_scheduler.py` — Locked 7s interval, overlap prevention, heartbeat persistence.
- `backend/tests/test_api.py` — FastAPI `/api/v1/*` contract tests.

Run:
```bash
cd backend
python -m pytest -v
```
