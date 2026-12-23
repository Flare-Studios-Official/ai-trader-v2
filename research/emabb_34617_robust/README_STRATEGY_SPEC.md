# EMABB_10M_RC_RES2K_SL15_LCK18_08_TP40_V1 — Immutable Reference Specification

**Status:** `RESEARCH_REFERENCE_ONLY` (`PRODUCTION_ENABLED = False`, `REAL_TRADING_ENABLED = False`).  
**DO NOT** activate automatically as the live/production default strategy.

## Strategy Definition
- **Market / Timeframe:** `NIFTY`, `10-minute` IST-aligned regular-session bars (`09:15–15:29 IST`, final 1m bar timestamp).
- **Signal:** Union of causal `EMA(5/13)` crossover and `BB(20, 1.8)` breakout filtered by `EMA20[i] > EMA20[i-2]` (BUY) / `<` (SELL).
- **Capital / Sizing:** `₹30,000` start, `₹2,000` protected reserve, whole lots, realized-profit compounding only (no borrowing, no unrealized profits).
- **Exit Engine:** `15%` SL (checked BEFORE TP intrabar) | **Dynamic profit lock: once peak `>= +18%`, lock SL at `+8%`** | `40%` TP | `15:20 IST` force close | `daily_state_reset = True`.
- **Fees:** `IN_OPT_2026_V1` (`0.15%` sell STT, `0.03553%` NSE txn, `0.003%` stamp, `₹10/Cr` SEBI, `18%` GST, `₹20/order`).

## Verified Phase 16 Benchmark (`Dec 10–22, 2026`, `27` cached `NIFTY29DEC26` tokens)
| Metric | Original `ORIG_EMA_BB_10m_TP40` | **`EMABB_10M_RC_RES2K_SL15_LCK18_08_TP40_V1`** |
|---|---:|---:|
| Trades / Win Rate | 18 / 44.4% | **18 / 55.6%** |
| Profitable Days | 6/9 | **7/9** |
| Net @ `0 bps` | +₹35,909.50 | +₹35,232.00 |
| **Net @ `10 bps`** | +₹35,213.53 | **+₹34,617.20 (98.3% retained)** |
| Net @ `25 bps` | +₹32,354.70 | +₹31,524.90 |
| **Net @ `50 bps`** | +₹11,242.70 | **+₹21,436.30 (+₹10,193.60)** |
| **True MTM Drawdown** | -₹14,916.30 | **-₹9,906.00 (-33.6%)** |
| **Return / MTM Ratio** | 2.36× | **3.49×** |

## Honest Caveat
9 sessions (`18` trades) is still too small for live capital. Use for **shadow paper testing only**.
