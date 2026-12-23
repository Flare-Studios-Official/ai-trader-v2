# AI Trader V2 — Advanced Profit Optimisation Report (`₹30,000` Target)

**Branch:** `research/bb20-30k-optimisation`  
**Parent Branch / Commit:** `research/bb20-23726-exact` @ `8f8fd747d4728316e3484253215ffd47c912a0ca`  
**Production `main` (untouched):** `07d5d7be719ba7a43fe22422bf86f44dabe95009`  
**Mode:** Paper-trading only (`REAL_TRADING_ENABLED = False`). Not merged to `main`, not deployed.

---

## 1. CRITICAL FORENSIC DISCOVERY — Post-Market `15:39 IST` Bar Leak

While reproducing `R1_EXACT_STT010` inside a strict regular-session timeline (`09:15`–`15:30 IST`), we discovered a **major hidden data artifact** in Angel One's historical `ONE_MINUTE` feed:

- On **`2026-12-14`**, Angel One returned a **post-market `15:39 IST` candle (`close = 25931.50`)** — **9 minutes after NSE regular close!**
- In the earlier archived scripts (`advanced_lab_40.py` and `validate_23726_brain.py`), `aggregate_1m_to_10m_bars` did **not** enforce an upper `<= 15:29 IST` session bound.
- That single post-close `15:39` bar emitted a phantom **`BUY` signal**, flipping `brain.state = "BUY"` overnight.
- As a result, when the REAL regular-session **`2026-12-15 09:24` `BUY` breakout** fired the next morning, `state == "BUY"` already, so the archived `₹23,726.52` run **accidentally skipped** a real trade (`NIFTY29DEC2626000CE`, `09:25–09:47`, **`SL_15` hit, `-₹3,071.14` at `0.10%` STT / `-₹3,079.76` at `0.15%` STT**)!

### Impact on the Reference Benchmark (Same Exact Strategy Rules!)

| Reference | Regular-Session Clean (`<= 15:29 IST`) | Fee Schedule | Trades | WR% | Net P&L (₹) | PF | Closed MDD (₹) | True MTM DD (₹) |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Archived `R1` *(includes `15:39` bar)* | No | `IN_OPT_2025_V1` (`0.10%` STT) | 6 | 83.3% | +23,726.52 | 86.41 | -277.79 | -12,493.00 |
| **`R1_EXACT_STT010`** *(clean)* | **Yes** | `IN_OPT_2025_V1` (`0.10%` STT) | **7** | 71.4% | **+20,332.02** | 7.07 | -3,348.93 | -9,369.75 |
| **`R1_STT015`** *(clean + Dec 2026 fees)* | **Yes** | **`IN_OPT_2026_V1` (`0.15%` STT, `0.03553%` NSE)** | **7** | 71.4% | **+20,234.30** | 7.01 | -3,366.05 | -9,369.75 |

> **Action item for future production PR (NOT applied here):** add a strict `<= 15:29 IST` upper session filter to `candles_10m.py` and `candles_15m.py` so post-close auction candles can never mutate live or replay strategy state.  
> **Preservation rule honored:** `research/bb20-23726-exact` was left **100% unmodified** per your instructions.

---

## 2. Verified December 2026 Fee Schedule (`IN_OPT_2026_V1`)
- **STT (sell side):** **`0.15%`** (effective April 1, 2026)
- **NSE Exchange Txn:** **`0.03553%`** (₹3,553/Cr)
- **Stamp Duty (buy side):** `0.003%`
- **SEBI Turnover Fee:** `₹10/Cr` (`0.0001%`)
- **GST:** `18%` on `(brokerage + exchange txn + SEBI)`
- **Brokerage:** `₹20/order`

---

## 3. Complete 50-Experiment Leaderboard (Clean Regular Session, `IN_OPT_2026_V1`, `10 bps` Slippage)

All 50 runs had **`0` missing option candles** (`20/20` cached tokens, **`0` HTTP calls**). Raw trades and full equity curves saved locally in `optimisation_30k_results.json`.

| ID | Tr | WR% | Net (₹) | PF | MTM DD (₹) | Closed MDD (₹) | Top1% | `Dec 21–22`* (₹) | Surrendered (₹) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`B14_ATR_TP_8x`** | 7 | **85.7** | **+23,369.98** | **8.59** | -12,493.00 | -3,079.76 | 48.4 | +1,222.85 | 11,253.82 |
| `B08_TP_40` | 7 | 71.4 | +22,308.62 | 7.63 | -12,493.00 | -3,366.05 | 50.7 | +1,222.85 | 19,192.22 |
| `E02_EMASlope_TP40` | 7 | 71.4 | +21,773.73 | 7.74 | -12,493.00 | -3,232.73 | 51.9 | +1,548.00 | 19,455.05 |
| `R4_C1_EMASlope_TP30` | 7 | 71.4 | +20,976.40 | 7.28 | -12,493.00 | -3,338.49 | 40.3 | +1,548.00 | 20,446.15 |
| `B07_TP_35` | 7 | 71.4 | +20,877.48 | 7.20 | -12,493.00 | -3,366.05 | 47.3 | +1,222.85 | 18,955.39 |
| `B06_TP_30` | 7 | 71.4 | +20,691.62 | 6.74 | -12,493.00 | -3,605.11 | 40.8 | +1,222.85 | 20,871.99 |
| `R1_EXACT_STT010` | 7 | 71.4 | +20,332.02 | 7.07 | -9,369.75 | -3,348.93 | 47.1 | +922.92 | 19,288.30 |
| `R1_STT015` *(also `A07`, `A09`, `C05`, `C07`, `D01–D04`)* | 7 | 71.4 | +20,234.30 | 7.01 | -9,369.75 | -3,366.05 | 47.2 | +905.34 | 19,288.30 |
| `A06_Close_Edge25` | 6 | 66.7 | +19,951.63 | 19.53 | -9,369.75 | -1,076.78 | 46.5 | +905.34 | 17,533.66 |
| `E01_EMASlope_TP35` | 7 | 71.4 | +19,943.80 | 7.17 | -9,369.75 | -3,232.73 | 49.5 | +1,149.21 | 17,471.53 |
| **`R2_T4_TP18`** *(same `B02`)* | 7 | 71.4 | **+19,919.65** | 6.92 | **-7,879.00** | -3,366.05 | **29.2** | **+5,819.63** | 7,905.04 |
| `C02_Fixed_2L` | 7 | 71.4 | +19,916.80 | 6.92 | -8,469.50 | -3,366.05 | 47.9 | +587.84 | 17,540.93 |
| `B13_Partial_50at18` | 10 | 80.0 | +19,645.80 | 6.84 | -7,879.00 | -3,366.05 | 29.2 | +2,519.85 | 15,789.57 |
| `A01_EMASlope_opp` | 7 | 71.4 | +19,618.13 | 7.07 | -9,369.75 | -3,232.73 | 48.7 | +1,149.21 | 19,551.80 |
| `A08_DualTF_10_15` | 7 | 71.4 | +19,374.26 | 6.99 | -9,369.75 | -3,232.73 | 49.3 | +905.34 | 19,553.80 |
| `B04_TP_22` | 7 | 71.4 | +18,765.86 | 6.21 | -10,717.41 | -3,605.11 | 34.9 | +905.34 | 15,831.24 |
| `D06_Exit_1445` | 7 | 85.7 | +18,736.99 | 7.08 | -9,369.75 | -3,079.76 | 45.5 | +2,287.18 | 19,409.64 |
| **`R3_T3_TP15`** *(same `B01`)* | 7 | **85.7** | **+18,624.08** | 7.05 | **-6,864.00** | -3,079.76 | **25.9** | **+4,821.19** | **5,984.56** |
| `D05_Cut_1445` | 8 | 62.5 | +18,611.52 | 4.73 | -9,743.61 | -3,366.05 | 51.3 | -717.44 | 20,824.90 |
| `B05_TP_25` | 7 | 71.4 | +17,955.88 | 6.33 | -9,369.75 | -3,366.05 | 39.1 | +905.34 | 15,617.24 |
| `E03_EMASlope_TP18` | 7 | 71.4 | +17,298.46 | 6.35 | -6,922.13 | -3,232.73 | 33.4 | +5,775.45 | 7,921.88 |
| `B03_TP_20` | 7 | 71.4 | +17,007.41 | 6.05 | -9,369.75 | -3,366.05 | 35.0 | +905.34 | 14,126.03 |
| `B11_Trail8_at20` | 7 | 71.4 | +15,933.74 | 5.73 | -9,369.75 | -3,366.05 | 37.2 | +905.34 | 20,913.09 |
| `B10_Lock15_at25` | 7 | 71.4 | +14,835.38 | 5.41 | -9,369.75 | -3,366.05 | 38.7 | +905.34 | 22,013.54 |
| `B09_Lock10_at18` | 7 | 71.4 | +13,450.29 | 5.00 | -7,879.00 | -3,366.05 | 42.7 | +3,161.03 | 21,866.51 |
| `A03_BB_Z_gt_025` | 6 | 66.7 | +13,144.12 | 4.90 | -9,369.75 | -3,366.05 | 43.7 | +905.34 | 16,783.16 |
| `A10_Open_0935` | 4 | 75.0 | +12,860.17 | 45.92 | -6,513.00 | -286.29 | 44.7 | 0.00 | 8,609.07 |
| `C01_Fixed_1L` | 7 | 71.4 | +12,223.83 | 4.63 | -6,922.20 | -3,366.05 | 47.0 | +270.32 | 13,669.08 |
| `B12_Trail10_at25` | 7 | 71.4 | +12,005.19 | 4.57 | -9,369.75 | -3,366.05 | 42.5 | +905.34 | 20,321.81 |
| `E05_BB20_SL20_TP18` | 7 | 71.4 | +11,756.32 | 3.70 | -7,910.25 | -4,354.10 | 36.5 | +3,864.02 | 8,521.88 |
| `E06_BB20_BW_TP18` | 8 | 62.5 | +9,225.56 | 2.34 | -6,067.38 | -3,643.18 | 44.5 | +3,864.02 | 10,902.89 |
| `A04_BB_BW_Expand` | 8 | 62.5 | +8,400.39 | 2.22 | -6,246.50 | -3,643.18 | 56.6 | +587.84 | 19,565.83 |
| `C03/C04/C06` *(cap75/85/maxloss10)* | 6 | 66.7 | +6,795.15 | 3.02 | -6,922.20 | -3,366.05 | 69.9 | +587.84 | 13,274.56 |
| `B16_Reentry_TP18` *(FAILED)* | 11 | 54.5 | +5,265.64 | 1.36 | -7,879.00 | -5,268.19 | 95.1 | -1,404.17 | 24,392.95 |
| `E04_EMASlope_ReTP18` *(FAILED)* | 11 | 54.5 | +5,187.08 | 1.36 | -7,878.93 | -5,268.19 | 96.6 | -1,433.62 | 24,403.07 |
| `A02_BB_Z_gt_010` *(FAILED)* | 7 | 57.1 | +3,151.97 | 1.45 | -6,922.20 | -4,716.92 | 150.7 | +587.84 | 17,037.91 |
| `A05_Body_ge_50pct` *(FAILED)* | 6 | 50.0 | +2,975.91 | 1.51 | -9,149.55 | -5,888.50 | 193.1 | +587.84 | 16,799.63 |
| `B15_Reentry_TP15` *(FAILED)* | 13 | 61.5 | +2,512.47 | 1.12 | -14,755.93 | -12,152.46 | 194.0 | -329.47 | 31,459.34 |

*\*`Dec 21–22` is previously observed validation data — NOT untouched out-of-sample evidence.*

---

## 4. Slippage Stress Test (`0 / 10 / 25 / 50 bps`, `IN_OPT_2026_V1`)

| Candidate | 0 bps | 10 bps | 25 bps | 50 bps |
|---|---:|---:|---:|---:|
| `R1_STT015` | ₹20,921 | ₹20,234 | ₹19,718 | ₹18,860 |
| `R2_T4_TP18` | ₹20,109 | ₹19,920 | ₹17,135 | ₹16,701 |
| **`R3_T3_TP15`** | **₹18,796** | **₹18,624** | **₹18,367** | **₹17,941** *(only -4.5% drop across 50 bps!)* |
| `R4_C1_EMASlope_TP30` | ₹21,309 | ₹20,976 | ₹20,119 | ₹19,348 |
| `E01_EMASlope_TP35` | ₹20,248 | ₹19,944 | ₹14,552 | ₹13,831 |
| `B15_Reentry_TP15` | ₹5,132 | ₹2,512 | ₹2,065 | ₹1,303 |

---

## 5. Three Explicit Winners (Clean Regular Session, `IN_OPT_2026_V1`)

1. **Highest Realistic Net-Profit Candidate:** **`B14_ATR_TP_8x`** — **`+₹23,369.98`** (`7` tr, `85.7%` WR, PF `8.59`, `Obs +₹1,222.85`, MTM DD `-₹12,493.00`).
2. **Best Risk-Adjusted Candidate (`Net / |MTM_DD|`):** **`R3_T3_TP15` (`BB20/2 10m + RC + SL15 + cut1415 + TP15`)** — **`+₹18,624.08`**, **MTM DD `-₹6,864.00` (`2.71×`)**, **`85.7%` WR**, **Top-1 = `25.9%`**, **`Dec 21–22 = +₹4,821.19`**, ultra-smooth slippage (`₹18,796 → ₹17,941`).
3. **Best Balanced / Robust Candidate:** **`R2_T4_TP18` (`BB20/2 10m + RC + SL15 + cut1415 + TP18`)** — **`+₹19,919.65`**, **MTM DD `-₹7,879.00` (`2.53×`)**, **Top-1 = `29.2%`**, **`Dec 21–22 = +₹5,819.63`**.

---

## 6. Honest `₹30,000` Verdict & Key Lessons
- **Was `₹30,000` net profit achieved?** **NO (`0 / 50` clean experiments).** Best clean real-candle result under true `2026` `0.15%` STT is **`+₹23,369.98`** (`B14_ATR_TP_8x`, short by **`₹6,630.02`**).
- **Biggest lesson #1:** The **`15:39` post-close auction bar** inflated the old `R1` headline by **`+₹3,394.50`** (`+₹23,726.52` vs true **`+₹20,332.02`**!).
- **Biggest lesson #2:** **Re-entry after TP FAILED badly** (`B15`: `+₹2,512`, `B16`: `+₹5,266`, `E04`: `+₹5,187`). One high-conviction breakout per trend flip beats afternoon churn decisively.
- **Biggest lesson #3:** **Fixed profit targets (`TP 15%` / `TP 18%`) cut true MTM drawdown sharply** (`-₹9,370/-₹12,493` → **`-₹6,864/-₹7,879`**) and cut profit concentration almost in half (`47.2%` → **`25.9%–29.2%`**).
- **Biggest lesson #4:** **Tight entry filters (`Z > 0.10`, `body >= 50%`, `BW expand`) destroyed returns** by skipping the strongest winning breakouts.
- **Statistical caveat:** `N = 6–13` trades is **NOT** statistically significant; `Dec 21–22` is previously observed validation data. Collect `20–40+` forward paper trades in shadow mode before promoting anything to `main`.
