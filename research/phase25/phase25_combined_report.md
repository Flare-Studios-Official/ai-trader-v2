# Phase 25 — Combined Shared-Lock Portfolio Report

**Configuration:** Shared `CapitalManager` (`₹30,000.00`, reserve `₹0.00`) + `SharedPositionLock` (max 1 open position systemwide, `NIFTY` priority on simultaneous signals).  
- `NIFTY`: `TRL_B16_r0_SL13_T10_20`  
- `SENSEX`: `SENSEX_ORB_10m_SL12_A15_D6`  
**Safety:** `PRODUCTION_ENABLED = False`, `REAL_TRADING_ENABLED = False`.

## Required Comparison Table

| Metric | 15 days INCLUDING Dec 22 (`2026-12-02 .. 2026-12-22`) | 15 days EXCLUDING Dec 22 (`2026-12-01 .. 2026-12-21`) |
| :--- | ---: | ---: |
| Initial capital | ₹30,000.00 | ₹30,000.00 |
| Final balance | ₹36,264.49 | ₹22,962.24 |
| Net profit | **₹6,264.49** | **-₹7,037.76** |
| Dec 22 contribution | ₹13,505.74 | ₹0.00 |
| Trades | 28 (`N=28, S=0`) | 26 (`N=26, S=0`) |
| Wins | 11 | 10 |
| Losses | 17 | 16 |
| Win rate | 39.29% | 38.46% |
| Profit factor | 1.24 | 0.73 |
| Maximum drawdown | -₹19,864.59 | -₹16,065.95 |
| Profitable days | 8/15 | 8/15 |
| Average daily profit | ₹417.63 | -₹469.18 |
| LODO | 12/15 positive (-₹7,241.25 .. ₹41,232.28) | 1/15 positive (-₹8,844.13 .. ₹9,292.92) |
| 50 bps stress | -₹2,206.58 | -₹5,350.83 |
| 100 bps stress | -₹4,106.95 | -₹10,017.83 |
