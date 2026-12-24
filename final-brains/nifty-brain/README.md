# `APEX_NOVA_NIFTY_V1` — Final NIFTY Quant Brain

**Safety:** `RESEARCH_ONLY` (`PRODUCTION_ENABLED = False`, `REAL_TRADING_ENABLED = False`).  
**Source:** [brains/nifty_brain.py](../../brains/nifty_brain.py) | Config: `APEX_NOVA_NIFTY_V1_CONFIG` in [brains/brain_config.py](../../brains/brain_config.py).

## Verified Performance (100% Genuine Angel One `NIFTY29DEC26` ATM Options, `IN_OPT_2026_V1` Fees)

| Window | Net (`10 bps`) | Avg/Day | Green Days | PF | WR | LODO | `50 bps` | `100 bps` | `150 bps` |
| :--- | ---: | ---: | :---: | :---: | :---: | :---: | ---: | ---: | ---: |
| **15d INCL Dec 22** (`Dec 2–22`) | **+₹91,309.62** | ₹6,087 | 12/15 | **3.80** | 66.7% | — | **+₹80,649** | **+₹54,628** | **+₹44,206** |
| **15d EXCL Dec 22** (`Dec 1–21`) | **+₹71,677.32** | ₹4,778 | 10/15 | **3.12** | — | **15/15** | — | **+₹33,641** | — |
| **10d EXCL Dec 22** (`Dec 8–21`) | **+₹53,907.64** | ₹5,391 | 8/10 | **3.41** | 61.1% | **10/10** | **+₹46,413** | **+₹32,256** | **+₹24,335** |
| **10d INCL Dec 22** (`Dec 9–22`) | **+₹47,509.42** | ₹4,751 | 8/10 | **3.57** | 61.1% | **10/10** | +₹19,235 | +₹12,435 | +₹6,766 |
| **20d INCL Dec 22** (`Nov 25–Dec 22`)* | +₹14,021.45 | ₹701 | 7/20 | 1.74 | 55.6% | **20/20** | +₹8,354 | +₹7,257 | +₹753 |

*\*20d had `14` `INSUFFICIENT_CAPITAL` skips because late-Nov monthly options cost > ₹30,000 for 1 lot.*

## Honest Stability Disclosure
No real options-buying strategy **never** has a red day:
- **15d red days (3 of 15):** `Dec 9: -₹4,401`, `Dec 11: -₹208`, `Dec 18: -₹3,904`.
- **10d red days (2 of 10):** `Dec 9: -₹2,224`, `Dec 18: -₹2,046`.
- **Run forward paper trading before enabling real capital.**
