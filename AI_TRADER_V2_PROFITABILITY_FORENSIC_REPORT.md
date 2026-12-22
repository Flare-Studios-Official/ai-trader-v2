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

## 4. Pine Script vs Python Parity
- Original Pine v6 source present: `pine-python/Pine-script.txt` (491 lines).
- Vendored Python matches `pine-python/apexpulse.py` byte-for-byte (`SHA-256: BBD306B0D8ABD3E29E5AD1AB06F97E2EAEBA5021C63FAFAA3BC6B528520C80A9`).
- `pine-python/test_apexpulse.py`: **41 passed, 0 failed**.
- Full candle-by-candle TradingView CSV parity: **`NOT VERIFIED`** (requires exporting `pine_debug_part1.pine` & `pine_debug_part2.pine` CSVs from TradingView and running `parity_test.py --probe`).

---

## 5. Backend Deployment & Verification Status
- **Backend pytest:** **`52 passed, 0 failed`** (`4.35s`, `EXIT=0`)
- **Ruff:** **`All checks passed!`** (`EXIT=0`)
- **Python compile:** **`EXIT=0`**
- **Frontend tests / build:** **`7 passed`** / **`BUILD_EXIT=0`**
- **Deployment:** Only old V1 `ai-trader` exists on Vercel; `ai-trader-v2` backend is not deployed yet (`VITE_API_BASE_URL` unset; `engine_heartbeats = 0`).

---

## Final Status Scorecard
- **BACKEND DEPLOYMENT: BLOCKED** (Not yet deployed; ₹0/month free-tier limitation for continuous 7s worker)
- **WEBSITE CONNECTION: BLOCKED** (`VITE_API_BASE_URL` unset until V2 backend URL exists)
- **PINE/PYTHON PARITY: NOT VERIFIED** (Source present & byte-matched to vendor; TradingView debug CSV export required)
- **LOSS ROOT CAUSE: CONFIRMED** (Full-capital dynamic compounding on cheap 0-DTE options + opening whipsaw + MFE giveback)
- **ACCOUNTING ACCURACY: VERIFIED** (Peak-to-trough DD, `100.27%` coverage, and Supabase SQL sums reconcile to the paisa)
- **PROFITABILITY: NOT DEMONSTRATED** (2-day `fixed_1_lot` consolidated = `-₹409.84`; requires 20–40 out-of-sample sessions)
