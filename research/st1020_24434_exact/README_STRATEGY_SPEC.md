# ST1020_10M_RC_RES2K_SL15_TP18_V1 — Immutable Reference Specification

**Status:** `RESEARCH_REFERENCE_ONLY` (`PRODUCTION_ENABLED = False`, `REAL_TRADING_ENABLED = False`).  
**DO NOT** activate automatically as the live/production default strategy.

## 1. Strategy Definition
- **Market:** `NIFTY` (NSE index underlying, NFO near-ATM `NIFTY29DEC26` option contract)
- **Timeframe:** `10-minute` IST-aligned regular-session candles (`09:15–15:29 IST`, timestamp = final 1m bar in bucket)
- **Signal:** Supertrend(`atr_period = 10`, `multiplier = 2.0`, SMA-ATR) direction flip (`BUY` → buy CE, `SELL` → buy PE)
- **State reset:** `daily_state_reset = True`
- **Entry window:** `09:15–14:45 IST`, next-bar-open fill strictly after signal confirmation
- **Stop-loss / Take-profit:** `15%` SL (checked BEFORE TP if both hit in same 1m bar) / `18%` TP
- **Force close:** `15:20 IST` (no overnight positions)
- **Capital & Sizing:** `₹30,000` starting capital, `₹2,000` protected reserve, whole lots only, **realized-profit compounding** (never unrealized, never borrowing)
- **Fees:** `IN_OPT_2026_V1` (`0.15%` sell STT, `0.03553%` NSE txn, `0.003%` stamp, `₹10/Cr` SEBI, `18%` GST, `₹20/order` brokerage)

## 2. Exact Phase 13 → Phase 14 Bridge (`+₹14,284.20 → +₹24,434.37`)
All **10 trades** (`entry_time`, `exit_time`, `symbol`, `entry_px`, `exit_px`, `7W / 3L`, `70.0%` WR) are identical. The entire **`+₹10,150.17`** difference comes solely from whole-lot realized-profit compounding with a `₹2,000` reserve:

| Variant | Reserve | Net (₹) | PF | True MTM DD (₹) | Max Lots | Charges (₹) | `50 bps` Net (₹) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Phase 13 `ST_10_20_10m_TP18` (`1L`) | ₹5,000 | +14,284.20 | 4.19 | -5,470.48 | 1 | 923.85 | +13,291.90 |
| Phase 14 `ST1020_10m__SZ_res5k_rc` | ₹5,000 | +22,453.07 | **4.44** | -9,036.70 | 3 | 1,143.88 | **+20,997.40** |
| **Phase 14 `ST1020_10m__SZ_res2k_rc`** | **₹2,000** | **+24,434.37** | 3.54 | -12,844.80 | 4 | 1,296.53 | +17,642.67 |

## 3. Verified Slippage Sensitivity (`IN_OPT_2026_V1`)
| Slippage | Net P&L (₹) | True MTM DD (₹) | PF | `Dec 21–22`* (₹) |
|---:|---:|---:|---:|---:|
| `0 bps` | +24,853.61 | -12,660.31 | 3.63 | +7,819.49 |
| **`10 bps`** | **+24,434.37** | **-12,844.80** | **3.54** | **+7,775.26** |
| `25 bps` | +18,717.46 | -13,159.86 | 2.89 | +5,768.92 |
| `50 bps` | +17,642.67 | -13,707.40 | 2.70 | +5,685.04 |

*\*`Dec 21–22` is previously observed validation data, not untouched OOS.*

## 4. Exact Verified Trade Ledger (`10 bps` slippage)
| Date | In → Out | Symbol | Lots | Notional (₹) | Net (₹) | Reason | Balance After (₹) |
|---|---|---|---:|---:|---:|---|---:|
| `2026-12-10` | `09:55 → 14:01` | `NIFTY29DEC2625900PE` | 1 | 18,686.85 | +3,243.73 | `TP_18` | 33,243.73 |
| `2026-12-11` | `09:45 → 12:48` | `NIFTY29DEC2625700CE` | 1 | 25,050.35 | +4,364.60 | `TP_18` | 37,608.33 |
| `2026-12-14` | `10:45 → 12:12` | `NIFTY29DEC2625900PE` | 2 | 35,499.10 | +6,204.35 | `TP_18` | 43,812.68 |
| `2026-12-14` | `12:45 → 15:20` | `NIFTY29DEC2625900CE` | 1 | 21,442.20 | -1,278.12 | `FORCE_CLOSE_1520` | 42,534.56 |
| `2026-12-15` | `09:45 → 09:54` | `NIFTY29DEC2625900PE` | 2 | 32,272.50 | +5,637.19 | `TP_18` | 48,171.75 |
| `2026-12-15` | `12:35 → 14:55` | `NIFTY29DEC2625950CE` | 2 | 40,892.80 | -2,156.57 | `REV_SELL` | 46,015.18 |
| `2026-12-17` | `11:55 → 15:20` | `NIFTY29DEC2625600CE` | 2 | 36,150.40 | +1,168.49 | `FORCE_CLOSE_1520` | 47,183.67 |
| `2026-12-18` | `09:25 → 09:55` | `NIFTY29DEC2625550PE` | 3 | 40,132.95 | -6,183.52 | `SL` | 41,000.15 |
| `2026-12-18` | `10:25 → 11:04` | `NIFTY29DEC2625650CE` | 2 | 32,396.00 | +5,658.96 | `TP_18` | 46,659.11 |
| `2026-12-21` | `09:25 → 10:22` | `NIFTY29DEC2625600PE` | 4 | 44,413.20 | +7,775.26 | `TP_18` | 54,434.37 |

## 5. Honest Caveats
- Sample size is only **10 trades across 9 sessions** (`Dec 10–22, 2026`). Do **not** deploy real capital based on this backtest alone.
- The **`₹5,000` reserve variant (`ST1020_10m__SZ_res5k_rc`)** has higher PF (`4.44` vs `3.54`), `30%` lower MTM drawdown (`-₹9,036.70` vs `-₹12,844.80`), `7/7` profitable active days, and outperforms at `50 bps` slippage (`+₹20,997.40` vs `+₹17,642.67`).
