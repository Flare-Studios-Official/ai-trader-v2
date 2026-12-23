# Phase 25 — NIFTY Exact Strategy Validation Report

**Exact Strategy:** `TRL_B16_r0_SL13_T10_20` (`EMA(5/13) + BB(16, 1.8)`, `10m` NSE bars, `protected_reserve = ₹0.00`, `SL 13%`, `LCK +8% @ +18%`, `Trail 10% @ +20%`)  
**Coverage:** **COMPLETE** — **27/27 genuine `NIFTY29DEC26` option tokens on all 16 trading days (`2026-12-01 .. 2026-12-22`)**, zero synthetic prices.  
**Safety:** `PRODUCTION_ENABLED = False`, `REAL_TRADING_ENABLED = False`.

## Required Comparison Table

| Metric | 15 days INCLUDING Dec 22 (`2026-12-02 .. 2026-12-22`) | 15 days EXCLUDING Dec 22 (`2026-12-01 .. 2026-12-21`) |
| :--- | ---: | ---: |
| Initial capital | ₹30,000.00 | ₹30,000.00 |
| Final balance | ₹36,264.49 | ₹22,962.24 |
| Net profit | **₹6,264.49** | **-₹7,037.76** |
| Dec 22 contribution | ₹13,505.74 | ₹0.00 |
| Trades | 28 | 26 |
| Wins | 11 | 10 |
| Losses | 17 | 16 |
| Win rate | 39.29% | 38.46% |
| Profit factor | 1.24 | 0.73 |
| Maximum drawdown | -₹19,864.59 | -₹16,065.95 |
| Profitable days | 8/15 | 8/15 |
| Average daily profit | ₹417.63 | -₹469.18 |
| LODO | 12/15 positive (-₹7,241.25 .. ₹40,894.72) | 0/15 positive (-₹10,113.48 .. -₹2,260.94) |
| 50 bps stress | -₹2,206.58 | -₹5,350.83 |
| 100 bps stress | -₹4,106.95 | -₹11,020.01 |

## Key Finding (Out-of-Sample Warning)
When evaluated on **15 genuine trading sessions**, `TRL_B16_r0_SL13_T10_20` fails badly in the unseen pre-Dec-10 week (`2026-12-01: -₹4,984.70`, `2026-12-04: -₹6,611.58`, `2026-12-09: -₹2,636.81`).
- Excluding Dec 22, net P&L is **`-₹7,037.76`** with **`0/15` LODO runs positive**.
- Including Dec 22, **Dec 22 accounts for `+₹13,505.74` (215.6% of total net profit)**; the other 14 days combined lost `-₹7,241.25`.
