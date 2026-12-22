# AI Trader V2 — Profitability & Execution Forensic Report (`2026-12-22`)

## 1. Executive Summary
This forensic audit investigates the real, zero-synthetic `2026-12-22` historical replays persisted in Supabase V2 (`xuuqwhgckjjzuxfhqtlu`):
- **NIFTY (`2026-12-22`, 0-DTE expiry):** 16 trades (`2W/14L`), Gross `₹-23,795.20`, Charges `₹1,065.98`, Net **`₹-24,861.18`**, Ending `₹5,138.82`, Peak-to-Trough Max DD **`₹-34,786.43`**.
- **SENSEX (`2026-12-22`, 2-DTE expiry `2026-12-24`):** 21 trades (`6W/15L`), Gross `₹-8,416.00`, Charges `₹1,559.67`, Net **`₹-9,975.67`**, Ending `₹20,024.33`, Peak-to-Trough Max DD **`₹-12,739.06`**.

**Primary Findings (100% Evidence-Backed):**
1. **Accounting & Drawdown Math Are CORRECT (`VERIFIED`).** NIFTY's `-₹34,786.43` drawdown is **NOT** a double-counting bug. Equity peaked at **`₹39,925.25`** after `T06` (`+₹25,665.49`), then dropped to **`₹5,138.82`** at `T16` (`₹5,138.82 - ₹39,925.25 = -₹34,786.43`).
2. **SENSEX `100.27%` Coverage Is NOT Missing Data (`VERIFIED`).** Angel One returned **376 real 1m candles (`09:15 → 15:30` inclusive)**, while `ExchangeCalendar` expects **375 bars (`09:15 → 15:29`)**: `376 / 375 = 100.27%`.
3. **#1 Root Cause of Catastrophic Loss = Full-Capital Dynamic Compounding on Cheap 0-DTE Options (`CONFIRMED`).**
   - On NIFTY (`2026-12-22`), **exact same signals & fills** with **Fixed 1-lot sizing** produced **`+₹2,104.97` (Max DD `-₹4,232.46`)** vs **`-₹24,861.18` (Max DD `-₹34,786.43`)** with dynamic compounding — a **`₹26,966.15` swing from lot sizing alone!**
   - After `T06` raised equity to `₹39,925.25`, full-capital sizing bought **16–17 lots (`1,040–1,105 qty`)** of cheap `₹24–₹32` 0-DTE options directly into afternoon chop (`T07`/`T08`), losing **`-₹19,823.59`** in 29 minutes.
   - On SENSEX (`2026-12-22`), Fixed 1-lot sizing cut net loss from **`-₹9,975.67` → `-₹3,012.79`** and Max DD from **`-₹12,739.06` → `-₹4,687.72`** (~65% reduction).
4. **#2 Loss Driver = Opening 3-Minute Whipsaw (`09:16 → 09:19 IST`, `CONFIRMED`).**
   - NIFTY `T01`: **`-₹13,172.54`** (`MAE = -36.86`, `MFE = +2.64`).
   - SENSEX `T01`: **`-₹8,219.10`** (`MAE = -136.51`, `MFE = +0.19`).
   - Combined opening 3-minute loss: **`-₹21,391.64`**.
5. **#3 Loss Driver = Full-Reversal Exits Give Back Large MFE (`CONFIRMED`).**
   - Multiple losing NIFTY trades reached substantial favourable excursion before reversing: `T05` (`MFE +20.16`, closed `-6.62`), `T09` (`MFE +15.41`, closed `-6.02`), `T11` (`MFE +16.01`, closed `-4.28`), `T13` (`MFE +32.52`, closed `-3.05`).

---

## 2. Trade-by-Trade Audit — NIFTY (`2026-12-22`, 0-DTE, Avg Hold: `20.4m`)
*Peak Equity: `₹39,925.25` (after T06) | Trough: `₹5,138.82` (after T16) | Max DD: `₹-34,786.43`*

| # | IST Time | Hold | Contract | Lots (Qty) | Entry→Exit | Net P&L (₹) | Equity (₹) | DD (₹) | MAE (px) | MFE (px) |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| T01 | 09:16→09:19 | 3m | `NIFTY22DEC2625600CE` | 6 (390) | 60.36→26.77 | -13,172.54 | 16,827.46 | -13,172.54 | -36.86 | +2.64 |
| T02 | 09:19→10:27 | 68m | `NIFTY22DEC2625500PE` | 3 (195) | 48.40→71.83 | +4,497.63 | 21,325.09 | -8,674.91 | -4.40 | +53.60 |
| T03 | 10:27→10:31 | 4m | `NIFTY22DEC2625450CE` | 5 (325) | 49.75→39.01 | -3,562.82 | 17,762.27 | -12,237.73 | -13.25 | +2.80 |
| T04 | 10:31→10:43 | 12m | `NIFTY22DEC2625400PE` | 6 (390) | 28.28→22.93 | -2,151.25 | 15,611.02 | -14,388.98 | -6.28 | +7.62 |
| T05 | 10:43→11:06 | 23m | `NIFTY22DEC2625450CE` | 3 (195) | 41.34→34.72 | -1,351.26 | 14,259.76 | -15,740.24 | -7.24 | +20.16 |
| T06 | 11:06→12:50 | 104m | `NIFTY22DEC2625450PE` | 3 (195) | 44.74→176.87 | **+25,665.49** | **39,925.25** | **0.00** | -4.94 | +162.61 |
| T07 | 12:50→13:11 | 21m | `NIFTY22DEC2625300CE` | **16 (1040)** | 32.23→25.22 | -7,389.61 | 32,535.64 | -7,389.61 | -8.88 | +6.27 |
| T08 | 13:11→13:19 | 8m | `NIFTY22DEC2625250PE` | **17 (1105)** | 24.52→13.34 | -12,433.98 | 20,101.66 | -19,823.59 | -13.92 | +4.18 |
| T09 | 13:19→13:25 | 6m | `NIFTY22DEC2625300CE` | 6 (390) | 36.59→30.57 | -2,418.20 | 17,683.46 | -22,241.79 | -9.99 | +15.41 |
| T10 | 13:25→13:28 | 3m | `NIFTY22DEC2625300PE` | 6 (390) | 31.13→19.83 | -4,470.53 | 13,212.93 | -26,712.32 | -15.13 | +4.67 |
| T11 | 13:28→13:40 | 12m | `NIFTY22DEC2625300CE` | 2 (130) | 43.49→39.21 | -613.34 | 12,599.59 | -27,325.66 | -7.39 | +16.01 |
| T12 | 13:40→13:46 | 6m | `NIFTY22DEC2625300PE` | 6 (390) | 17.17→8.49 | -3,440.06 | 9,159.53 | -30,765.72 | -9.92 | +0.38 |
| T13 | 13:46→14:18 | 32m | `NIFTY22DEC2625350CE` | 2 (130) | 26.23→23.18 | -449.46 | 8,710.07 | -31,215.18 | -6.73 | +32.52 |
| T14 | 14:18→14:27 | 9m | `NIFTY22DEC2625350PE` | 4 (260) | 13.16→7.24 | -1,590.58 | 7,119.49 | -32,805.76 | -7.01 | +5.34 |
| T15 | 15:04→15:13 | 9m | `NIFTY22DEC2625400PE` | 5 (325) | 5.61→0.35 | -1,757.67 | 5,361.82 | -34,563.43 | -5.31 | +0.54 |
| T16 | 15:13→15:20 | 7m | `NIFTY22DEC2625450CE` | 6 (390) | 0.75→0.30 | -223.00 | **5,138.82** | **-34,786.43** | -0.60 | +0.90 |

*(1 signal skipped cleanly by broker: `ENTRY_SKIPPED:NIFTY22DEC2625350CE:INSUFFICIENT_AVAILABLE_CAPITAL`.)*

---

## 3. Trade-by-Trade Audit — SENSEX (`2026-12-22`, 2-DTE, Avg Hold: `17.3m`)
*Peak Equity: `₹32,763.39` (after T08) | Trough: `₹20,024.33` (after T21) | Max DD: `₹-12,739.06`*

| # | IST Time | Hold | Contract | Lots (Qty) | Entry→Exit | Net P&L (₹) | Equity (₹) | DD (₹) | MAE (px) | MFE (px) |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| T01 | 09:16→09:19 | 3m | `SENSEX26D2483400CE` | 3 (60) | 414.71→279.07 | -8,219.10 | 21,780.90 | -8,219.10 | -136.51 | +0.19 |
| T02 | 09:19→10:27 | 68m | `SENSEX26D2483000PE` | 2 (40) | 361.06→399.70 | +1,470.27 | 23,251.17 | -6,748.83 | -32.16 | +118.84 |
| T03 | 10:27→10:31 | 4m | `SENSEX26D2482800CE` | 1 (20) | 486.89→446.25 | -876.39 | 22,374.78 | -7,625.22 | -46.89 | +5.11 |
| T04 | 10:31→10:47 | 16m | `SENSEX26D2482800PE` | 2 (40) | 341.49→283.87 | -2,373.38 | 20,001.40 | -9,998.60 | -62.19 | +25.01 |
| T05 | 10:47→10:54 | 7m | `SENSEX26D2482800CE` | 1 (20) | 490.44→462.64 | -620.08 | 19,381.32 | -10,618.68 | -32.14 | +23.01 |
| T06 | 10:54→11:58 | 64m | `SENSEX26D2482800PE` | 2 (40) | 300.90→455.09 | +6,090.20 | 25,471.52 | -4,528.48 | -27.20 | +170.40 |
| T07 | 11:58→12:03 | 5m | `SENSEX26D2482600CE` | 2 (40) | 417.62→396.60 | -916.90 | 24,554.62 | -5,445.38 | -26.62 | +2.03 |
| T08 | 12:03→12:51 | 48m | `SENSEX26D2482500PE` | 3 (60) | 321.77→460.14 | **+8,208.77** | **32,763.39** | **0.00** | -9.87 | +228.88 |
| T09 | 12:51→12:59 | 8m | `SENSEX26D2482300CE` | 3 (60) | 421.12→395.20 | -1,645.71 | 31,117.68 | -1,645.71 | -31.87 | +2.78 |
| T10 | 12:59→13:03 | 4m | `SENSEX26D2482200PE` | 4 (80) | 322.32→289.76 | -2,694.78 | 28,422.90 | -4,340.49 | -40.37 | +0.28 |
| T11 | 13:03→13:11 | 8m | `SENSEX26D2482300CE` | 2 (40) | 425.02→392.91 | -1,360.43 | 27,062.47 | -5,700.92 | -38.62 | 0.00 |
| T12 | 13:11→13:18 | 7m | `SENSEX26D2482200PE` | 3 (60) | 327.53→297.90 | -1,857.90 | 25,204.57 | -7,558.82 | -52.03 | +17.12 |
| T13 | 13:18→13:26 | 8m | `SENSEX26D2482300CE` | 2 (40) | 412.26→420.63 | +257.45 | 25,462.02 | -7,301.37 | -5.11 | +61.59 |
| T14 | 13:26→13:28 | 2m | `SENSEX26D2482300PE` | 3 (60) | 324.77→287.31 | -2,326.74 | 23,135.28 | -9,628.11 | -51.77 | +0.73 |
| T15 | 13:28→13:40 | 12m | `SENSEX26D2482400CE` | 2 (40) | 405.25→394.90 | -489.81 | 22,645.47 | -10,117.92 | -16.05 | +36.40 |
| T16 | 13:40→13:46 | 6m | `SENSEX26D2482400PE` | 2 (40) | 334.33→284.72 | -2,052.91 | 20,592.56 | -12,170.83 | -60.23 | +1.07 |
| T17 | 13:46→14:16 | 30m | `SENSEX26D2482400CE` | 1 (20) | 446.90→504.54 | +1,087.93 | 21,680.49 | -11,082.90 | -14.60 | +115.50 |
| T18 | 14:16→14:27 | 11m | `SENSEX26D2482500PE` | 2 (40) | 292.29→268.83 | -1,005.33 | 20,675.16 | -12,088.23 | -25.99 | +26.31 |
| T19 | 14:27→15:04 | 37m | `SENSEX26D2482600CE` | 1 (20) | 410.01→478.42 | +1,304.34 | 21,979.50 | -10,783.89 | -16.21 | +179.99 |
| T20 | 15:04→15:13 | 9m | `SENSEX26D2482700PE` | 2 (40) | 287.19→245.95 | -1,715.18 | 20,264.32 | -12,499.07 | -42.29 | 0.00 |
| T21 | 15:13→15:20 | 7m | `SENSEX26D2482800CE` | 1 (20) | 412.61→403.70 | -239.99 | **20,024.33** | **-12,739.06** | -23.31 | +3.34 |

---

## 4. Controlled Offline Experiments (`2026-12-22`, Cached Real Candles, Zero API Calls)

| Variant | NIFTY Trades / WR | NIFTY Net (₹) | NIFTY Max DD (₹) | SENSEX Trades / WR | SENSEX Net (₹) | SENSEX Max DD (₹) |
|---|---:|---:|---:|---:|---:|---:|
| `slippage_0bps` | 16 / 12.50% | -24,854.56 | -34,943.54 | 21 / 28.57% | -10,163.14 | -13,170.83 |
| **`slippage_10bps` (baseline)** | 16 / 12.50% | -24,861.18 | -34,786.43 | 21 / 28.57% | -9,975.67 | -12,739.06 |
| `slippage_25bps` | 16 / 12.50% | -24,928.10 | -34,606.50 | 21 / 28.57% | -11,643.76 | -11,643.76 |
| `slippage_50bps` | 17 / 17.65% | -24,929.26 | -34,562.55 | 21 / 28.57% | -10,644.57 | -14,306.20 |
| `cutoff_5m` | 16 / 12.50% | -24,861.18 | -34,786.43 | 21 / 28.57% | -9,975.67 | -12,739.06 |
| `cutoff_15m` | 15 / 13.33% | -24,638.18 | -34,563.43 | 20 / 30.00% | -9,735.68 | -12,499.07 |
| `cutoff_30m` | 14 / 14.29% | -22,880.51 | -32,805.76 | 19 / 31.58% | -8,020.50 | -12,170.83 |
| `cutoff_60m` | 14 / 14.29% | -22,880.51 | -32,805.76 | 18 / 27.78% | -9,324.84 | -12,170.83 |
| `same_bar_v0` | 16 / 12.50% | -24,941.42 | -34,734.04 | 21 / 28.57% | -8,667.42 | -12,378.40 |
| **`fixed_1_lot` (diagnostic)** | **16 / 12.50%** | **+2,104.97** | **-4,232.46** | **21 / 28.57%** | **-3,012.79** | **-4,687.72** |

*Important note:* `fixed_1_lot` is **NOT** deployed as the new default — it is a single-session forensic proof showing that position sizing (full-capital compounding into cheap 0-DTE options) amplified losses dramatically. Multi-session out-of-sample testing (20–40 sessions) is required before changing any production sizing/exit rule.

---

## 5. Pine Script vs Python Parity Audit
- **Original Pine source present:** `pine-python/Pine-script.txt` (491 lines, `//@version=6`, `ApexPulse V13 — 1M Complete`).
- **Vendored copy identity:** `pine-python/apexpulse.py` == `backend/app/strategy/vendor/apexpulse.py` (`SHA-256: BBD306B0D8ABD3E29E5AD1AB06F97E2EAEBA5021C63FAFAA3BC6B528520C80A9`).
- **Input defaults verified identical:** `autoMarket=true`, `lockOnClose=true`, `useAdaptive=true`, `manualAtrLen=10`, `manualFactor=2.1`, `fastEmaLen=9`, `slowEmaLen=21`, `trendEmaLen=50`, `pivotLen=4`, `wallLookback=15`, `minQualityShow=0`, `blockExhaustLbl=false`, `blockChopLbl=false`.
- **Internal test suite:** `pine-python/test_apexpulse.py` (**41 passed, 0 failed**).
- **Exact status:** **`NOT VERIFIED`** for full candle-by-candle TradingView CSV parity — requires exporting `pine_debug_part1.pine` & `pine_debug_part2.pine` CSVs from TradingView and running `parity_test.py --csv part1.csv part2.csv --probe` (to resolve pivot tie rule `L1`, `request.security` lag `L2`, and start-bar seeding `L5`).

---

## 6. Deployment & Website Connection Status
- **Vercel (`list_projects`):** Only the **old** `ai-trader` project (`prj_d68VYjACunJ5ihMLPvnv3YB1hZ88`) exists.
- **`ai-trader-v2` backend:** Not deployed yet (`engine_heartbeats = 0`, `VITE_API_BASE_URL` unset in GitHub Pages).
- **Free deployment architecture:**
  - API: `render.yaml` free web service (`ai-trader-v2-api`, sleeps when idle) OR separate Vercel Python project for `api/index.py` (serverless, no persistent worker).
  - Continuous 7-second worker: `backend/Dockerfile` (`CMD ["python", "worker.py"]`) requires a persistent always-on container host (cannot run on Vercel Hobby or Render free web).

---

## Final Status Scorecard
- **BACKEND DEPLOYMENT: BLOCKED** (Not yet deployed; only old V1 `ai-trader` exists on Vercel; ₹0/month free-tier limitation for 7s worker)
- **WEBSITE CONNECTION: BLOCKED** (`VITE_API_BASE_URL` unset until V2 backend URL exists)
- **PINE/PYTHON PARITY: NOT VERIFIED** (Source present & byte-matched to vendor; TradingView debug CSV export required for candle-by-candle proof)
- **LOSS ROOT CAUSE: CONFIRMED** (Full-capital inverse-volatility compounding into cheap 0-DTE options + opening `09:16→09:19` whipsaw + MFE giveback on reversal exits)
- **ACCOUNTING ACCURACY: VERIFIED** (NIFTY `-₹34,786.43` DD = exact `₹5,138.82 - ₹39,925.25`; SENSEX `100.27%` = `376/375` real bars incl. `15:30`; Supabase SQL sums match to the paisa)
- **PROFITABILITY: NOT DEMONSTRATED** (Requires 20–40 out-of-sample sessions before adopting any sizing/cutoff/exit variant)
