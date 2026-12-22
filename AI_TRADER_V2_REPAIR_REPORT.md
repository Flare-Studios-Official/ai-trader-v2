# AI Trader V2 — Audit, Repair, Integration & Replay Validation Report

## 1. Controlled GitHub Synchronization (`Flare-Studios-Official/ai-trader-v2`, branch `main`)
Every pending file was pushed in small sequential batches and verified **byte-for-byte** via `github-mcp-server:get_file_contents` against local disk:

| Batch | Commit SHA | Verified Files (Exact Byte Match) |
|---|---|---|
| Prior | `a530e6c157b557353fc8505974e2aba7938bdba1` | `metrics.py`, `diagnostics.py`, `sensitivity.py`, `test_engine_reversal.py`, `test_metrics_and_diagnostics.py`, initial report |
| Prior | `32bc2f2f7c615863f3855562aae7a2fb9826f19b` | `aggregator.py`, `worker.py`, `trading/engine.py` |
| Prior | `2f803db87137a7ceccb3754cecbddc7e204752b5` | `test_aggregator_and_repo.py` (v1), `test_api.py`, `test_replay_engine.py` |
| Prior | `f4a0dc42aafaed663648f528f46c98a2812f8643` | `repository.py` (v1) |
| Prior | `e2206a7fb7fbe444fca042f67d82c762934bb358` | `replay/engine.py` |
| **Batch C** | `7329c9700444838f1cda84b59edb4e1b6b53121e` | `.gitignore` (437 B), `.github/workflows/deploy-pages.yml` (1,275 B), `src/lib/api/client.ts` (13,439 B) — **VERIFIED** |
| **Batch B** | `2cd3641cb42ad078c64129d58547e31a52538a87` | `backend/app/database/repository.py` (21,007 B), `backend/tests/test_aggregator_and_repo.py` (12,387 B) — **VERIFIED** |
| **Batch A** | `8ccbccefe0e1339cef4bd302cc777ea60fb3b47e` | `backend/app/market_data/angel_one.py` (30,517 B), `backend/tests/test_angel_rate_limiter.py` (3,059 B) — **VERIFIED** |
| **Batch D** | `0b3e8a1ffe7009256a772ce9abe2bd818954f277` | `backend/app/api/routes.py` (46,366 B) — **VERIFIED** |

- **ApexPulse V13 integrity:** UNMODIFIED — SHA-256 `(True, BBD306B0D8ABD3E29E5AD1AB06F97E2EAEBA5021C63FAFAA3BC6B528520C80A9)`.
- **Secrets check:** Zero `.env` files, API keys, service-role keys, PINs, TOTP secrets, or admin tokens committed to GitHub or frontend code.

---

## 2. Website / Backend Disconnection — Exact Root Cause
**Status: BLOCKED (No V2 Backend Deployment URL Configured)**

1. **Vercel check (`list_projects`):** Only the **old** `ai-trader` project (`prj_d68VYjACunJ5ihMLPvnv3YB1hZ88`) exists — **`ai-trader-v2` has NOT been deployed to Vercel or Render yet.**
2. **GitHub Pages workflow (`.github/workflows/deploy-pages.yml`):** Previously built `dist/` without `VITE_API_BASE_URL` or `VITE_WS_URL`. **Fixed** to forward public GitHub Actions repository variables (`vars.VITE_API_BASE_URL`, `vars.VITE_WS_URL`).
3. **Local environment:** No root `.env.local` exists, so `import.meta.env.VITE_API_BASE_URL` is `""`, intentionally selecting `DisconnectedApiProvider` rather than faking a connection.
4. **Frontend honesty fix (`src/lib/api/client.ts`):** `DisconnectedApiProvider` now throws `createBackendUnavailableError(...)` on position, trade, transaction, and replay reads instead of silently returning `[]` / `null`.
5. **To connect the website once backend is deployed:**
   - Deploy the backend (`render.yaml` or Vercel Python project for `api/index.py`) with server-only env vars (`SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `ANGEL_*`, `API_ADMIN_TOKEN`, `CORS_ORIGINS=https://flare-studios-official.github.io,http://localhost:5173`).
   - Set GitHub repository variable `VITE_API_BASE_URL` (public HTTPS URL only — zero secrets!) and re-run `deploy-pages.yml`.

---

## 3. Angel One SmartAPI Rate Limiting — Findings & Upgrade
**Status: VERIFIED (Live Tested Against SmartAPI)**

Official documented per-account SmartAPI limits implemented in `AngelOneRateCoordinator` (`backend/app/market_data/angel_one.py`):
| Endpoint | Per Second | Per Minute | Per Hour |
|---|---|---|---|
| `loginByPassword` (`auth`) | 1 | 30 | 1,000 |
| `market/v1/quote` (bulk ≤50 tokens) | 10 | 500 | 5,000 |
| `historical/v1/getCandleData` (`historical`) | 3 | 120 (safe ceiling; docs 120–180) | 5,000 |

Upgrades implemented:
- Centralized sliding-window limiter enforcing 1s / 60s / 3600s caps across `auth`, `quote`, and `historical`.
- Shared cooldown gate (`_global_pause_until`) triggered on HTTP `403`/`429`/`AB1021` so concurrent callers cannot storm Angel One.
- Respects `Retry-After` headers when present; capped exponential backoff with jitter otherwise (max 3 attempts).
- In-flight single-flight deduplication (`_hist_inflight`) preventing duplicate concurrent requests.
- Disk + memory caching for completed historical windows (`backend/.cache/angel_one/hist/`, never caching forming candles) and `OpenAPIScripMaster.json` (12h TTL). Ignored via `.gitignore`.
- Telemetry counters (`requests_sent`, `cache_hits`, `dedup_hits`, `rate_limit_hits`, `retries`, `cooldown_remaining_s`).

**Live replay telemetry (`2026-12-22`):**
`requests_sent: {'auth': 1, 'quote': 0, 'historical': 42}`, `rate_limit_hits: 16`, `retries: 16`, **`0` failed contracts!**

---

## 4. Actual Historical Replay Results — `2026-12-22` (VERIFIED & PERSISTED)
- **Exchange Calendar:** `NOW_IST = 2026-12-22T16:03:04+05:30` (Tuesday, post-15:30 IST close) → `LATEST_COMPLETED_DAY = 2026-12-22`.
- **Execution Mode:** Exact unmodified ApexPulse V13 Python brain (`htf_mode="tv_historical"`), **2,256 prior 1m warmup candles** (10 calendar days), **no-lookahead next-bar-open fills** (`fill_on_next_bar=True`, `max_gap=120s`, `slippage=10 bps`), fee schedule `IN_OPT_2025_V1`, **zero synthetic option prices**.

| Market | Expiry / DTE | Underlying Bars | Warmup Bars | Option Coverage | Signals | Trades (W/L) | Gross P&L | Charges | Net P&L | Ending Capital | Max Drawdown |
|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| **NIFTY** | `2026-12-22` (0-DTE) | 375/375 | 2,256 | **10/10 (100.0%)** | 17 | 16 (2W/14L) | ₹-23,795.20 | ₹1,065.98 | **₹-24,861.18** | ₹5,138.82 | ₹-34,786.43 |
| **SENSEX** | `2026-12-24` (2-DTE) | 376/375 | 2,256 | **12/12 (100.27%)** | 21 | 21 (6W/15L) | ₹-8,416.00 | ₹1,559.67 | **₹-9,975.67** | ₹20,024.33 | ₹-12,739.06 |

- **NIFTY skipped signal recorded:** `ENTRY_SKIPPED:NIFTY22DEC2625350CE:INSUFFICIENT_AVAILABLE_CAPITAL` (balance protected above ₹5,000 reserve!).
- **Key forensic observation (no strategy change applied):** On NIFTY 0-DTE (`2026-12-22`), `trd-4fdd23379117` (`11:06→12:50`, `25450PE`) gained `+₹25,665.49`, dynamically compounding position sizing to **16–17 lots (`1,040–1,105 qty`)** into afternoon chop (`12:50→13:19`), losing `-₹7,389.61` and `-₹12,433.98`.

---

## 5. Live Supabase V2 Persistence & Isolation (`xuuqwhgckjjzuxfhqtlu`)
**Status: VERIFIED (Exact Paisa-for-Paisa Match)**
- `replay_sessions`:
  - `REPLAY:2026-12-22:apexpulse-v13.1m:NIFTY`: 16 trades (`2W/14L`), gross `-23795.20`, charges `1065.98`, net `-24861.18`, ending `5138.82`.
  - `REPLAY:2026-12-22:apexpulse-v13.1m:SENSEX`: 21 trades (`6W/15L`), gross `-8416.00`, charges `1559.67`, net `-9975.67`, ending `20024.33`.
  - *(Note: session-level `state` is `INCOMPLETE` strictly because each single-market run omitted the other 3 markets; inside each market itself, `market_state = COMPLETED` and `data_quality = VERIFIED_ACTUAL`.)*
- `positions` (SQL `SUM` reconciliation):
  - `REPLAY | NIFTY | CLOSED`: **16 rows**, gross `-23795.20`, charges `1065.98`, net `-24861.18`.
  - `REPLAY | SENSEX | CLOSED`: **21 rows**, gross `-8416.00`, charges `1559.67`, net `-9975.67`.
- `paper_accounts` isolation proof:
  - `LIVE_PAPER`: **₹30,000.00 balance**, ₹5,000.00 reserve, `realized_pnl = 0.00`, `total_trades = 0` — **100% untouched!**
- `engine_heartbeats`: **0** (persistent 7-second worker not deployed).

---

## 6. Verification & Test Suite Results
- **Backend pytest:** `python -m pytest -v` → **`46 passed, 0 failed, 1 warning in 2.77s`** (`EXIT=0`)
- **Backend Ruff:** `python -m ruff check --select E,F,B --ignore E501,B008 app tests scripts main.py worker.py` → **`All checks passed!`** (`EXIT=0`)
- **Python compile:** `python -m py_compile main.py worker.py ..\api\index.py ..\scripts\configure_secrets.py` → **`EXIT=0`**
- **Frontend unit tests:** `npm.cmd run test` → **`7 passed (2 files)`** (`EXIT=0`)
- **Frontend build:** `npm.cmd run build` → **`EXIT=0`**

---

## 7. Remaining Blockers & Honest Status
- **GITHUB SYNC: VERIFIED** — All local repairs synced across 4 controlled batches (`7329c970`, `2cd3641c`, `8ccbccef`, `0b3e8a1f`) and byte-for-byte verified on `main`.
- **WEBSITE ↔ BACKEND CONNECTION: BLOCKED** — V2 backend is not deployed yet and `VITE_API_BASE_URL` is unset (only old `ai-trader` exists on Vercel).
- **ANGEL ONE RATE LIMITER: VERIFIED** — Centralized sliding-window coordinator + disk cache recovered 16/16 HTTP 403s cleanly with 0 lost contracts.
- **NIFTY & SENSEX REPLAY (`2026-12-22`): VERIFIED** — 100% actual option candle coverage, zero synthetic prices, exact Supabase reconciliation, `LIVE_PAPER_ISOLATED = True`.
- **BANKEX DATA: BLOCKED** — Angel One returned 5/9 empty and 4/9 sparse contracts on `2026-12-21`.
- **ENGINEERING: PARTIAL** (All code/tests/replays verified; awaiting V2 backend deployment + `VITE_API_BASE_URL` + persistent worker host)
- **PAPER LEDGER: PASS**
- **REPLAY ACCURACY: PASS (NIFTY/SENSEX) / BLOCKED (BANKEX)**
- **PROFITABILITY: NOT DEMONSTRATED** (Requires 20–40 out-of-sample sessions; 0-DTE/compounding risk observed honestly)
- **SEVEN-SECOND WORKER: NOT DEPLOYED** (`engine_heartbeats = 0`; ₹0/month free-tier limitation)
