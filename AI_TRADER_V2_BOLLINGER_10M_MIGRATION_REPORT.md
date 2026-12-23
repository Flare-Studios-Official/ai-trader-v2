# AI Trader V2 — BOLLINGER_20_2_10M (`C11_BB20_10m_FC`) Migration Report

**Date:** 2026-12-23  
**Strategy ID:** `BOLLINGER_20_2_10M`  
**Strategy Version:** `bollinger-20-2-10m-v1.0.0`  
**App Version:** `2.3.0-bollinger-10m`  
**Mode:** PAPER TRADING ONLY (`REAL_TRADING_ENABLED = False`)

---

## 1. Exact Strategy Specification (`C11_BB20_10m_FC`)

- **Decision Timeframe:** Strictly completed **10-minute** candles aligned to `09:15 IST` (`[09:15..09:24]`, `[09:25..09:34]`, ..., 37 buckets/session; bar timestamp = final 1m candle timestamp inside the bucket — zero lookahead).
- **Period:** `20` strictly prior completed 10m candle closes.
- **Moving Average:** Simple Moving Average (SMA).
- **Standard Deviation:** **Population** standard deviation (`sqrt(sum((x - mean)^2) / 20)`).
- **Band Multiplier:** `2.0`.
- **Signal Logic:**
  - `close > upper` and `state != "BUY"` → `BUY` (`BUY CE`), `state = "BUY"`
  - `close < lower` and `state != "SELL"` → `SELL` (`BUY PE`, never naked shorting), `state = "SELL"`
  - Otherwise → `HOLD`
- **Position Sizing:** `full_capital` (100% of available capital above the ₹5,000 reserved capital, whole lots only, no borrowing).
- **Exits:** Opposite confirmed signal reversal or `15:20 IST` force-close (no fixed stop-loss).
- **Source Disclosure:** Independent Python brain promoted from the local 76-experiment research lab (`C11_BB20_10m_FC` in `advanced_lab_40.py`). **Not** from the original Pine Script V13 (`pine-python/Pine-script.txt`).
- **Preserved Reference Brains:** `BOLLINGER_20_2_15M`, `DONCHIAN_10_15M`, and immutable `backend/app/strategy/vendor/apexpulse.py` are completely untouched.

---

## 2. Verified 9-Session Real-Candle Benchmark (`NIFTY29DEC26`, 10 bps slippage)

| Metric | Value |
|---|---|
| Test Sessions | 9 (`2026-12-10` → `2026-12-22`) |
| Starting / Reserve Capital | ₹30,000.00 / ₹5,000.00 |
| Total Trades | 7 (`5/9` positive sessions) |
| Win Rate | 71.4% (5W / 2L) |
| Gross P&L | +₹22,352.85 |
| Statutory & Brokerage Charges (`IN_OPT_2025_V1`) | ₹750.94 |
| **Net P&L** | **+₹21,601.91** |
| Ending Balance | ₹51,601.91 |
| Profit Factor | 9.99 |
| Expectancy / Trade | ₹3,085.99 |
| Closed-Trade Max Drawdown | -₹2,124.61 |
| DEV (`Dec 10–15`) / VAL (`Dec 16–18`) / **OOS (`Dec 21–22`)** | +₹7,785.86 / +₹14,694.38 / **-₹878.33** |

### Trade-by-Trade Audit

| Date | Signal → Entry–Exit (IST) | Contract | Lots | Entry (₹) | Exit (₹) | Net P&L (₹) | MAE | MFE | Exit Reason |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| 2026-12-10 | 13:14 → 13:15–15:20 | `NIFTY29DEC2625800PE` | 1 | 251.85 | 288.51 | +2,301.89 | -3.51% | +23.37% | `FORCE_CLOSE_1520_IST` |
| 2026-12-11 | 12:24 → 12:25–15:20 | `NIFTY29DEC2625750CE` | 1 | 378.58 | 468.78 | +5,761.76 | -2.45% | +32.53% | `FORCE_CLOSE_1520_IST` |
| 2026-12-14 | 10:54 → 10:55–15:20 | `NIFTY29DEC2625850PE` | 1 | 259.01 | 255.94 | -277.79 | -7.92% | +16.04% | `FORCE_CLOSE_1520_IST` |
| 2026-12-16 | 09:24 → 09:25–15:20 | `NIFTY29DEC2625800PE` | 2 | 220.82 | 295.30 | +9,568.12 | -6.67% | +41.13% | `FORCE_CLOSE_1520_IST` |
| 2026-12-18 | 10:44 → 10:45–15:20 | `NIFTY29DEC2625700CE` | 2 | 235.18 | 275.47 | +5,126.26 | -4.33% | +24.08% | `FORCE_CLOSE_1520_IST` |
| 2026-12-21 | 09:24 → 09:25–15:20 | `NIFTY29DEC2625600PE` | 4 | 170.82 | 176.12 | +1,246.28 | -11.75% | +18.84% | `FORCE_CLOSE_1520_IST` |
| 2026-12-22 | 14:44 → 14:45–15:20 | `NIFTY29DEC2625450CE` | 4 | 183.33 | 175.67 | -2,124.61 | -13.38% | +0.12% | `FORCE_CLOSE_1520_IST` |

### Slippage Stress Test

| Slippage | Net P&L |
|---:|---:|
| 0 bps | +₹22,044.36 |
| 10 bps | +₹21,601.91 |
| 25 bps | +₹20,941.22 |
| 50 bps | +₹20,455.59 |

---

## 3. Risk & Research Caveats

- **Small sample size:** `SMALL_N(7)` trades over 9 sessions. Not statistically proven across market regimes.
- **Out-of-sample negative:** `OOS (Dec 21–22) = -₹878.33` due to the late `14:45` `2026-12-22` CE entry on 4 lots (`-₹2,124.61`).
- **Intraday open drawdown:** Worst intrabar MAE on 4 lots was `-13.38%` (`2026-12-22`).
- **Forward validation required:** Collect `20–40+` live paper sessions before considering any parameter or sizing change.
