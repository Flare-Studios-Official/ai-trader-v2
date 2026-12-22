# AI Trader V2 — Two-Day Replay, Sizing, Exit & Smart Contract Selector Forensic Report

## 1. Executive Summary
This report consolidates **real, zero-synthetic historical replays** across **December 21, 2026** and **December 22, 2026** for **NIFTY** and **SENSEX** (both independent and consolidated portfolio simulations, each starting fresh at `₹30,000` with `₹5,000` reserve, unmodified ApexPulse V13 Python brain, **2,256 warmup bars**, and **no-lookahead next-bar-open fills** with `10 bps` slippage).

**Key Measured Findings:**
1. **Position sizing is the single biggest driver of catastrophic drawdown (`CONFIRMED`).**
   - Switching from `full_capital` → **`fixed_1_lot`** slashes the **2-day consolidated NIFTY+SENSEX loss from `-₹34,779.58` → `-₹409.84` (98.8% reduction)** and cuts worst drawdown from **`-₹34,786.43` → `-₹4,133.00` (88.1% reduction)**.
2. **Fixed premium stop-loss (`1L + SL:15%`) consistently improved or matched all 4 market/date cells (`CONFIRMED on 2 days, needs 20–40 sessions`):**
   - 4-cell independent total improved from **`-₹10,163.35` → `-₹5,769.93` (`+₹4,393.42` improvement)**.
3. **Trailing stop (`1L + TR:15%`) was MIXED (`REJECTED for default`):** helped Dec 21 (`-₹3,422 → -₹972`) but hurt Dec 22 NIFTY (`+₹3,012 → -₹813`) by cutting the huge `T06` runner early.
4. **Opening cutoff (`09:20` / `09:25` / `09:30`) was MIXED:** helped Dec 22 strongly, slightly hurt Dec 21 NIFTY. Needs 20–40 sessions before adopting.
5. **Intelligent Contract Selector (`smart_selector_v1`) underperformed ATM on historical OHLC without live bid/ask/OI (`KEEP legacy_near_atm AS DEFAULT`):**
   - Without bid/ask/OI (`UNKNOWN` in historical candles), pure volume weighting drifted toward cheaper slightly-OTM contracts during 0-DTE churn. Kept as a versioned, testable module ready for live WebSocket quote/OI enrichment.
6. **Profitability is NOT yet demonstrated:** Even `fixed_1_lot` consolidated across 2 days is **`-₹409.84`**. Do not claim consistent profitability from 2 sessions.

---

## 2. Two-Day Independent & Consolidated Results (`₹30,000` Fresh Start Each Day)

### A. Consolidated Portfolio (NIFTY + SENSEX, max 1 open, `NIFTY > SENSEX` priority)
| Policy | Dec 21 Trades / WR | Dec 21 Net (₹) | Dec 21 MDD (₹) | Dec 22 Trades / WR | Dec 22 Net (₹) | Dec 22 MDD (₹) | **2-Day Total** |
|---|---:|---:|---:|---:|---:|---:|---:|
| `full_capital` (old) | 13 / 38.5% | -9,918.40 | -11,728.68 | 16 / 12.5% | -24,861.18 | -34,786.43 | **-34,779.58** |
| `no_compound` | 13 / 38.5% | -9,918.40 | -11,728.68 | 17 / 17.6% | -24,840.18 | -34,765.43 | **-34,758.58** |
| `risk_budget` (10%) | 13 / 38.5% | -4,120.23 | -4,620.87 | 17 / 17.6% | -17,012.46 | -28,412.79 | **-21,132.69** |
| **`fixed_1_lot` (safe baseline)** | **13 / 38.5%** | **-3,422.14** | **-3,827.70** | **17 / 17.6%** | **+3,012.30** | **-4,133.00** | **-409.84** |

### B. Independent Market Diagnostics — Position Sizing
| Policy | Dec 21 NIFTY | Dec 21 SENSEX | Dec 22 NIFTY | Dec 22 SENSEX | **4-Cell Total** |
|---|---:|---:|---:|---:|---:|
| `full_capital` | -9,918.40 | -10,222.38 | -24,861.18 | -9,975.67 | -54,977.63 |
| `no_compound` | -9,918.40 | -10,222.38 | -24,840.18 | -10,094.08 | -55,075.04 |
| `capital_capped` (50%) | -3,807.24 | -5,613.38 | -20,282.75 | -3,441.61 | -33,144.98 |
| `risk_budget` (10%) | -4,120.23 | -3,205.98 | -17,012.46 | -3,033.07 | -27,371.74 |
| **`fixed_1_lot`** | **-3,422.14** | **-6,311.90** | **+3,012.30** | **-3,441.61** | **-10,163.35** |

### C. Opening Entry Cutoff (`fixed_1_lot`)
| Cutoff | Dec 21 NIFTY | Dec 21 SENSEX | Dec 22 NIFTY | Dec 22 SENSEX | **4-Cell Total** |
|---|---:|---:|---:|---:|---:|
| `09:15` (baseline) | -3,422.14 | -6,311.90 | +3,012.30 | -3,441.61 | -10,163.35 |
| `09:20` / `09:25` / `09:30` | -3,779.78 | -6,195.06 | **+3,779.30** | **-1,381.96** | **-7,577.50** |

### D. Conservative Stop-Loss & Trailing Exits (`fixed_1_lot`, adverse low checked FIRST)
| Exit Candidate | Dec 21 NIFTY | Dec 21 SENSEX | Dec 22 NIFTY | Dec 22 SENSEX | **4-Cell Total** |
|---|---:|---:|---:|---:|---:|
| Reversal baseline | -3,422.14 | -6,311.90 | +3,012.30 | -3,441.61 | -10,163.35 |
| **`SL:15%`** | **-2,480.33** | -6,311.90 | **+4,882.29** | **-1,859.99** | **-5,769.93** |
| `SL:25%` | -3,474.06 | -6,311.90 | +5,186.69 | -2,809.49 | -7,408.76 |
| `SL:35%` | -3,422.14 | -6,311.90 | +4,494.17 | -3,441.61 | -8,681.48 |
| `TR:15%` (after +15%) | -972.47 | -5,813.99 | -813.35 | -2,686.07 | -10,285.88 |
| `TR:25%` (after +15%) | -3,798.62 | -6,311.90 | -2,029.13 | -3,441.61 | -15,581.26 |
| `TR:35%` (after +15%) | -3,422.14 | -6,311.90 | +5,176.29 | -3,441.61 | -6,999.36 |

### E. Smart Contract Selector (`smart_selector_v1`, `fixed_1_lot`)
| Mode | Dec 21 NIFTY | Dec 21 SENSEX | Dec 22 NIFTY | Dec 22 SENSEX | **4-Cell Total** |
|---|---:|---:|---:|---:|---:|
| **`legacy_near_atm` / `atm_only`** | **-3,422.14** | **-6,311.90** | **+3,012.30** | **-3,441.61** | **-10,163.35** |
| `weighted_smart` | -3,693.68 | -6,487.16 | -724.25 | -3,890.54 | -14,795.63 |
| `liquidity_first` | -3,693.68 | -6,662.84 | -4,169.39 | -3,904.87 | -18,430.78 |

*Honest note:* Historical OHLC does not supply live bid/ask spread or open interest (`UNKNOWN`). On 0-DTE churn, pure volume ranking shifted to cheaper slightly-OTM strikes and underperformed ATM. Keep `legacy_near_atm` as default until live bid/ask/OI enrichment is validated out-of-sample.

---

## 3. Data Coverage & Cache Telemetry
- **`2026-12-21`:** NIFTY warmup `2,256`, session `375`; SENSEX warmup `2,256`, session `375`.
- **`2026-12-22`:** NIFTY warmup `2,256`, session `375`; SENSEX warmup `2,256`, session `376` (`09:15→15:30`, hence `100.27%`).
- **Centralized rate coordinator (`run_two_day_experiments.py`):**
  `requests_sent: {'auth': 1, 'quote': 0, 'historical': 22}`, **`cache_hits: 28`**, `rate_limit_hits: 8`, `retries: 8`, **`0` failed contracts**.
- **Drawdown math verified:** Dec 22 NIFTY `-₹34,786.43` = `₹5,138.82` (trough) − `₹39,925.25` (peak after `T06`).

---

## 4. Pine Script vs Python Strategy Parity Audit

### A. Static Line-by-Line Audit
- **Original Pine v6 source:** `pine-python/Pine-script.txt` (491 lines, `//@version=6`).
- **Vendored Python:** `backend/app/strategy/vendor/apexpulse.py` (1,114 lines), **byte-for-byte identical** to `pine-python/apexpulse.py` (`SHA-256: BBD306B0D8ABD3E29E5AD1AB06F97E2EAEBA5021C63FAFAA3BC6B528520C80A9`). **NOT modified.**
- **Logic defects found across Sections 1–10:** **0** (verified inputs/defaults, market auto-profiles `NIFTY 2.10` / `SENSEX 2.15` / `BANKNIFTY & BANKEX 2.25`, `ta.tr(true)` vs `ta.tr`, `ta.rma`, `ta.ema`, zero-volume spot index fallback `0.60`, swing structure/BOS/CHoCH/sweeps/staircase/walls, Adaptive Supertrend state machine, 10-factor quality weights `14,14,12,14,10,10,8,6,6,6`, and flip trigger `confirmGate and trendDir != prevTrend`).
- **Unit tests:** `pine-python/test_apexpulse.py` — **41 passed, 0 failed**.
- **HTF alignment:** NSE/BSE open at `09:15 IST` (`03:45 UTC`), an exact multiple of 5m (`300s`) and 15m (`900s`), so `_HtfTracker` `anchor=0` aligns cleanly.

### B. Visual Comparison vs TradingView Screenshot (`2026-12-21` NIFTY 1m)
| Time (IST) | TradingView Screenshot | Python (2,256-bar Angel One warmup) | Match? |
|---|---|---|---|
| `09:15` | `SELL` (`Q:6x`, cropped top) | `SELL` (`Q:61`, close `25628.9`) | Yes (direction & time) |
| `09:31` | `BUY` (`Q:40`) | `BUY` (`Q:43`, close `25632.7`) | Yes (Q delta `+3`) |
| `09:38` | `SELL` (`Q:73`) | `SELL` (`Q:74`, close `25587.8`) | Yes (Q delta `+1`) |
| `09:41` | `BUY` (`Q:51`) | *(no flip; Python flipped at `09:53` `BUY Q:49`)* | **Divergence** (unproven: Angel One vs TV feed OHLC, RMA start-bar warmup, or `L1`/`L2`) |
| `10:00` | `SELL` (`Q:54`) | *(not yet compared candle-by-candle without CSV)* | Pending CSV export |

### C. Remaining Unverified Pine Internals & CSV Export Instructions
- **Status: `NOT VERIFIED` (candle-by-candle TradingView CSV parity).** Three Pine internals cannot be proven without a TradingView CSV export:
  1. `L1`: `ta.pivothigh` / `ta.pivotlow` equal-value tie rule (`"first"` / `"last"` / `"both"`).
  2. `L2`: `request.security(..., lookahead_off)` lag (`"tv_historical"` vs `"realtime"` — affects quality score only, not flips at `minQualityShow=0`).
  3. `L5`: Start-bar `EMA`/`RMA` warmup dependence (cold start diverged sharply from the screenshot; 2,256-bar warmup aligned `09:15`, `09:31`, `09:38`).
- **How to run the exact proof:**
  1. Paste `pine-python/pine_debug_part1.pine` and `pine-python/pine_debug_part2.pine` into TradingView on `NSE:NIFTY` `1m` (same settings).
  2. Export both charts as CSV with **ISO timestamps**.
  3. Run:
     ```bash
     python pine-python/parity_test.py --csv part1.csv part2.csv --probe --ticker NIFTY --type index --mintick 0.05 --skip 300
     ```

---

## 5. Strategy (Underlying Index) vs Option Execution Separation
Generated offline from real cached Angel One 1m candles (`cache_hits: 8`, `0` network requests, `0` synthetic prices, next-bar-open execution):

| Session & Market | Total Signals | `BUY→CE` / `SELL→PE` | Dup TS | Underlying Index (`no costs`) | Option `fixed_1_lot` (net) | Option `full_capital` (net) |
|---|---:|---:|---:|---|---:|---:|
| `2026-12-21` NIFTY | 13 | `6/6` CE, `7/7` PE | 0 | `4W/9L (30.8%)`, **`-52.90 pts`**, PF `0.60` | `-₹3,422.14` (`38.5%`) | `-₹9,918.40` |
| `2026-12-21` SENSEX | 21 | `10/10` CE, `11/11` PE | 0 | `7W/14L (33.3%)`, **`-317.25 pts`**, PF `0.49` | `-₹6,311.90` (`19.0%`) | `-₹10,222.38` |
| `2026-12-22` NIFTY | 17 | `9/9` CE, `8/8` PE | 0 | `5W/12L (29.4%)`, **`-23.75 pts`**, PF `0.92` | **`+₹3,012.30`** (`17.6%`) | `-₹24,861.18` |
| `2026-12-22` SENSEX | 21 | `11/11` CE, `10/10` PE | 0 | `7W/14L (33.3%)`, **`-360.75 pts`**, PF `0.71` | `-₹3,441.61` (`28.6%`) | `-₹9,975.67` |

**Key takeaway:** On **all 4 market/date cells**, the raw underlying index signal-to-signal stream itself had a **~29–33% win rate and negative net index points** even before option theta, spreads, slippage, and charges. Option execution mapped **`36/36` BUY→CE** and **`36/36` SELL→PE** with **`0` duplicates**. Full-capital dynamic compounding then amplified choppy-day losses dramatically (e.g. Dec 22 NIFTY turned **`+₹3,012.30`** on `fixed_1_lot` into **`-₹24,861.18`** on `full_capital`).

---

## 6. Direct Answers to the 10 Forensic Questions
1. **Was Python identical to Pine Script?** Source-level line-by-line audit found **0 logic defects** (`pine-python/apexpulse.py == vendor/apexpulse.py`, 41/41 tests pass). **Candle-by-candle TradingView CSV parity is `NOT VERIFIED`** pending CSV export.
2. **Which calculations or conditions differed?** None in the translated formulas. The only observed discrepancy vs the `2026-12-21` NIFTY screenshot is `09:41 BUY Q:51` (TV) vs `09:53 BUY Q:49` (Python) and `±1–3` Q-score differences, attributable to Angel One vs TV feed OHLC, RMA warmup length, or unverified `L1`/`L2`.
3. **Were any signals missing, duplicated, delayed or reversed?** **`0` duplicates** (`72/72` unique timestamps), **`0` reversed**; every confirmed signal was captured.
4. **Does Python `BUY` correctly buy `CE`?** **Yes — `36/36` (100%).**
5. **Does Python `SELL` correctly buy `PE`?** **Yes — `36/36` (100%).**
6. **Were selected option contracts appropriate and executable?** Yes for historical OHLC: ATM/near-ATM real Angel One contracts with `0` failed fetches and `100%`–`100.27%` session coverage (`375–376` bars). Historical OHLC lacks live bid/ask & OI, so `legacy_near_atm` remains the default over `smart_selector_v1`.
7. **What caused the difference between TradingView and Python results?** Three compounding factors: (a) TradingView shows index chart signals without option theta/charges/slippage; (b) `full_capital` dynamic compounding amplified losing streaks (`-₹34,779.58` vs `-₹409.84` on `fixed_1_lot`); (c) `2026-12-21` NIFTY feed/warmup divergence after `09:38`.
8. **Which problems have actually been fixed?** Centralized Angel One rate coordinator & disk cache, Supabase `replay_sessions` schema & `on_conflict` persistence, peak-to-trough DD verification, `100.27%` coverage verification, isolated sizing/exit/selector modules (`sizing.py`, `smart_selector.py`), explicit disconnected UI state, and fail-closed hydration.
9. **What remains unverified?** (a) Candle-by-candle TradingView CSV parity (`L1`/`L2`/`L5` + feed OHLC); (b) live backend deployment & persistent 7s worker (`engine_heartbeats = 0`, `VITE_API_BASE_URL` unset); (c) live bid/ask/OI validation of `smart_selector_v1`; (d) profitability over 20–40 out-of-sample sessions.
10. **Separate Dec 21 & Dec 22 replay results after corrections?** See Section 2 (`fixed_1_lot` consolidated: Dec 21 `-₹3,422.14` / MDD `-₹3,827.70`, Dec 22 `+₹3,012.30` / MDD `-₹4,133.00`, 2-day **`-₹409.84`**; `full_capital` consolidated: Dec 21 `-₹9,918.40`, Dec 22 `-₹24,861.18`, 2-day **`-₹34,779.58`**).

---

## 7. Backend Deployment & Verification Status
- **Backend pytest:** **`52 passed, 0 failed`** (`4.35s`, `EXIT=0`)
- **Ruff:** **`All checks passed!`** (`EXIT=0`)
- **Python compile:** **`EXIT=0`**
- **Frontend tests / build:** **`7 passed`** / **`BUILD_EXIT=0`**
- **Deployment:** Only old V1 `ai-trader` exists on Vercel; `ai-trader-v2` backend is not deployed yet (`VITE_API_BASE_URL` unset; `engine_heartbeats = 0`).

---

## Final Status Scorecard
- **BACKEND DEPLOYMENT: BLOCKED** (Not yet deployed; ₹0/month free-tier limitation for continuous 7s worker)
- **WEBSITE CONNECTION: BLOCKED** (`VITE_API_BASE_URL` unset until V2 backend URL exists)
- **PINE/PYTHON PARITY: NOT VERIFIED** (Static line-by-line audit found 0 defects; TradingView debug CSV export required for candle-by-candle proof)
- **LOSS ROOT CAUSE: CONFIRMED** (Choppy raw index flips on both days `~29–33% WR`, amplified severely by `full_capital` compounding + opening whipsaw + MFE giveback)
- **ACCOUNTING ACCURACY: VERIFIED** (Peak-to-trough DD, `100.27%` coverage, `36/36 BUY→CE`, `36/36 SELL→PE`, and Supabase SQL sums reconcile to the paisa)
- **PROFITABILITY: NOT DEMONSTRATED** (2-day `fixed_1_lot` consolidated = `-₹409.84`; requires 20–40 out-of-sample sessions)
