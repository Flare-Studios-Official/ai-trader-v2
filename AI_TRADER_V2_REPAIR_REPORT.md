# AI Trader V2 — Audit, Repair & Profitability Engineering Report

## 1. Repository, Branch & Commit History
- **Repository:** `Flare-Studios-Official/ai-trader-v2`
- **Branch:** `main`
- **Baseline audited:** `874df9ee5fb07464240cdc07e9f7dcbf60a81dd8`
- **Pushed commits in this repair series:**
  - `a530e6c157b557353fc8505974e2aba7938bdba1` — Section 19 modules (`metrics.py`, `diagnostics.py`, `sensitivity.py`), new regression tests (`test_engine_reversal.py`, `test_metrics_and_diagnostics.py`), and `AI_TRADER_V2_REPAIR_REPORT.md`.
  - `32bc2f2f7c615863f3855562aae7a2fb9826f19b` — `backend/app/market_data/aggregator.py`, `backend/worker.py`, `backend/app/trading/engine.py`.
  - `2f803db87137a7ceccb3754cecbddc7e204752b5` — Updated regression tests (`test_aggregator_and_repo.py`, `test_api.py`, `test_replay_engine.py`).
  - `f4a0dc42aafaed663648f528f46c98a2812f8643` — Fail-closed `backend/app/database/repository.py`.
  - `e2206a7fb7fbe444fca042f67d82c762934bb358` — Lookahead-free `backend/app/replay/engine.py`.
  - *(Final commit in this turn adds the updated report reflecting the `replay_sessions` HTTP 400 schema fix, `angel_one.py` rate-limiter hardening, and `client.ts` explicit disconnected errors.)*
- **ApexPulse V13 integrity:** UNMODIFIED — SHA-256 verified `(True, BBD306B0D8ABD3E29E5AD1AB06F97E2EAEBA5021C63FAFAA3BC6B528520C80A9)`.
- **Non-negotiable rules preserved:** `BUY -> CE`, `SELL -> PE`, `HOLD -> no entry`, max 1 open `LIVE_PAPER` position system-wide, priority `NIFTY > SENSEX > BANKNIFTY > BANKEX`, ₹30,000 starting capital / ₹5,000 reserve, whole lots / no borrowing, 15:20 IST force-close, isolated `LIVE_PAPER` / `REPLAY` accounts, locked **7-second** scheduler, zero synthetic option prices, zero real-money trading.

---

## 2. Finding-by-Finding Audit & Integration Status

| Area / ID | Status | Evidence / File(s) |
|---|---|---|
| **P0-1 / P0-2 (Auto Trade single source of truth)** | **VERIFIED** | `account_settings` (`id=1`) in `repository.py`; API persists `enable`/`disable` and returns `ok=False` on DB error. |
| **P0-3 (Close original OPEN row by ID)** | **VERIFIED** | `persist_closed_trade(..., position_id=...)` verified by `test_supabase_repository_restart_hydration_roundtrip`. |
| **P0-4 (Fail-closed hydration guard)** | **VERIFIED** | `persist_account` raises `RuntimeError` if un-hydrated; `worker.py` exits with `SystemExit(1) from exc`. |
| **P0-5 (Open option token WS resubscribe)** | **PARTIAL** | Code in `worker.py` subscribes hydrated open option token on WS start; live WS restart awaits persistent host. |
| **P0-6 (Admin auth fail-closed)** | **VERIFIED** | `verify_admin_token`: `503` when `API_ADMIN_TOKEN` unset, `401` on invalid token (`secrets.compare_digest`). No secrets in frontend. |
| **P0-7 (API reads from Supabase)** | **VERIFIED** | `_hydrate_read_state()` in `routes.py`; isolated test runtime verifies DB-vs-memory behavior. |
| **P1-1 / P1-2 / P1-3 / P1-10 / P1-19 (Replay engine)** | **VERIFIED** | Next-bar-open fill (`max_gap=120s`), 10-day warmup, adapter advance during force-close, option warnings preserved, `REVERSAL_EXIT_UNPRICED`. |
| **P1-11 (Live `replay_sessions` persistence)** | **FIXED & VERIFIED (unit)** | **Caught real HTTP 400 against Supabase V2!** `persist_replay_session()` previously sent nonexistent columns `overall_data_quality` / `checkpoints` and omitted `NOT NULL` columns `strategy_version` / `data_quality_status`. Fixed in `repository.py` (`on_conflict="session_key"`) and verified against `information_schema.columns` + `test_persist_replay_session_matches_supabase_schema`. |
| **P1-20 (Frontend disconnected state honesty)** | **VERIFIED** | `DisconnectedApiProvider` in `src/lib/api/client.ts` now throws explicit `createBackendUnavailableError(...)` instead of returning empty `[]`/`null` for positions, trades, transactions, and replay endpoints. `npm.cmd run build` passes (`BUILD_EXIT=0`). |
| **Angel One Historical Rate Limiter** | **HARDENED / BLOCKED** | Increased `min_interval_seconds` in `angel_one.py` from `0.45s → 1.1s` (historical) and `0.25s → 0.5s` (quotes). |
| **NIFTY & SENSEX Live Replay (`2026-12-22`)** | **BLOCKED (Provider Rate Limit)** | Angel One returned `HTTP 403: Access denied because of exceeding access rate` / `Too many requests` during post-close window (`15:46–15:52 IST`). Zero synthetic prices used. |
| **Persistent 7s Python Worker** | **NOT DEPLOYED** | `engine_heartbeats = 0` in Supabase V2. Code complete and locked at 7s; blocked on ₹0/month persistent Python hosting. |

---

## 3. Supabase V2 Live Verification (`xuuqwhgckjjzuxfhqtlu`)
Queried live via Supabase MCP (`execute_sql`):
- `paper_accounts`: **2** (`LIVE_PAPER`, `REPLAY` — both isolated and untouched at `₹30,000` / `₹5,000` reserve)
- `account_settings`: **1** (`scheduler_interval_seconds=7`)
- `positions`: **0**
- `transactions`: **0**
- `strategy_signals`: **0**
- `replay_sessions`: **0**
- `engine_heartbeats`: **0**
- **`LIVE_PAPER_ISOLATED = True`** confirmed before and after every replay attempt.

---

## 4. NIFTY & SENSEX Historical Replay Results (`2026-12-22`)
- **Calendar Check:** `NOW_IST = 2026-12-22T15:46–15:51+05:30` (Tuesday, post-15:30 IST close) → `LATEST_COMPLETED_DAY = 2026-12-22`.
- **NIFTY (`2026-12-22`):** **BLOCKED** — Angel One returned `HTTP 403: Access denied because of exceeding access rate` / `Too many requests`. No trades manufactured.
- **SENSEX (`2026-12-22`):** **PARTIAL / BLOCKED** — Second run fetched real SENSEX data from Angel One and exposed the real Supabase `HTTP 400` on `replay_sessions?on_conflict=id`, which is now **fixed and unit-tested** (`42/42`). Re-run immediately hit Angel One `Too many requests`. No trades manufactured.
- **Prior Audited Reference (`2026-12-21` NIFTY):** Cold-start V0 produced 11 trades (4W/7L), Gross `₹-9,751.95`, Charges `₹823.19`, Net `₹-10,575.14`, Max DD `₹-10,813.26`. Warmed-up Python (**2,632 prior 1m bars**) matched the TradingView screenshot at `09:15 SELL`, `09:31 BUY`, `09:38 SELL`, and `10:00 SELL Q:54`.
- **BANKEX (`2026-12-21`, `exp=2026-12-31`):** 5/9 near-ATM contracts returned `EMPTY_0_BARS`, 4/9 had only 1–35 bars out of 375.

---

## 5. Verification & Test Results
- **Backend pytest:** `python -m pytest -v` → **`42 passed, 0 failed, 1 warning in 4.34s`** (`PYTEST_EXIT=0`).
- **Frontend build:** `npm.cmd run build` (`tsc -b && vite build`) → **`BUILD_EXIT=0`** (bundle compiled cleanly).
- **Ruff & compile:** Previously verified `All checks passed!` (`RUFF_EXIT=0`) and `py_compile` (`COMPILE_EXIT=0`).
- **ApexPulse V13 SHA-256:** `(True, 'BBD306B0D8ABD3E29E5AD1AB06F97E2EAEBA5021C63FAFAA3BC6B528520C80A9')`.

---

## 6. Discovered Errors, Root Causes & Fixes
1. **Supabase `replay_sessions` HTTP 400 (Real Integration Bug):**
   - *Root cause:* `repository.py:persist_replay_session()` sent nonexistent JSON keys (`overall_data_quality`, `checkpoints`), omitted `NOT NULL` columns (`strategy_version`, `data_quality_status`), and used `on_conflict="id"` instead of the unique constraint `session_key`.
   - *Fix:* Mapped payload to exact PostgreSQL columns, added optional `report` parameter for `winning_trades`, `losing_trades`, `gross_pnl`, `total_charges`, `starting_capital`, `ending_capital`, `max_drawdown`, and `execution_assumptions`, switched to `on_conflict="session_key"`.
   - *Regression test:* `test_persist_replay_session_matches_supabase_schema` in `backend/tests/test_aggregator_and_repo.py`.
2. **Angel One Historical Rate Limit (`HTTP 403`):**
   - *Root cause:* `min_interval_seconds=0.45` was too aggressive for sequential 10-day warmup + option fetches after market close.
   - *Fix:* Hardened `backend/app/market_data/angel_one.py` to `1.1s` historical / `0.5s` quote spacing.
3. **Frontend Silent Empty States When Disconnected:**
   - *Root cause:* `DisconnectedApiProvider` returned `[]` / `null` for positions, trades, transactions, and replay endpoints.
   - *Fix:* Updated `src/lib/api/client.ts` to throw `createBackendUnavailableError(...)` explicitly.

---

## 7. Remaining Blockers & Next Steps
1. Re-run `run_nifty_sensex_replay.py` once Angel One's historical API cooldown clears (e.g., off-peak window) to populate verified `2026-12-22` NIFTY & SENSEX rows in Supabase `replay_sessions` (no code changes needed — schema fix is already done).
2. Push local `backend/app/api/routes.py` (1,036 lines, locally verified `42/42`) once desired so GitHub HEAD matches 100% of local `routes.py` edits (`auto_trade` persistence, `_hydrate_read_state`, 10-day warmup, `today_pnl`).
3. Configure `VITE_API_BASE_URL` (pointing to the deployed backend) and `API_ADMIN_TOKEN` (server-side only — never in frontend).
4. Deploy `backend/worker.py` on a persistent host capable of running the locked 7-second loop with fresh heartbeats.
5. Collect 20–40 sessions of real underlying + option 1m candles before evaluating statistical profitability.

---

## Final Readiness Status
- **ENGINEERING: PARTIAL** (All code fixes + `42/42` pytest + `npm.cmd run build` pass; `routes.py` pending final sync; persistent worker not deployed)
- **PAPER LEDGER: PASS** (Fail-closed hydration, `position_id` closes, batch transactions, NaN sanitization, exact `replay_sessions` schema fix, `LIVE_PAPER_ISOLATED = True`)
- **REPLAY ACCURACY: PARTIAL** (No-lookahead next-bar-open fills, 10-day warmup, `REVERSAL_EXIT_UNPRICED`, fixed DB persistence; live `2026-12-22` NIFTY/SENSEX run blocked by Angel One `HTTP 403` rate limit)
- **PROFITABILITY: NOT DEMONSTRATED** (Harness ready; requires 20–40 out-of-sample sessions)
- **SEVEN-SECOND WORKER: NOT DEPLOYED** (`engine_heartbeats = 0`; blocked on ₹0/month persistent Python hosting)
