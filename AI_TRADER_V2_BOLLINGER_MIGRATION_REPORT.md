# AI Trader V2 — Bollinger Bands 20/2 (15m) Primary Brain, Full-Capital Research & ₹20k Target Report

## 1. Critical Source-Code Audit: Is Bollinger in Pine Script?
- **NO.** `Select-String` across `pine-python/Pine-script.txt` and `pine-python/apexpulse.py` returned **zero matches** for Bollinger / `stdev` / `bbUpper` / `bbLower` / `bbBasis`.
- **`BOLLINGER_20_2_15M` is a NEW independent Python brain** originating from `gen_bollinger_breakout` in the local-only `multi_brain_lab.py`.
- **ApexPulse V13** (`backend/app/strategy/vendor/apexpulse.py`) and **Donchian 10/15m** (`backend/app/strategy/donchian.py`) remain completely untouched and preserved as separate reference brains.

---

## 2. Production Strategy Specification (`bollinger-20-2-15m-v1.0.0`)
- **Strategy ID:** `BOLLINGER_20_2_15M`
- **Version:** `bollinger-20-2-15m-v1.0.0`
- **Timeframe:** **Strictly completed `15m` candles**, aligned to `09:15 IST` exchange open. Incomplete (`confirmed=False`) and duplicate candles never advance state or emit signals.
- **Exact Math:**
  - `period = 20` strictly prior completed `15m` candle closes (zero lookahead).
  - Basis = Simple Moving Average (`SMA`).
  - Standard deviation = **Population standard deviation** (`sqrt(sum((x - mean)^2) / 20)`).
  - `upper = basis + 2.0 * sd`, `lower = basis - 2.0 * sd`.
- **Signal Rules:**
  - `close > upper` and `state != "BUY"` → **`BUY` (`CE` option)**, `state = "BUY"`
  - `close < lower` and `state != "SELL"` → **`SELL` (`PE` option)**, `state = "SELL"`
  - Otherwise → **`HOLD`**
  - Exits on opposite confirmed signal or **`15:20 IST` force-close** (zero overnight positions).
- **Production Risk Baseline:** `fixed_1_lot`, `₹30,000` capital, `₹5,000` reserve, max `1` open position systemwide, no borrowing, **paper trading only (real broker orders permanently disabled)**.

---

## 3. 9-Session Reproduction & 4-Session Validation (`NIFTY`, `2026-12-10` → `2026-12-22`)

> [!NOTE]
> **Expiry rollover disclosure (`2026-12-23`):** Because `NIFTY22DEC26` expired yesterday (`2026-12-22`), Angel One's live `OpenAPIScripMaster.json` rolled forward to **`NIFTY29DEC26`** (`2026-12-29` expiry, tokens `64070`/`64098`). Running the **exact same 6 Bollinger signals** on the **active `NIFTY29DEC26` contracts** produced **`+₹11,418.59`** (`PF 12.22`, `MDD -₹1,010.00`) vs yesterday's `NIFTY22DEC26` **`+₹11,690.54`** (`PF 13.35`, `MDD -₹946.26`) — confirming the signal performance is **not** a single-expiry quirk!

### A. 9-Session Daily Net P&L (`fixed_1_lot`, `10 bps` Slippage, `NIFTY29DEC26`)
| Date | Net P&L (₹) |
|---|---:|
| `2026-12-10` | **+₹1,885.06** |
| `2026-12-11` | **+₹3,410.20** |
| `2026-12-14` | -₹1,010.00 |
| `2026-12-15` | ₹0.00 |
| `2026-12-16` | **+₹4,601.16** |
| `2026-12-17` | ₹0.00 |
| `2026-12-18` | **+₹2,539.52** |
| `2026-12-21` | -₹7.35 |
| `2026-12-22` | ₹0.00 |
| **Total (9 sessions)** | **+₹11,418.59** (`6` tr, `66.67%` WR, PF **`12.22`**, chg `₹486.81`, MDD `-₹1,010.00`) |

### B. Mandatory 4-Session Validation (`2026-12-17, 18, 21, 22`)
| Date | 15m Buckets | Signals | Trades (W/L) | Gross (₹) | Charges (₹) | **Net (₹)** | Ending (₹) | MDD (₹) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `2026-12-17` | 26 | 0 | 0 (0/0) | 0.00 | 0.00 | **0.00** | 30,000.00 | 0.00 |
| `2026-12-18` | 26 | 1 | 1 (1/0) | +2,618.85 | 79.33 | **+2,539.52** | 32,539.52 | 0.00 |
| `2026-12-21` | 26 | 1 | 1 (0/1) | +61.10 | 68.45 | **-7.35** | 29,992.65 | -7.35 |
| `2026-12-22` | 25 | 0 | 0 (0/0) | 0.00 | 0.00 | **0.00** | 30,000.00 | 0.00 |

- **Combined 4-Session:** `2` trades (`1W/1L`, `50.00%` WR), PF `345.51`, charges `₹147.78`, net **`+₹2,532.17`**, MDD `-₹7.35`.

---

## 4. `FULL_CAPITAL_PAPER_RESEARCH` & `₹20,000` 9-Session Target Check
*Continuous 9-session compounding starting `₹30,000` once, `₹5,000` reserve protected, zero borrowing, `10 bps` slippage (`NIFTY29DEC26`). Research-only — NOT enabled in production.*

| Configuration | Tr | WR % | PF | Charges (₹) | **Net P&L (₹)** | Return % | Ending (₹) | MDD (₹) | `₹20k`? |
|---|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| `A_fixed_1_lot` *(prod baseline)* | 6 | 66.67 | 12.22 | 486.81 | **+11,418.59** | 38.06% | 41,418.59 | -1,010.00 | NO |
| **`B_full_capital_compounding`** | 6 | 83.33 | **19.55** | 595.05 | **+18,733.35** | **62.44%** | **48,733.35** | -1,010.00 | NO (`-₹1,266.65` gap) |
| `C1_full_cap_sl_10pct` | 6 | 66.67 | 4.31 | 589.92 | +15,107.58 | 50.36% | 45,107.58 | -3,553.42 | NO |
| `C2_full_cap_sl_15pct` | 6 | 83.33 | 19.55 | 595.05 | +18,733.35 | 62.44% | 48,733.35 | -1,010.00 | NO |
| `C3_full_cap_sl_20pct` | 6 | 83.33 | 19.55 | 595.05 | +18,733.35 | 62.44% | 48,733.35 | -1,010.00 | NO |
| `C4_full_cap_be_15pct` | 6 | 33.33 | 4.38 | 524.68 | +4,085.77 | 13.62% | 34,085.77 | -1,209.49 | NO |
| `C5_full_cap_be_20pct` | 6 | 66.67 | 7.28 | 528.50 | +6,785.95 | 22.62% | 36,785.95 | -1,081.32 | NO |
| `C6_full_cap_trail_15pct` | 6 | 66.67 | 5.82 | 557.31 | +7,055.49 | 23.52% | 37,055.49 | -1,010.00 | NO |
| `C7_full_cap_partial_tp25` | 7 | 85.71 | 18.46 | 617.12 | +17,639.43 | 58.80% | 47,639.43 | -1,010.00 | NO |
| `D1_capital_capped_50pct` | 1 | 0.00 | 0.00 | 68.45 | -7.35 | -0.02% | 29,992.65 | -7.35 | NO |
| `D2_risk_budget_10pct` | 0 | 0.00 | inf | 0.00 | 0.00 | 0.00% | 30,000.00 | 0.00 | NO |
| `D3_no_compound` | 6 | 83.33 | 19.55 | 595.05 | +18,733.35 | 62.44% | 48,733.35 | -1,010.00 | NO |

### Slippage Sensitivity (`0 / 10 / 25 / 50 bps`, Continuous 9-Day Net ₹)
| Policy | `0 bps` | `10 bps` | `25 bps` | `50 bps` |
|---|---:|---:|---:|---:|
| `fixed_1_lot` | +11,632.34 | +11,418.59 | +11,099.62 | +10,568.18 |
| `full_capital` | +19,060.78 | +18,733.35 | +13,648.43 | +12,920.16 |
| `capital_capped` | +16.05 | -7.35 | -41.12 | -98.29 |

- **`₹20,000` 9-Session Target Verdict: `NOT ACHIEVED`** (best verified realistic result: **`+₹18,733.35`** at `10 bps`, gap **`-₹1,266.65`**; **`+₹19,060.78`** at `0 bps`, gap **`-₹939.22`**). Do **not** jump to a `₹40,000` target or promote `full_capital` to production from a 6-trade pilot sample.

---

## 5. Multi-Brain Lab & Remaining Blockers
- **Local-only lab (`multi_brain_lab.py`, NOT committed):** `12/12` 15m brains profitable over 9 sessions. No brain yet has a large enough out-of-sample trade count (`20–40` sessions) to replace Bollinger 20/2.
- **Deployment (`₹0/month` constraint):**
  - Vercel MCP confirmed only old V1 `ai-trader` exists (`prj_d68VYjACunJ5ihMLPvnv3YB1hZ88`); `ai-trader-v2` API is **`BLOCKED`** (not yet deployed).
  - Persistent 7s Python worker is **`BLOCKED`** on ₹0/month free tiers (`Vercel Hobby` & `Supabase Free pg_cron` 60s min cannot run a continuous 7s loop).
  - Website connection (`VITE_API_BASE_URL`) is **`BLOCKED`** until a V2 API URL is deployed.
