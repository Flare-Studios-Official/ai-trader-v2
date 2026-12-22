# AI Trader V2 — Audit, Repair & Profitability Engineering Report

## 1. Repository, Branch & Baseline Commit
- **Repository:** `Flare-Studios-Official/ai-trader-v2`
- **Branch:** `main`
- **Baseline commit audited:** `874df9ee5fb07464240cdc07e9f7dcbf60a81dd8`
- **ApexPulse V13 integrity:** UNMODIFIED — SHA-256 verified `(True, BBD306B0D8ABD3E29E5AD1AB06F97E2EAEBA5021C63FAFAA3BC6B528520C80A9)`.
- **Non-negotiable rules preserved:** `BUY -> CE`, `SELL -> PE`, `HOLD -> no entry`, max 1 open `LIVE_PAPER` position system-wide, priority `NIFTY > SENSEX > BANKNIFTY > BANKEX`, ₹30,000 starting capital / ₹5,000 reserve, whole lots / no borrowing, 15:20 IST force-close, isolated `LIVE_PAPER` / `REPLAY` accounts, locked **7-second** scheduler, zero synthetic option prices, zero real-money trading.

---

## 2. Finding-by-Finding Audit Status

| ID | Summary | Status (vs `874df9ee`) | Current File(s) & Action |
|---|---|---|---|
| **P0-1 / P0-2** | Auto Trade state split (`system_kv` vs `account_settings`) and API not persisting enable/disable | **FIXED** | `backend/app/database/repository.py` (`account_settings` id=1 sole source of truth), `backend/app/api/routes.py` (`auto_trade_enable`/`disable` persist & return `ok=False` on DB error), `backend/worker.py` (refreshes every tick). |
| **P0-3** | Closing a trade could leave stale `OPEN` row in `positions` | **FIXED** | `backend/app/database/repository.py` (`persist_closed_trade(..., position_id=...)` updates original row to `CLOSED`), `backend/worker.py` passes `prev_open_pos.id`. Verified in `test_supabase_repository_restart_hydration_roundtrip`. |
| **P0-4** | Un-hydrated broker could overwrite stored ₹30,000+ balances on DB read error | **FIXED** | `backend/app/database/repository.py` (`hydrate_broker` is fail-closed, `persist_account` raises `RuntimeError` if `not self._hydrated`), `backend/worker.py` exits with code 1 (`SystemExit(1) from exc`) on hydration failure. |
| **P0-5** | Open option token WS subscription after worker restart | **FIXED (code)** | `backend/worker.py` subscribes hydrated open position's option token on WS loop start. Runtime live WS verification awaits persistent worker host. |
| **P0-6** | Admin auth fail-closed & frontend admin token handling | **FIXED (backend)** | `backend/app/api/routes.py` (`verify_admin_token`: 503 if unset, 401 if invalid, `secrets.compare_digest`). No secrets embedded in frontend bundle. |
| **P0-7** | Serverless API read endpoints could return stale in-memory state instead of Supabase | **FIXED** | `backend/app/api/routes.py` (`_hydrate_read_state()` called on `dashboard`, `account_summary`, `open_position`, `trades`, `transactions`, `analytics`, `auto_trade_status`). |
| **P1-1** | Replay same-candle close lookahead fill | **FIXED** | `backend/app/replay/engine.py` (`fill_on_next_bar=True` default, `_next_actual_bar(opt_map, ts, max_gap=120)` uses next real minute's `open`, never jumps > 120s gaps). |
| **P1-2** | Replay missing prior-session warmup candles | **FIXED** | `backend/app/api/routes.py` (`_run_replay` fetches 10 calendar days of prior 1m index candles and feeds both pre-fetch adapter and `FullReplayEngine`). |
| **P1-3** | Force-close window returned early before advancing ApexPulse adapter | **FIXED** | `backend/app/trading/engine.py` & `backend/app/replay/engine.py` advance adapter on confirmed bars even at/after 15:20 IST. Verified in `test_engine_reversal.py`. |
| **P1-4** | Single market adapter exception could abort processing of remaining markets | **FIXED** | `backend/app/trading/engine.py` wraps each market's `process_bar` in `try/except` and logs `BAR_ERROR`. Verified in `test_engine_reversal.py`. |
| **P1-5** | Multiple confirmed bars arriving in one tick could overwrite earlier bars | **FIXED** | `backend/worker.py` queues `Dict[str, List[OHLCVBar]]` sorted chronologically. |
| **P1-6** | Auto Trade OFF skipped advancing ApexPulse adapter | **FIXED** | `backend/worker.py` sets `should_run_heavy_work=lambda: True` so strategy state stays continuous. |
| **P1-7** | Late ticks for an already-confirmed minute could corrupt bars | **FIXED** | `backend/app/market_data/aggregator.py` (`late_ticks_dropped` counter rejects `minute_epoch <= _last_confirmed_epoch[key]`). |
| **P1-8 / P1-9** | Token-only LTP collision across exchanges & stale option LTP | **FIXED** | `backend/app/market_data/aggregator.py` (`last_ltp_by_key` + `fresh_ltp_map(now, max_age_seconds)`), `LivePaperTradingEngine._lookup_ltp()`. |
| **P1-10** | Option validation warnings dropped in replay report | **FIXED** | `backend/app/replay/engine.py` appends `opt_report` warnings/errors to `all_warnings`. |
| **P1-11** | Completed replay session/trades not persisted to Supabase | **FIXED** | `backend/app/api/routes.py` (`_run_replay` calls `rt.repo.persist_replay_session(session)` and `persist_closed_trade()` for replay trades). |
| **P1-13** | `today_pnl` showed cumulative `realized_pnl` instead of today's IST P&L | **FIXED** | `backend/app/api/routes.py` (`_account_to_schema` sums only today's IST closed trades + `unrealized_pnl`). |
| **P1-14** | Signal decisions / skip reasons not durably persisted | **FIXED** | `backend/app/database/repository.py` (`persist_decision` writes to `audit_log`), called from `worker.py`. |
| **P1-15 / P1-16** | Single-row txn persistence & unpaginated DB reads | **FIXED** | `backend/app/database/repository.py` (`persist_transactions` batch upsert + `_select_all` pagination, newest-first then chronological reverse). |
| **P1-17** | Adapter state lost on worker restart | **FIXED** | `backend/app/database/repository.py` (`persist_adapter_state` / `hydrate_adapter_state` via `system_kv`), wired into `worker.py`. |
| **P1-18** | `NaN`/`Infinity` floats in signal metadata caused JSON serialization failures | **FIXED** | `backend/app/database/repository.py` (`_sanitize_json_value`). Verified in `test_supabase_repository_sanitizes_nan_in_signal_and_decision`. |
| **P1-19** | Reversal exit without real option candle not explicitly flagged | **FIXED** | `backend/app/replay/engine.py` (`REVERSAL_EXIT_UNPRICED:{symbol}`) & `backend/app/trading/engine.py` (`REVERSAL_EXIT_UNPRICED` event, keeps position open). |
| **P2-2** | Scrip master cache refreshed every tick | **FIXED** | `backend/worker.py` refreshes every 6h. |
| **Worker** | Always-on 7-second Python worker hosting on ₹0/month free plan | **BLOCKED / NOT DEPLOYED** | Vercel Hobby / Supabase Free cannot host a continuous 7s Python worker. Code is complete and ready in `backend/worker.py`. |

---

## 3. Confirmed Root Causes & Key Findings
1. **TradingView signal mismatch root cause (Warmup Parity Proof, `2026-12-21` NIFTY 1m):**
   - Cold-start Python (0 warmup) produced bogus `09:26 SELL` / `09:56 BUY` and missed `09:30 BUY` / `09:38 SELL` / `09:41 BUY`.
   - Warmed-up Python (**2,632 prior 1m bars**, `htf_mode=tv_historical`) matched the TradingView screenshot at `09:15 SELL`, `09:31 BUY`, `09:38 SELL`, and `10:00 SELL Q:54` (exact score match).
2. **`₹-10,575.14` NIFTY loss forensic audit (`2026-12-21`, cold-start V0):**
   - 11 trades (4W / 7L), Gross `₹-9,751.95`, Charges `₹823.19`, Net `₹-10,575.14`, Ending `₹19,424.86`, Max DD `₹-10,813.26`.
   - `T01` (`09:26→09:56`, `₹-6,919.57`) + `T02` (`09:56→10:00`, `₹-2,963.18`) caused **93.5%** of the loss due to cold-start false flips and 1-DTE weekly option chop.
3. **BANKEX historical option coverage (`2026-12-21`, `exp=2026-12-31`):**
   - 9 near-ATM contracts checked: 5 returned `EMPTY_0_BARS`, 4 had only 1–35 bars out of 375. Correctly marked incomplete — **zero synthetic prices used**.

---

## 4. Exact Files Changed / Added
- **Modified:**
  - `backend/app/api/routes.py` (P0-1, P0-2, P0-7, P1-2, P1-11, P1-13)
  - `backend/app/database/repository.py` (P0-2, P0-3, P0-4, P1-14, P1-15, P1-16, P1-17, P1-18)
  - `backend/app/market_data/aggregator.py` (P1-7, P1-8, P1-9)
  - `backend/app/replay/engine.py` (P1-1, P1-3, P1-10, P1-19, entry cut-off option)
  - `backend/app/trading/engine.py` (P1-3, P1-4, P1-8, P1-19, entry cut-off option)
  - `backend/worker.py` (P0-1, P0-2, P0-3, P0-4, P0-5, P1-5, P1-6, P1-8, P1-9, P1-14, P1-15, P1-17, P2-2, Ruff `B904`)
  - `backend/tests/test_aggregator_and_repo.py`
  - `backend/tests/test_api.py`
  - `backend/tests/test_replay_engine.py`
- **Added (Section 19 Profitability Foundations & Regression Tests):**
  - `backend/app/replay/metrics.py` (`PerformanceSummary`, `summarize`, `walk_forward_windows`)
  - `backend/app/replay/diagnostics.py` (`excursions` MAE/MFE)
  - `backend/scripts/sensitivity.py` (`SLIPPAGE_GRID_BPS`, `run_cost_grid`)
  - `backend/tests/test_engine_reversal.py`
  - `backend/tests/test_metrics_and_diagnostics.py`
  - `AI_TRADER_V2_REPAIR_REPORT.md`

---

## 5. Key Code Changes Summary
- **Fail-closed hydration:** `SupabaseRepository.persist_account()` now refuses writes before `hydrate_broker()` completes cleanly; `worker.py` exits non-zero on hydration failure rather than overwriting stored capital with ₹30,000 defaults.
- **No-lookahead replay execution:** `FullReplayEngine` defaults to `fill_on_next_bar=True` and uses `_next_actual_bar(opt_map, ts, max_gap=120)` strictly after the signal bar, refusing stale jumps > 120s.
- **Unpriced reversal safety:** Both live and replay engines explicitly log `REVERSAL_EXIT_UNPRICED` instead of inventing fills when no fresh/real option candle exists.
- **Single source of truth for Auto Trade:** Both API and worker read/write `account_settings` (`id=1`).
- **API/Worker consistency:** Read endpoints hydrate from Supabase when configured so serverless API responses reflect worker writes.

---

## 6. Verification & Real Test Results
Executed serially on Windows Python 3.12.10:
- `python -m pytest -v` → **`41 passed, 0 failed, 1 warning in 4.36s`** (`EXIT=0`).
  - `test_aggregator_and_repo.py`: 6 passed (late-tick guard, `fresh_ltp_map`, fail-closed un-hydrated guard, restart hydration + `position_id` close, NaN sanitization).
  - `test_apexpulse_adapter.py`: 7 passed.
  - `test_api.py`: 4 passed (isolated test runtime verifies real Supabase hydration guard too).
  - `test_auto_trade.py`: 1 passed.
  - `test_calendar.py`: 3 passed.
  - `test_engine_reversal.py`: 3 passed (exchange-keyed LTP lookup, `REVERSAL_EXIT_UNPRICED`, per-market `BAR_ERROR` isolation + force-close adapter advance).
  - `test_market_data_validator.py`: 2 passed.
  - `test_metrics_and_diagnostics.py`: 4 passed (`summarize`, `walk_forward_windows`, `excursions`, `run_cost_grid`).
  - `test_paper_broker.py`: 4 passed.
  - `test_replay_engine.py`: 5 passed (`_next_actual_bar` lookahead-free + gap limit, `entry_cutoff_seconds`).
  - `test_scheduler.py`: 2 passed.
- `python -m ruff check --select E,F,B --ignore E501,B008 app tests scripts main.py worker.py` → **`All checks passed!`** (`EXIT=0`).
- `python -m py_compile main.py worker.py ..\api\index.py ..\scripts\configure_secrets.py` → **`EXIT=0`**.
- `verify_vendor_integrity()` → **`(True, 'BBD306B0D8ABD3E29E5AD1AB06F97E2EAEBA5021C63FAFAA3BC6B528520C80A9')`**.

---

## 7. Remaining Blockers
1. **Persistent 7-second Python worker hosting (₹0/month constraint):** Neither Vercel Hobby nor Supabase Free supports an always-on 7-second Python worker. `backend/worker.py` must be deployed on a persistent host before Live Paper is considered operational.
2. **BANKEX historical option liquidity/data:** Angel One returned empty/severely sparse 1m candles for near-ATM BANKEX contracts on `2026-12-21`.
3. **Multi-session historical option dataset:** Only 1 audited session (`2026-12-21`) has been probed so far; statistical profitability evaluation requires ≥20–40 completed trading sessions across all four markets.
4. **Admin token configuration:** `API_ADMIN_TOKEN` must be configured in the server environment before unlocking state-changing endpoints (`503` fail-closed while unset).

---

## 8. Profitability Evaluation Status
- Measurement infrastructure is implemented and unit-tested:
  - Decimal-exact metrics & walk-forward windows: `backend/app/replay/metrics.py`
  - Long-option MAE/MFE diagnostics: `backend/app/replay/diagnostics.py`
  - Slippage cost-sensitivity grid (`0 / 10 / 25 / 50 bps`): `backend/scripts/sensitivity.py`
  - Optional `entry_cutoff_seconds` parameter (default `0`, untouched baseline) in both live and replay engines.
- **No profitability claim is made** from a single session (`2026-12-21`). Do not optimize parameters against one day.

---

## 9. Rejected Changes & Why
- **No RSI/MACD/ADX/AI vetoes added:** Strictly violates the requirement to follow ApexPulse V13 directly.
- **No synthetic/interpolated option prices:** Strictly forbidden; missing candles produce explicit `INCOMPLETE`/`BLOCKED` or `REVERSAL_EXIT_UNPRICED`.
- **No changes to `vendor/apexpulse.py` or `MANIFEST.json`:** Verified unmodified via SHA-256.
- **No paid cloud worker deployed:** Preserves ₹0/month constraint.

---

## 10. Next Recommended Engineering Steps
1. Collect 20–40 trading sessions of real underlying + near-ATM option 1m candles (starting with NIFTY, SENSEX, BANKNIFTY; document BANKEX gaps).
2. Run `scripts/sensitivity.py` across those sessions comparing `fill_on_next_bar=True` baseline vs `entry_cutoff_seconds` variants (`300`, `600`, `1800`) and inspect MAE/MFE distributions before proposing any stop-loss variant.
3. Configure `API_ADMIN_TOKEN` and deploy `backend/worker.py` on a persistent host capable of running the locked 7-second loop with verified fresh heartbeats.
4. Verify live WebSocket option-token subscription recovery after an intentional worker restart.

---

## Final Readiness Status
- **ENGINEERING: PARTIAL** (All code repairs & 41/41 tests pass; awaiting persistent worker deployment & live WS restart check)
- **PAPER LEDGER: PASS** (Fail-closed hydration, `position_id` close updates, batch transactions, NaN sanitization, and strict account isolation verified)
- **REPLAY ACCURACY: PARTIAL** (No-lookahead next-bar-open fills, 10-day warmup, and unpriced-reversal flags implemented; BANKEX option data remains sparse/missing on Angel One)
- **PROFITABILITY: NOT DEMONSTRATED** (Measurement & cost-sensitivity harness ready; requires multi-session out-of-sample option data)
- **SEVEN-SECOND WORKER: NOT DEPLOYED** (Code complete and locked at 7s; blocked on ₹0/month persistent Python hosting)
