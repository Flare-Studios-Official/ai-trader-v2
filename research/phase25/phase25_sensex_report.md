# Phase 25 — SENSEX Exact Strategy Validation Report

**Exact Strategy:** `SENSEX_ORB_10m_SL12_A15_D6` (`ORB 15m` on `10m` BFO bars, `lot_size=20`, `protected_reserve = ₹0.00`, `SL 12%`, `LCK +8% @ +18%`, `Trail A15/D6`)  
**Coverage:** **`PARTIAL / API_LIMITED`** — 17 genuine `SENSEX26D24` option tokens liquid across `2026-12-10 .. 2026-12-22`. Pre-Dec-10 only 1–3 thin strikes existed in Angel One free API; expired earlier weeklies (`26D17`, `26D10`, `26D03`) are purged from scrip master. Zero synthetic prices used.  
**Safety:** `PRODUCTION_ENABLED = False`, `REAL_TRADING_ENABLED = False`.

## Required Comparison Table

| Metric | 15 days INCLUDING Dec 22 (`2026-12-02 .. 2026-12-22`) | 15 days EXCLUDING Dec 22 (`2026-12-01 .. 2026-12-21`) |
| :--- | ---: | ---: |
| Initial capital | ₹30,000.00 | ₹30,000.00 |
| Final balance | ₹45,416.03 | ₹45,416.03 |
| Net profit | **₹15,416.03** | **₹15,416.03** |
| Dec 22 contribution | ₹0.00 | ₹0.00 |
| Trades | 5 | 5 |
| Wins | 4 | 4 |
| Losses | 1 | 1 |
| Win rate | 80.00% | 80.00% |
| Profit factor | 4.14 | 4.14 |
| Maximum drawdown | -₹9,425.07 | -₹9,425.07 |
| Profitable days | 4/15 | 4/15 |
| Average daily profit | ₹1,027.74 | ₹1,027.74 |
| LODO | 15/15 positive (₹7,961.59 .. ₹21,183.44) | 15/15 positive (₹7,961.59 .. ₹21,183.44) |
| 50 bps stress | ₹4,302.57 | ₹4,302.57 |
| 100 bps stress | ₹3,061.81 | ₹3,061.81 |
