# Archived Immutable Reference: `BB20_2_10M_RC_SL15_CUT1415_V1` (+₹23,726.52)

**Branch:** `research/bb20-23726-exact` (branched from `main` @ `07d5d7be719ba7a43fe22422bf86f44dabe95009`)  
**Status:** **IMMUTABLE EXPERIMENTAL REFERENCE — NOT merged to `main`, NOT deployed.**  
**Mode:** Paper-trading only (`REAL_TRADING_ENABLED = False`).

---

## 1. Source Provenance & SHA-256 Manifest

| File | SHA-256 |
|---|---|
| `validate_23726_brain.py` | `3307F16BD90B0118F7D0F1A77D80DF0D7BEAE0A016BB185497C6096AC9BB0854` |
| `validate_23726_results.json` | `BE264F84CF58C87C405E4B988406744720014B702C055F99BC263586A8072962` |

*Raw Angel One historical candle caches are intentionally NOT committed.* Reproducibility requires real Angel One `NIFTY` 1m underlying (`2026-11-23` → `2026-12-22`, `7,759` bars) and `NIFTY29DEC26` 1m option candles (`2026-12-10` → `2026-12-22`).

---

## 2. Exact Strategy Rules (Unchanged)

- **Strategy ID:** `BB20_2_10M_RC_SL15_CUT1415_V1` (variant `E_RC_sl15_cut1415`)
- **Signal Brain:** `Bollinger20x2x10mBrain` — SMA(20), **population** std dev, multiplier `2.0`, strictly completed `10m` candles anchored at `09:15 IST`.
- **Entry Execution:** Next eligible real `1m` option bar `open` strictly after signal candle close + `10 bps` BUY slippage.
- **Entry Cutoff:** `<= 14:15 IST` (inclusive, checked against signal candle IST hour/minute).
- **Stop-Loss:** `15%` below `entry_px`; realistic gap-through fill (`if bar.open <= stop_px` → `bar.open`, else `if bar.low <= stop_px` → `stop_px`), then `10 bps` SELL slippage.
- **Position Sizing:** Realized-profit compounding (`base = 30,000 - 5,000 = ₹25,000`, `budget = min(available, max(0, base + cumulative_realized_pnl))`), whole lots only, never borrows, never uses unrealized gains.
- **End-of-Day Exit:** `15:20 IST` force-close (no overnight positions).
- **Fee Schedule:** `IN_OPT_2025_V1` (note: post-April 2026 STT revision raises sell-side STT from `0.10%` to `0.15%`; archived figure uses `0.10%` verbatim and supplementary lab stress-tests `0.15%`).

---

## 3. Verified 6-Trade Ledger & Running Account Balance

Starting Balance: **₹30,000.00** (Protected Reserve: **₹5,000.00**)

| # | Date | Sig → Entry–Exit (IST) | Contract | Lots / Qty | Entry (₹) | 15% SL (₹) | Exit (₹) | Gross (₹) | Charges (₹) | Net P&L (₹) | Running Balance (₹) | MAE | MFE |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2026-12-10 | 13:14 → 13:15–15:20 | `NIFTY29DEC2625800PE` | 1 / 65 | 251.85 | 214.07 | 288.51 | +2,382.90 | 81.01 | +2,301.89 | 32,301.89 | -3.51% | +23.37% |
| 2 | 2026-12-11 | 12:24 → 12:25–15:20 | `NIFTY29DEC2625750CE` | 1 / 65 | 378.58 | 321.79 | 468.78 | +5,863.00 | 101.24 | +5,761.76 | 38,063.65 | -2.45% | +32.53% |
| 3 | 2026-12-14 | 10:54 → 10:55–15:20 | `NIFTY29DEC2625850PE` | 1 / 65 | 259.01 | 220.16 | 255.94 | -199.55 | 78.24 | -277.79 | 37,785.86 | -7.92% | +16.04% |
| 4 | 2026-12-16 | 09:24 → 09:25–15:20 | `NIFTY29DEC2625800PE` | 2 / 130 | 220.82 | 187.70 | 295.30 | +9,682.40 | 114.28 | +9,568.12 | 47,353.98 | -6.67% | +41.13% |
| 5 | 2026-12-18 | 10:44 → 10:45–15:20 | `NIFTY29DEC2625700CE` | 2 / 130 | 235.18 | 199.90 | 275.47 | +5,237.70 | 111.44 | +5,126.26 | 52,480.24 | -4.33% | +24.08% |
| 6 | 2026-12-21 | 09:24 → 09:25–15:20 | `NIFTY29DEC2625600PE` | 4 / 260 | 170.82 | 145.20 | 176.12 | +1,378.00 | 131.72 | +1,246.28 | **53,726.52** | -11.75% | +18.84% |

- **Total Gross P&L:** +₹24,344.45
- **Total Charges:** ₹617.93
- **Total Net P&L:** **+₹23,726.52**
- **Win Rate:** 83.3% (5W / 1L)
- **Profit Factor:** 86.41 *(artifact of 1 tiny -₹277.79 loss across 6 trades)*
- **Closed-Trade Max Drawdown:** -₹277.79
- **Stop-Loss Hits / Gap-Throughs:** `0 / 0`
- **DEV (`Dec 10–15`) / VAL (`Dec 16–18`) / Previously Observed `Dec 21–22`:** +₹7,785.86 / +₹14,694.38 / +₹1,246.28

---

## 4. Slippage Sensitivity (`0 / 10 / 25 / 50 bps`)

| Slippage | Net P&L (₹) |
|---:|---:|
| 0 bps | +24,075 |
| 10 bps | +23,727 |
| 25 bps | +23,206 |
| 50 bps | +22,342 |

---

## 5. Known Limitations & Honest Warnings

1. **Sample size is only 6 trades.** Not statistically significant.
2. **The 15% SL did NOT trigger** on any of the 6 `NIFTY` trades. On `SENSEX 15m`, the same `15% SL + FC` triggered twice and dropped OOS to `-₹4,221.15`.
3. **`Dec 21–22` is no longer untouched OOS** — it has been repeatedly inspected across prior labs.
4. **2026 STT revision:** Indian STT on option sales increased from `0.10%` → `0.15%` effective April 1, 2026; this archived benchmark preserves `IN_OPT_2025_V1` (`0.10%`) verbatim.
