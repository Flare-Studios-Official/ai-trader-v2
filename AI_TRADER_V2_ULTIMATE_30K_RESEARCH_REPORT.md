# AI Trader V2 — Ultimate Quantitative Research & Forensic Fix Report

**Date:** 2026-12-23  
**Mode:** PAPER TRADING ONLY (`REAL_TRADING_ENABLED = False`)  
**Status:** **Critical `> 15:29 IST` post-market candle bug FIXED on `main`; NO strategy claimed as `₹30,000+` or production-proven.**

---

## 1. The Most Important Discovery in AI Trader V2 History

Our forensic audit discovered that **Angel One's historical `ONE_MINUTE` feed contains post-market closing-auction candles at `15:38` / `15:39 IST` on 10 out of 10 recent sessions (`2026-12-08` → `2026-12-21`)** for BOTH `NIFTY` (`7,759` orig → `7,749` regular-session) and `SENSEX` (`7,759` orig → `7,749` regular-session).

Because `candles_10m.py` and `candles_15m.py` previously lacked an upper `<= 15:29 IST` boundary:
- **`2026-12-09 15:38`** flipped strategy state overnight and **silently skipped** the real losing trade **`2026-12-10 09:35` `NIFTY29DEC2626000CE` (`-₹3,643.18`, `SL_15`)**.
- **`2026-12-14 15:39`** flipped strategy state overnight and **silently skipped** the real losing trade **`2026-12-15 09:25` `NIFTY29DEC2626000CE` (`-₹3,079.76`, `SL_15`)**.
- Those two masked losses (`-₹6,722.94`) caused compounding to inflate lot sizes on `Dec 16` (`2L` instead of `1L`) and `Dec 21` (`4L` instead of `2L`), creating the illusory **`+₹23,726.52`** headline!

### Fixes Applied Directly to `backend/app/market_data/`
- `candles_10m.py`: Added `SESSION_CLOSE_MINUTES_IST = 15 * 60 + 29` (`15:29 IST`), rejecting all `< 09:15` and `> 15:29` bars + `post_close_dropped` telemetry counter.
- `candles_15m.py`: Same exact `<= 15:29 IST` session boundary + `post_close_dropped` counter.
- `backend/tests/test_session_boundary_regression.py`: Permanent regression tests reproducing the exact `2026-12-09 15:38` and `2026-12-14 15:39` phantom candles.

---

## 2. True Clean Baseline Rebuild (Strict `09:15–15:29 IST`, Dec 2026 `IN_OPT_2026_V1` Fees)

Fee schedule verified for Dec 2026: **STT sell `0.15%`** *(effective April 1, 2026)*, **NSE txn `0.03553%`**, buy stamp `0.003%`, SEBI `₹10/Cr`, GST `18%`, brokerage `₹20/order`.

| Strategy | Old Headline *(contaminated by `15:38/15:39`)* | **Clean Regular-Session Net (₹)** | Tr | WR% | PF | True MTM DD (₹) | `Dec 21–22`* (₹) | Chg % Gross |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `R1_STT010` (`0.10%` STT) | +₹23,726.52 | **+₹3,219.56** | 7 | 57.1 | 1.46 | -6,905.08 | +599.54 | 15.14% |
| `R1_STT015` (`0.15%` STT) | +₹23,633.59 | **+₹3,151.97** | 7 | 57.1 | 1.45 | -6,922.20 | +587.84 | 16.92% |
| **`T3_TP15`** | +₹21,792.15 | **+₹5,474.48** | 7 | **71.4** | 1.81 | **-4,576.00** | **+3,198.40** | 10.56% |
| `T4_TP18` | +₹23,088.35 | **+₹4,815.33** | 7 | 57.1 | 1.69 | -6,922.20 | **+3,864.02** | 11.82% |
| **`B14_ATR_TP_8x`** | +₹23,369.98 *(partial)* | **+₹6,271.17** | 7 | **71.4** | 1.93 | -6,246.50 | +587.84 | 9.37% |
| **`C1_EMASlope_TP30`** | +₹24,159.14 | **+₹8,714.71** | 8 | 62.5 | **2.09** | **-6,246.50** | +750.42 | 8.01% |
| **`CUT_0945_ATR8`** | — | **+₹13,921.53** | 4 | **100.0** | 99.9 | -6,513.00 | 0.00 | **2.97%** |

*\*`Dec 21–22` is previously observed validation data, NOT untouched OOS.*

---

## 3. Three Clean Winners (56 Experiments, `0` HTTP Calls, Paisa-Exact Reconciliation)

1. **Winner A — Highest Clean Net Profit:** **`CUT_0945_ATR8`** *(BB20/2 10m + `09:45–14:15 IST` window + `15% SL` + dynamic `8×ATR` option TP)* — **`+₹13,921.53`** (`4` tr, `100%` WR, `-₹6,513` MTM DD, `SMALL_N(4)` caveat!). Highest `>=7`-trade net winner: **`C1_EMASlope_TP30`** (**`+₹8,714.71`**, `8` tr, PF `2.09`, MTM DD `-₹6,246.50`).
2. **Winner B — Best Risk-Adjusted (`Net / |MTM_DD|`, `Obs > 0`):** **`C1_EMASlope_TP30`** (`1.40×`, `8` tr, `+₹8,714.71`) tied with **`ATR_8x_1L`** (`1.40×`, `7` tr, `+₹5,953.65`, `-₹4,246.47` MTM DD).
3. **Winner C — Most Robust (`0/10/25/50 bps` + multi-session consistency):** **`T3_TP15`** (**`+₹5,474.48`**, `71.4%` WR, **lowest MTM DD `-₹4,576.00`**, `Top1 = 58.4%`, **`Obs = +₹3,198.40`**, slippage `₹5,605 / ₹5,474 / ₹5,281 / ₹4,961`).

### Was `₹30,000` Net Profit Genuinely Achieved?
**NO (`0 / 56` clean experiments).**  
Every earlier `+₹20k–₹24k` result was materially inflated by Angel One's **`15:38`/`15:39 IST` post-market auction bars**. Honest clean regular-session net profits on `NIFTY` over 9 sessions with ₹30k starting capital are **`+₹3,152` to `+₹13,922`**, with real MTM drawdowns of **`-₹4,246` to `-₹6,922`**.

### Key Failed Hypotheses (Retained Honestly)
- **Daily signal-state reset (`DR_R1_reset`):** **`-₹5,778.44`** (`11` tr, `36.4%` WR, `-₹10,072` MTM DD) — resetting state every morning causes over-trading.
- **Donchian 10 on `10m` (`FAM_DC10_10m_opp`):** **`-₹10,549.07`** (`9` tr, `22.2%` WR, `-₹14,567` MTM DD).
- **Trailing `12%@+18%` on `ATR_8x`:** **`+₹419.41`** (`60.29%` of gross eaten by charges).

---

## 4. Promotion Status & Next Step
- **Classification:** **Research-only / Verified for shadow paper testing.** **NOT** approved for live capital or `₹30k` production claims (`N = 4–8` trades; `Dec 21–22` previously observed; free historical options data unavailable prior to `2026-12-10`).
- **What changed on `main`:** ONLY the **critical `<= 15:29 IST` session-boundary bugfix** (`candles_10m.py`, `candles_15m.py`), regression test (`test_session_boundary_regression.py`), and this report. Default production strategy config, `REAL_TRADING_ENABLED = False`, Vercel, and Supabase remain completely untouched.
