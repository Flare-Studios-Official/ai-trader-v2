# Phase 25 — Final Exact Strategy Validation Report (NIFTY + SENSEX)

**Status:** `RESEARCH_ONLY` | **`PRODUCTION_ENABLED = False`** | **`REAL_TRADING_ENABLED = False`**  
**Evaluation Windows (Actual NSE/BSE Trading Sessions — Weekends & Holidays Excluded):**
- **15d INCLUDING Dec 22:** `2026-12-02 .. 2026-12-22` (15 sessions)
- **15d EXCLUDING Dec 22:** `2026-12-01 .. 2026-12-21` (15 sessions)

## 1. Exact Strategies Tested (Zero Modifications)
- **NIFTY:** `TRL_B16_r0_SL13_T10_20` (`research/emabb_43649_trail_v1/emabb_10m_b16_fullbal_r2k_sl13_trl10_20_v1.py`, `protected_reserve = ₹0.00`).
- **SENSEX:** `SENSEX_ORB_10m_SL12_A15_D6` (`brains/sensex_brain.py`, `ORB 15m` on `10m` BFO bars, `lot_size = 20`).

## 2. Historical Data Expansion & Coverage
- **NIFTY (`NIFTY29DEC26`):** Expanded to **complete 16-day genuine coverage** (`27/27` tokens across every session `2026-12-01 .. 2026-12-22`). Zero synthetic prices.
- **SENSEX (`SENSEX26D24`):** **`PARTIAL / API_LIMITED`** (`17` tokens liquid on `2026-12-10 .. 2026-12-22`; only `1–3` thin strikes before `2026-12-10`; expired earlier weeklies purged from Angel One scrip master). Zero synthetic prices.

## 3. Side-by-Side Executive Summary

| Portfolio | 15d INCL Dec 22 Net (`Dec 22`) | 15d EXCL Dec 22 Net | WR (INCL / EXCL) | PF (INCL / EXCL) | LODO (INCL / EXCL) | 100 bps (INCL / EXCL) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **NIFTY** (`TRL_B16_r0_SL13_T10_20`) | ₹6,264.49 (`₹13,505.74`) | **-₹7,037.76** | 39.29% / 38.46% | 1.24 / 0.73 | 12/15 / **0/15** | -₹4,106.95 / -₹11,020.01 |
| **SENSEX** (`SENSEX_ORB_10m_SL12_A15_D6`) | **₹15,416.03** (`₹0.00`) | **₹15,416.03** | 80.00% / 80.00% | 4.14 / 4.14 | **15/15 / 15/15** | **+₹3,061.81 / +₹3,061.81** |
| **Combined Shared-Lock** (`NIFTY` priority) | ₹6,264.49 (`₹13,505.74`) | **-₹7,037.76** | 39.29% / 38.46% | 1.24 / 0.73 | 12/15 / **1/15** | -₹4,106.95 / -₹10,017.83 |

## 4. Critical Conclusion
1. **Do NOT promote `TRL_B16_r0_SL13_T10_20` for NIFTY.** Full 15-session genuine data reveals severe pre-Dec-10 losses (`-₹7,037.76` ex-Dec22, `0/15` LODO positive, **215.6%** of INCL profit concentrated in Dec 22 alone). It also starved SENSEX out of the shared-lock portfolio (`11` `SENSEX_BLOCKED_BY_NIFTY` skips).
2. **`SENSEX_ORB_10m_SL12_A15_D6` remains strong** (`+₹15,416.03`, `80%` WR, `15/15` LODO, `+₹3,061.81` at `100 bps`), though its pre-Dec-10 coverage is API-limited (`5` executed trades).
3. Keep **`PRODUCTION_ENABLED = False`** and **`REAL_TRADING_ENABLED = False`**.
