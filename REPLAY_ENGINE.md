# AI Trader V2 — Full Replay Engine (`REPLAY_ENGINE.md`)

- Implemented in `backend/app/replay/engine.py`.
- Single consolidated workflow (`POST /api/v1/replay/start` or `/api/v1/replay/full`) covering **NIFTY, SENSEX, BANKNIFTY, and BANKEX** for the latest completed exchange trading day (calendar-aware; skips weekends & holidays).
- Uses the **exact same `ApexPulseAdapter`** as Live Paper (with warmup bars strictly before session open — zero lookahead).
- Uses a completely isolated **`REPLAY` broker account** — never modifies `LIVE_PAPER`.
- **Zero synthetic option prices.** Missing underlying data yields `BLOCKED`; missing option-contract data yields `INCOMPLETE`. Overall status is `COMPLETED` ONLY when all 4 markets pass verification.
- Modeled fills use actual option candles with configurable conservative slippage (`REPLAY_SLIPPAGE_BPS=10`), recorded explicitly in `executionAssumptions`.
- Latest 15 replay sessions retained in accessible history.
