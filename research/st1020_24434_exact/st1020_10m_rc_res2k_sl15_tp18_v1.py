"""
Immutable Versioned Reference Strategy: ST1020_10M_RC_RES2K_SL15_TP18_V1

RESEARCH / REFERENCE ONLY — NOT the active production/live default strategy.
Paper trading only (REAL_TRADING_ENABLED = False).

Reproduces the verified Phase 14 result on clean regular-session (09:15-15:29 IST)
NIFTY29DEC26 cached Angel One data (Dec 10-22, 2026, IN_OPT_2026_V1 fees):
  - 10 bps slippage: +₹24,434.37 (10 trades, 7W/3L, 70.0% WR, PF 3.54, MTM DD -₹12,844.80)
  -  0 bps slippage: +₹24,853.61
  - 25 bps slippage: +₹18,717.46
  - 50 bps slippage: +₹17,642.67
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, List, Optional, Sequence, Tuple

from app.market_data.models import OHLCVBar
from app.paper_broker.charges import FeeSchedule, calculate_option_charges

STRATEGY_ID = "ST1020_10M_RC_RES2K_SL15_TP18_V1"
STRATEGY_STATUS = "RESEARCH_REFERENCE_ONLY"
PRODUCTION_ENABLED = False
TWO_DP = Decimal("0.01")

FEE_IN_OPT_2026_V1 = FeeSchedule(
    version="IN_OPT_2026_V1",
    stt_sell_rate=Decimal("0.0015"),
    nse_exchange_txn_rate=Decimal("0.0003553"),
)


@dataclass(frozen=True)
class ST1020ReferenceConfig:
    strategy_id: str = STRATEGY_ID
    market: str = "NIFTY"
    timeframe_minutes: int = 10
    atr_period: int = 10
    supertrend_multiplier: float = 2.0
    starting_capital: Decimal = Decimal("30000.00")
    protected_reserve: Decimal = Decimal("2000.00")
    max_lots: Optional[int] = None  # Reached max 4 lots organically with ₹2,000 reserve on Dec 10-22
    stop_loss_pct: Decimal = Decimal("0.15")
    take_profit_pct: Decimal = Decimal("0.18")
    open_hhmm_ist: str = "09:15"
    entry_cutoff_hhmm_ist: str = "14:45"
    force_close_hhmm_ist: str = "15:20"
    daily_state_reset: bool = True
    slippage_bps: Decimal = Decimal("10")
    fee_schedule: FeeSchedule = FEE_IN_OPT_2026_V1


def _q2(value: Decimal) -> Decimal:
    return value.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def compute_atr_sma(bars: Sequence[OHLCVBar], period: int = 10) -> List[Optional[float]]:
    """Simple-moving-average ATR (exact definition used in Phase 13/14 reference)."""
    trs: List[float] = []
    out: List[Optional[float]] = []
    prev_c: Optional[float] = None
    for b in bars:
        h, lo, c = float(b.high), float(b.low), float(b.close)
        tr = (h - lo) if prev_c is None else max(h - lo, abs(h - prev_c), abs(lo - prev_c))
        trs.append(tr)
        out.append(sum(trs[-period:]) / period if len(trs) >= period else None)
        prev_c = c
    return out


def generate_supertrend_signals(
    bars_10m: Sequence[OHLCVBar],
    atr_period: int = 10,
    multiplier: float = 2.0,
) -> Dict[int, Tuple[str, Decimal]]:
    """
    Strictly causal Supertrend flip generator.
    Returns mapping: completed_bar_epoch -> ("BUY" | "SELL", spot_close).
    """
    atrs = compute_atr_sma(bars_10m, atr_period)
    sigs: Dict[int, Tuple[str, Decimal]] = {}
    f_ub = f_lb = 0.0
    direction = 0  # +1 bullish, -1 bearish
    for i, b in enumerate(bars_10m):
        a = atrs[i]
        if a is None:
            continue
        hl2 = (float(b.high) + float(b.low)) / 2.0
        b_ub = hl2 + multiplier * a
        b_lb = hl2 - multiplier * a
        if direction == 0:
            f_ub, f_lb = b_ub, b_lb
            direction = 1 if float(b.close) >= hl2 else -1
            continue
        prev_c = float(bars_10m[i - 1].close)
        f_ub = b_ub if (b_ub < f_ub or prev_c > f_ub) else f_ub
        f_lb = b_lb if (b_lb > f_lb or prev_c < f_lb) else f_lb
        c = float(b.close)
        new_dir = (
            1 if (direction == -1 and c > f_ub)
            else (-1 if (direction == 1 and c < f_lb) else direction)
        )
        if new_dir != direction:
            direction = new_dir
            sigs[b.time] = ("BUY" if direction == 1 else "SELL", Decimal(str(b.close)))
    return sigs


def calculate_realized_compound_lots(
    entry_px: Decimal,
    lot_size: int,
    exchange: str,
    balance: Decimal,
    cum_realized: Decimal,
    cfg: ST1020ReferenceConfig = ST1020ReferenceConfig(),
) -> Tuple[int, Decimal]:
    """
    Whole-lot realised-profit compounding with protected reserve.
    Never borrows, never uses unrealised profits, includes entry charges.
    """
    avail = max(Decimal("0.00"), balance - cfg.protected_reserve)
    base_rc = min(avail, max(Decimal("0.00"), (cfg.starting_capital - cfg.protected_reserve) + cum_realized))
    cost_1 = _q2(entry_px * Decimal(lot_size))
    if cost_1 <= 0 or avail <= 0 or base_rc <= 0:
        return 0, Decimal("0.00")
    approx = int(base_rc // cost_1)
    if cfg.max_lots is not None:
        approx = min(approx, cfg.max_lots)
    for lots in range(approx, 0, -1):
        qty = lots * lot_size
        chg = calculate_option_charges(entry_px, qty, "BUY", exchange, cfg.fee_schedule).total
        total = _q2(entry_px * Decimal(qty)) + chg
        if total <= base_rc and total <= avail:
            return lots, chg
    return 0, Decimal("0.00")
