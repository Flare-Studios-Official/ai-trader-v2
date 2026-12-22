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
- **Full backend test suite:** **`60 passed, 0 failed`** (`4.59s`, `EXIT=0`)
- **Ruff:** **`All checks passed!`** (`EXIT=0`)
- **Python compile:** **`EXIT=0`**

---

## 7. Phase 2 — Expanded 9-Session Chronological Walk-Forward Validation (`NIFTY`, `100.0%` Option Coverage)

> [!CAUTION]
> **Critical reversal of the 2-day result:** Across **9 consecutive real completed trading sessions (`2026-12-10` → `2026-12-22`)**, **both** 2-day "winners" (`cutoff_0945` and `quality_ge_50`) **performed WORSE than `baseline_fixed_1_lot`**. **NO reliable profitable configuration has been established.**

### A. Data Sample & Coverage (Zero Synthetic Prices)
- **Underlying warmup:** 30-day Angel One 1m NIFTY span (`2026-11-23` → `2026-12-22`, **`7,759` real bars**), ApexPulse V13 run continuously (unmodified).
- **Option contracts:** **`29` unique active `NIFTY22DEC26` contracts** fetched once over the full span (`rate_stats: {'auth': 1, 'historical': 36, 'rate_limit_hits': 7, 'retries': 7}`).
- **Signal option-candle coverage:** **`100.0%` priced on ALL 9 sessions** (`16, 13, 22, 16, 19, 21, 12, 13, 17` signals).
- **Why 9 sessions instead of 20–40?** Angel One's active `OpenAPIScripMaster.json` drops expired weekly/monthly contracts, and earlier dates of `NIFTY22DEC26` had sparse 1m volume (`2–177 bars/day` before `2026-12-10`). `2026-12-10 → 2026-12-22` is the largest **high-coverage (`100%`), zero-synthetic** consecutive sample available from free Angel One data.
- **Chronological split (zero leakage):** `DEV = Dec 10, 11, 14, 15` | `VAL = Dec 16, 17, 18` | `OOS = Dec 21, 22`.

### B. Full 9-Session Consolidated Comparison (`NIFTY`, `fixed_1_lot`, `10 bps` Slippage)
| Configuration | Tr | Tr/S | WR % | PF | Expectancy (₹) | Avg W / Avg L (₹) | Charges (₹) | **Net P&L (₹)** | Worst MDD (₹) | Max CL | Prof Sess % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`baseline_fixed_1_lot`** | 144 | 16.00 | 29.86 | 0.76 | -119.34 | 1,263.55 / -708.09 | 9,743.06 | **-17,184.26** | -9,558.16 | 14 | 44.44 |
| `exit_be_20pct` | 144 | 16.00 | 28.47 | 0.76 | **-115.64** | 1,280.67 / -671.45 | 9,743.80 | **-16,652.00** | -9,558.16 | 14 | 44.44 |
| `cutoff_0945_plus_be20` | 131 | 14.56 | 28.24 | 0.72 | -129.46 | 1,153.82 / -634.58 | 8,873.51 | -16,958.86 | -8,023.43 | 12 | 33.33 |
| `cutoff_0945_plus_q50` | 128 | 14.22 | 28.91 | 0.71 | -137.46 | 1,153.82 / -662.49 | 8,684.51 | -17,595.36 | -8,023.43 | 11 | 33.33 |
| **`cutoff_0945`** *(rejected)* | 131 | 14.56 | 28.24 | 0.69 | -148.23 | 1,153.82 / -660.74 | 8,870.03 | **-19,418.23** | -8,023.43 | 12 | 33.33 |
| **`quality_ge_50`** *(rejected)* | 138 | 15.33 | 30.43 | 0.71 | -144.05 | 1,153.36 / -711.67 | 9,345.17 | **-19,879.07** | -9,043.34 | 12 | 44.44 |

*Cost insight:* Statutory charges alone (**`₹9,743.06`**) accounted for **56.7%** of the entire `baseline_fixed_1_lot` loss!

### C. Chronological Walk-Forward Split (`DEV | VAL | OOS`)
| Configuration | `DEV` (`Dec 10–15`, 4 sess) | `VAL` (`Dec 16–18`, 3 sess) | `OOS` (`Dec 21–22`, 2 sess) |
|---|---|---|---|
| `baseline_fixed_1_lot` | 64 tr, `-₹12,979.65` (PF `0.66`) | 50 tr, `-₹3,794.77` (PF `0.81`) | 30 tr, `-₹409.84` (PF `0.97`) |
| `cutoff_0945` | 59 tr, **`-₹16,696.61`** (PF `0.52`) | 47 tr, **`-₹5,545.32`** (PF `0.70`) | 25 tr, `+₹2,823.70` (PF `1.32`) |
| `quality_ge_50` | 61 tr, **`-₹17,982.87`** (PF `0.51`) | 50 tr, `-₹3,794.77` (PF `0.81`) | 27 tr, `+₹1,898.57` (PF `1.16`) |
| `cutoff_0945_plus_q50` | 58 tr, `-₹15,937.00` (PF `0.53`) | 47 tr, `-₹5,545.32` (PF `0.70`) | 23 tr, `+₹3,886.96` (PF `1.50`) |
| `cutoff_0945_plus_be20` | 59 tr, `-₹16,696.61` (PF `0.52`) | 47 tr, `-₹5,545.32` (PF `0.70`) | 25 tr, `+₹5,283.07` (PF `1.83`) |
| `exit_be_20pct` | 64 tr, `-₹12,979.65` (PF `0.66`) | 50 tr, `-₹3,794.77` (PF `0.81`) | 30 tr, `+₹122.42` (PF `1.01`) |

### D. Individual Daily Net P&L (`₹`, `10 bps` Slippage)
| Date | Regime | `baseline_1L` | `cutoff_0945` | `quality_ge_50` | `cutoff+q50` | `cutoff+be20` | `exit_be_20pct` |
|---|---|---:|---:|---:|---:|---:|---:|
| `2026-12-10` | BEAR / HIGH | -7,051.30 | -6,841.87 | -7,051.30 | -6,841.87 | -6,841.87 | -7,051.30 |
| `2026-12-11` | **BULL / HIGH** | **+7,048.58** | +5,039.39 | +5,039.39 | +5,039.39 | +5,039.39 | **+7,048.58** |
| `2026-12-14` | SIDE / HIGH | -9,558.16 | -7,331.35 | -8,408.18 | -6,571.74 | -7,331.35 | -9,558.16 |
| `2026-12-15` | BEAR / HIGH | -3,418.77 | -7,562.78 | -7,562.78 | -7,562.78 | -7,562.78 | -3,418.77 |
| `2026-12-16` | BEAR / HIGH | +17.46 | -3,019.13 | +17.46 | -3,019.13 | -3,019.13 | +17.46 |
| `2026-12-17` | SIDE / LOW | -8,503.89 | -7,173.48 | -8,503.89 | -7,173.48 | -7,173.48 | -8,503.89 |
| `2026-12-18` | SIDE / HIGH | +4,691.66 | +4,647.29 | +4,691.66 | +4,647.29 | +4,647.29 | +4,691.66 |
| `2026-12-21` | BEAR / LOW | -3,422.14 | -955.60 | -1,619.81 | -398.42 | -565.51 | -3,441.62 |
| `2026-12-22` | BEAR / HIGH (EXP) | +3,012.30 | +3,779.30 | +3,518.38 | +4,285.38 | +5,848.58 | +3,564.04 |

### E. Performance by Market Regime (`baseline_fixed_1_lot`)
| Regime | Trades | Net P&L (₹) | Expectancy (₹) | WR % |
|---|---:|---:|---:|---:|
| **`BULLISH`** (`Dec 11`, `+1.30%`) | 13 | **+7,048.58** | **+542.20** | 30.77 |
| `HIGH_VOL` | 112 | -5,258.23 | -46.95 | 29.46 |
| `BEARISH` | 79 | -10,862.45 | -137.50 | 32.91 |
| `LOW_VOL` | 32 | -11,926.03 | -372.69 | 31.25 |
| **`SIDEWAYS`** | 52 | **-13,370.39** | **-257.12** | 25.00 |

### F. Slippage Stress Test (9-Session Net P&L `₹`)
| Configuration | `0 bps` | `10 bps` | `25 bps` | `50 bps` |
|---|---:|---:|---:|---:|
| `baseline_fixed_1_lot` | -13,724.62 | -17,184.26 | -20,062.36 | -26,881.08 |
| `exit_be_20pct` | -13,279.98 | -16,652.00 | -19,400.36 | -26,002.21 |
| `cutoff_0945_plus_be20` | -14,126.68 | -16,958.86 | -20,599.12 | -27,233.27 |
| `cutoff_0945_plus_q50` | -14,753.50 | -17,595.36 | -21,249.77 | -27,772.81 |
| `cutoff_0945` | -16,528.29 | -19,418.23 | -23,144.76 | -29,922.42 |
| `quality_ge_50` | -16,834.51 | -19,879.07 | -23,548.73 | -29,450.55 |

### G. Final Phase 2 Verdict & Safe Recommendation
1. **No reliable profitable configuration has been established.** Even at `0 bps` slippage, every tested config lost `-₹13,280` to `-₹16,835` over the 9 sessions.
2. **Do NOT promote `cutoff_0945`, `quality_ge_50`, or `cutoff_0945_plus_q50`.** Their Dec 21–22 outperformance was a 2-day sample artifact that reversed in `DEV` (`-₹16.7k` / `-₹18.0k`) and `VAL` (`-₹5.5k`).
3. **Keep `fixed_1_lot` as the safe paper-trading baseline** (₹5,000 reserve intact, immutable ApexPulse V13 signals, paper-only).
4. **Root structural cause confirmed:** Trading **16 reversals/day** on **1-minute ATM options** loses heavily to **statutory charges (`₹9,743` = 56.7% of loss)** + theta decay during `SIDEWAYS` / `LOW_VOL` churn. Future research should collect **live daily snapshots** (with bid/ask & OI) over 20–40 sessions and separately evaluate **higher-timeframe (5m/15m) execution or lower trade-frequency rules** in shadow mode — never altering the protected ApexPulse V13 baseline.

- **Phase 2 code & tests:** `backend/app/research/phase2.py`, `backend/tests/test_phase2_validation.py` (`3/3` passed; full suite **`60/60` passed**).
