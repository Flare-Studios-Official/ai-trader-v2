# AI Trader V2 — Donchian 10/15m Primary Brain Migration & 4-Session Validation Report

## 1. Strategy Implementation Status
- **Active Primary Production Brain:** `DONCHIAN_10_15M` (`donchian-10-15m-v1.0.0`)
- **Decision Timeframe:** **15-minute COMPLETED candles ONLY**, aligned to `09:15 IST` exchange open (`09:15–09:29`, ..., `15:15–15:29`). Incomplete candles never trigger strategy decisions.
- **Exact Entry/Exit Rules** (100% matched to the local strategy lab):
  - `hi_10 = max(high of prior 10 completed 15m candles)` (strictly prior — zero lookahead)
  - `lo_10 = min(low of prior 10 completed 15m candles)`
  - `close > hi_10` and `state != "BUY"` → **`BUY` (`CE` option)**, `state = "BUY"`
  - `close < lo_10` and `state != "SELL"` → **`SELL` (`PE` option)**, `state = "SELL"`
  - Otherwise → **`HOLD`**
  - Open position exits on opposite confirmed signal or **`15:20 IST` force-close** (zero overnight positions).
- **Risk & Capital Baseline:** `fixed_1_lot` whole-lot sizing, `₹30,000` starting capital, `₹5,000` reserved capital, max `1` open position systemwide, no borrowing, **paper trading only (real broker orders permanently disabled)**.
- **Reference Strategy Preserved:** `backend/app/strategy/vendor/apexpulse.py` was **NOT modified** and remains selectable for comparison.

---

## 2. Exact 9-Day Benchmark Reproduction (`NIFTY`, `2026-12-10` → `2026-12-22`)
Production `Donchian10x15mBrain` + `aggregate_1m_to_15m_bars` matched the local lab benchmark **exact to the paisa** (`cache_hits: 8`, `0` network calls, `0` synthetic prices):

| Metric | Lab Benchmark | Production Code | Exact Match? |
|---|---:|---:|:---:|
| Trades | 7 | **7** | Yes |
| Win Rate | 57.14% | **57.14%** | Yes |
| Profit Factor | 4.83 | **4.83** | Yes |
| Expectancy / Trade | ₹1,387.78 | **₹1,387.78** | Yes |
| Total Charges | ₹480.17 | **₹480.17** | Yes |
| **Net P&L** | **+₹9,714.43** | **+₹9,714.43** | Yes |
| Max Drawdown | -₹1,131.27 | **-₹1,131.27** | Yes |
| Profitable Sessions | 44.44% | **44.44%** | Yes |

---

## 3. Mandatory 4-Session Validation (`2026-12-17`, `18`, `21`, `22`, `NIFTY`)
Real Angel One 1m option-contract candles, `fixed_1_lot`, `₹30,000` fresh capital per session, `₹5,000` reserve, `10 bps` slippage, `IN_OPT_2025_V1` statutory charges:

| Date | 15m Buckets* | Signals | Trades (W/L) | Gross P&L (₹) | Charges (₹) | **Net P&L (₹)** | Ending Capital (₹) | Max DD (₹) | Skips |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `2026-12-17` | 26 | 1 | 1 (0W/1L) | -391.95 | 66.70 | **-458.65** | 29,541.35 | -458.65 | None |
| `2026-12-18` | 26 | 0 | 0 (0W/0L) | 0.00 | 0.00 | **0.00** | 30,000.00 | 0.00 | None |
| `2026-12-21` | 26 | 1 | 1 (1W/0L) | +95.55 | 57.91 | **+37.64** | 30,037.64 | 0.00 | None |
| `2026-12-22` | 25 | 1 | 1 (0W/1L) | -1,083.55 | 47.72 | **-1,131.27** | 28,868.73 | -1,131.27 | None |

*\*Angel One returns a 376th post-close `15:30 IST` print on Dec 17/18/21, forming a 1-bar bucket after the `15:20 IST` force-close (does not trigger trades).*

**Combined 4-Session Summary:**
- **Trades:** `3` (`1W / 2L`, `33.33%` WR)
- **Total Charges:** `₹172.33`
- **Total Net P&L:** **`-₹1,552.28`** (avg **`-₹388.07`/session**)
- **Profit Factor:** `0.02`
- **Max Drawdown:** `-₹1,131.27`
- **Profitable Sessions:** `25.00%` (`1/4`)
- **Honest note:** 4 sessions (`3` trades) is **not** proof of consistent daily profitability or unprofitability. Keep paper-trading only and evaluate over 20–40 unseen sessions.

---

## 4. Architecture & Verified GitHub Commits (`Flare-Studios-Official/ai-trader-v2`, `main`)
1. `8ad863a8d8a42b7d5c2999815f4e30ded2318e5d` — Preserved `cutoff_0945` execution profile & tests.
2. `92a0dcba033fb98e8489d55b04f5dad30afb6af8` — `backend/app/strategy/donchian.py` & `backend/tests/test_donchian_strategy.py`.
3. `d94990e232f831edd27d0f02b75742bc0fb20a86` — `backend/app/market_data/candles_15m.py` & `backend/tests/test_candles_15m.py`.
4. `cf515917be541dfb871ff8737ef3229f01d1a6c3` — `backend/app/config.py` primary constants & `PaperBroker.sizing_policy`.
5. `c2e2632c3a5cfde97c09ad5236564670542be931` — `LivePaperTradingEngine` switched to `DONCHIAN_10_15M` + `test_engine_donchian.py`.
6. `850e5ecd06ffb4ff6bf4fb32c16621cb909d5d26` — `FullReplayEngine` migrated to `DONCHIAN_10_15M` (`15m`, `fixed_1_lot`) + `test_replay_donchian.py`.
7. `3342b252a21283906db89be12f565a19fdfddd4e` — `backend/worker.py` 15m candle aggregation inside 7s loop + `auto_trade.py` label update.
8. Backend `pytest`: **`70 passed, 0 failed`** (`1.69s`), `ruff` clean, `py_compile` exit `0`.

---

## 5. Deployment & Remaining Blockers (`₹0/month` Constraint)
- **Backend API Deployment:** `BLOCKED` — Vercel project list contains only old V1 `ai-trader`; `ai-trader-v2` backend is not deployed yet (never touched V1).
- **Persistent 7s Worker:** `BLOCKED` — Vercel Hobby Serverless and Supabase Free `pg_cron` (60s min) cannot run a continuous 7-second Python worker at `₹0/month`; `engine_heartbeats` has `0` active rows.
- **Website Connection:** `BLOCKED` — `VITE_API_BASE_URL` unset until a V2 backend URL is deployed.
- **`backend/app/api/routes.py` & frontend UI labels:** Updated locally and verified (`pytest 70/70`, frontend `vitest 7/7`); pending final remote sync of those files.
- **Multi-Brain Research Lab:** Kept **strictly local-only outside the repository** (`scratch/multi_brain_lab.py`). On 9 cached NIFTY sessions (`17` real contracts), **`12/12` 15-minute brains were profitable**, led by `bollinger_20_2_15m` (`+₹11,690.54`, `6` tr, `83.3%` WR, PF `13.35`, OOS `+₹37.64`) and `donchian_10_15m_PROD` (`+₹9,714.43`, `7` tr, `57.1%` WR, PF `4.83`).
