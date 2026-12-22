# AI Trader V2 — Controlled Profitability Research & Optimization Report

## 1. Executive Summary
A new, modular, **zero-lookahead** research engine (`backend/app/research/experiments.py`) evaluated **45 controlled execution configurations** against identical real cached Angel One 1-minute candles for **December 21, 2026** and **December 22, 2026** (`NIFTY + SENSEX` consolidated portfolio, max 1 open position, `NIFTY > SENSEX` priority, fresh `₹30,000` capital, `₹5,000` reserve, `10 bps` slippage).

- **Immutable Strategy Baseline:** `backend/app/strategy/vendor/apexpulse.py` was **NOT modified**. Every original confirmed signal is recorded in `signal_audit` with its exact execution/rejection reason.
- **Zero network requests during research:** `cache_hits: 42`, `0` synthetic prices, `bid_ask_status = "UNKNOWN"` and `oi_status = "UNKNOWN"` strictly preserved (historical OHLC volume is never substituted for missing bid/ask or OI).

**Bottom Line (Honest Research Verdict):**
- **No configuration is yet proven consistently profitable.** Across only **2 trading sessions** (`25–43` trades), **0 of 45 configurations were profitable on `2026-12-21` standalone** (raw 1m index flips were choppy: `-52.90 pts` NIFTY, `-317.25 pts` SENSEX).
- **Risk management is conclusively solved for the baseline:** `fixed_1_lot` cut the 2-day loss from **`-₹34,779.58` → `-₹409.84` (98.8% reduction)** and worst drawdown from **`-₹34,786.43` → `-₹4,133.00` (88.1% reduction)**.
- **Top 3 candidate execution configurations** (for validation on 20–40 unseen sessions — **NOT** promoted to production default yet):
  1. **`cutoff_0945` (`fixed_1_lot`):** `25` tr, `24.0% WR`, **PF `1.32`**, **`+₹112.95/tr`**, 2-day **`+₹2,823.70`** (still **`+₹2,185.79`** at `50 bps` slippage!).
  2. **`quality_ge_50` (`fixed_1_lot`):** `30` tr, `33.3% WR`, **PF `1.10`**, **`+₹42.45/tr`**, 2-day **`+₹1,273.54`** (`+₹753.57` at `25 bps`).
  3. **`exit_be_20pct` (`fixed_1_lot`):** `30` tr, `20.0% WR`, **PF `1.01`**, **`+₹4.08/tr`**, 2-day **`+₹122.42`** (lowest MDD of top 3: **`-₹3,489.54`**).

---

## 2. Objective Multi-Criteria Ranking (Top 15 + Key Rejected Benchmarks)
*Ranking priority: (1) Positive net expectancy after charges with adequate sample (`N ≥ 10`), (2) Profit factor, (3) Smaller max drawdown, (4) Min session net P&L. Never ranked by win rate alone.*

| Rank | Configuration | Trades | WR % | PF | Expectancy (₹) | Dec 21 (₹) | Dec 22 (₹) | **2-Day Net (₹)** | Worst MDD (₹) |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **1** | `cutoff_0945` | 25 | 24.00 | **1.32** | **+112.95** | -955.60 | +3,779.30 | **+2,823.70** | -4,133.00 |
| **2** | `quality_ge_50` | 30 | 33.33 | **1.10** | **+42.45** | -933.65 | +2,207.19 | **+1,273.54** | -4,664.22 |
| **3** | `exit_be_20pct` | 30 | 20.00 | **1.01** | **+4.08** | -3,441.62 | +3,564.04 | **+122.42** | **-3,489.54** |
| 4 | `cutoff_0920` / `0925` / `0930` | 27 | 22.22 | 1.00 | -0.02 | -3,779.78 | +3,779.30 | -0.48 | -4,133.00 |
| 7 | `baseline_fixed_1_lot` | 30 | 26.67 | 0.97 | -13.66 | -3,422.14 | +3,012.30 | -409.84 | -4,133.00 |
| 8 | `exit_be_15pct` | 32 | 25.00 | 0.90 | -44.99 | -3,441.62 | +2,002.05 | -1,439.57 | -4,133.31 |
| 9 | `combo_sl15_maxhold30` | 43 | 30.23 | 0.87 | -46.55 | -3,495.95 | +1,494.13 | -2,001.82 | -4,450.71 |
| 10 | `entry_pullback_100bps` | 36 | 13.89 | 0.84 | -64.78 | -5,692.99 | +3,360.84 | -2,332.15 | -5,781.22 |
| 11 | `exit_sl_20pct` | 40 | 25.00 | 0.84 | -69.23 | -6,505.62 | +3,736.38 | -2,769.24 | -6,879.08 |
| 12 | `entry_pullback_50bps` | 38 | 15.79 | 0.82 | -74.44 | -6,015.78 | +3,187.19 | -2,828.59 | -6,083.85 |
| 13 | `exit_maxhold_45m` | 38 | 26.32 | 0.82 | -77.39 | -4,974.48 | +2,033.65 | -2,940.83 | -5,380.04 |
| 14 | `atr_le_1.60` | 34 | 17.65 | 0.81 | -83.83 | -4,394.76 | +1,544.55 | -2,850.21 | -5,521.34 |
| 15 | `exit_be_10pct` | 38 | 18.42 | 0.79 | -85.48 | -5,091.35 | +1,843.07 | -3,248.28 | -5,139.27 |
| — | *`risk_budget_partial_tp25` (REJECTED)* | 41 | **46.34** | 0.53 | -439.07 | -2,889.79 | -15,112.28 | **-18,002.07** | -20,529.76 |
| — | *`risk_budget_10pct` (REJECTED)* | 30 | 26.67 | 0.54 | -704.42 | -4,120.23 | -17,012.46 | **-21,132.69** | -28,412.79 |
| — | *`capital_capped_50pct` (REJECTED)* | 30 | 26.67 | 0.53 | -803.00 | -3,807.24 | -20,282.75 | **-24,089.99** | -28,441.77 |
| — | *`baseline_full_capital` (REJECTED)* | 29 | 24.14 | 0.52 | -1,199.30 | -9,918.40 | -24,861.18 | **-34,779.58** | -34,786.43 |

*Textbook anti-overfitting lesson:* `risk_budget_partial_tp25` achieved the **highest win rate of all 45 configs (`46.34%`)** yet lost **`-₹18,002.07`** because partial profit booking capped winners while multi-lot exposure magnified losers.

---

## 3. Slippage Robustness (`0 / 10 / 25 / 50 bps`, Consolidated 2-Day Net ₹)
| Configuration | `0 bps` | `10 bps` | `25 bps` | `50 bps` |
|---|---:|---:|---:|---:|
| `baseline_fixed_1_lot` | -203.81 | -409.84 | -715.10 | -1,234.22 |
| **`cutoff_0945`** | **+2,982.94** | **+2,823.70** | **+2,587.94** | **+2,185.79** |
| **`quality_ge_50`** | **+1,620.82** | **+1,273.54** | **+753.57** | -116.23 |
| `exit_be_20pct` | +240.83 | +122.42 | -53.10 | -355.35 |
| `cutoff_0920` | +179.56 | -0.48 | -266.76 | -721.56 |

---

## 4. What Worked vs What Clearly Failed

- **Worked on both sessions:**
  - **`fixed_1_lot` sizing** (vs `full_capital`, `capital_capped_50pct`, `risk_budget_10pct`).
  - **`cutoff_0945`** reduced Dec 21 loss by 72% (`-₹3,422 → -₹956`) and improved Dec 22 (`+₹3,012 → +₹3,779`), staying positive at `50 bps` slippage.
  - **`quality_ge_50`** (execution filter only — original signals still recorded!) reduced Dec 21 loss by 73% (`-₹3,422 → -₹934`) and delivered `33.3%` WR with `PF 1.10`.
- **Rejected:**
  - **Multi-lot compounding** (`full_capital`, `capital_capped_50pct`, `risk_budget_10pct`) on ₹30k capital.
  - **Confirmation & chase entries** (`entry_confirmation` `-₹4,379.98`, `entry_limit_chase_100/200bps` `-₹8,717` / `-₹8,872`) — entered late on 1m options.
  - **Tight EMA separation / ER regime filters** (`ema_sep_2/5/8bps`, `er_0.25/0.35/0.45`) — severely starved sample size (`N=3–13`) and degraded expectancy.
  - **Consolidating tight stops (`exit_sl_10pct` / `15pct`)** — stopped out and immediately re-entered 1m churn (`43` trades vs `30` baseline).
  - **Partial profit booking (`partial_tp25`)** — highest WR (`46.34%`), worst risk-adjusted result (`-₹18,002.07`).

---

## 5. Remaining Limitations & Required Validation
1. **Only 2 real sessions (`2026-12-21`, `2026-12-22`)** are cached with full historical option contracts. **Statistically defensible out-of-sample proof requires 20–40 unseen sessions** (spanning trending, choppy, expiry, and gap days) across NIFTY, SENSEX, BANKNIFTY, and BANKEX where real contracts exist.
2. **Historical option OHLC lacks live bid/ask spread and OI (`UNKNOWN`).** Slightly-ITM (`strike_offset=1`) evaluation (`select_option_by_offset`) is implemented and unit-tested, ready for live/cached ITM option series collection without substituting volume for spread/OI.
3. **Pine/Python candle-by-candle TradingView CSV parity** remains `NOT VERIFIED` pending CSV export (`pine_debug_part1.pine` & `pine_debug_part2.pine`).
4. **Recommended safe live paper-testing baseline right now:** `fixed_1_lot`, ₹5,000 reserve intact, immutable ApexPulse V13 signals, **paper trading only**. Track `cutoff_0945` and `quality_ge_50` in shadow/research evaluation until 20–40 unseen sessions confirm robustness.

---

## 6. Verification & Code Artifacts
- **Research engine:** `backend/app/research/__init__.py`, `backend/app/research/experiments.py`
- **Unit tests:** `backend/tests/test_research_experiments.py` (5 tests: zero-lookahead causal features, ATM/ITM offset selection, signal audit preservation, conservative intrabar SL/entry modes, objective ranking)
- **Full backend test suite:** **`57 passed, 0 failed`** (`2.60s`, `EXIT=0`)
- **Ruff:** **`All checks passed!`** (`EXIT=0`)
- **Python compile:** **`EXIT=0`**
