# AI Trader V2 — Trading Engine (`TRADING_ENGINE.md`)

## Strategy Source
- Calls exact unmodified `ApexPulse V13` Python engine (`backend/app/strategy/vendor/apexpulse.py`).
- Default configuration preserves zero extra veto filters:
  - `min_quality_show = 0`
  - `block_exhaust_lbl = False`
  - `block_chop_lbl = False`
  - `lock_on_close = True`
- Mapping: `BUY → CE`, `SELL → PE`, `HOLD → no entry`.

## Execution Rules
- **Markets:** `NIFTY`, `SENSEX`, `BANKNIFTY`, `BANKEX`.
- **Priority (simultaneous signals):** `NIFTY > SENSEX > BANKNIFTY > BANKEX`.
- **Capital:** `₹30,000` starting, `₹5,000` reserved, whole-lot sizing only, realized profit compounding, zero borrowing.
- **Max Open Positions:** Strictly `1` system-wide per account mode.
- **Exits:** Opposite confirmed ApexPulse signal closes existing position first (never holds 2 positions); hard force-close at **15:20 IST** (no overnight positions). No invented stop-loss/target indicators.
- **No arbitrary caps:** No automatic daily loss limit or max-trades-per-day cap.
