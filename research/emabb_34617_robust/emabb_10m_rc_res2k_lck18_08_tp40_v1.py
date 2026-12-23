"""
Immutable Versioned Improved Brain: EMABB_10M_RC_RES2K_SL15_LCK18_08_TP40_V1

RESEARCH / REFERENCE ONLY — NOT the active production/live default strategy.
Paper trading only (REAL_TRADING_ENABLED = False).

Improves Phase 15 ORIG_EMA_BB_10m_TP40 (+₹35,213.53, MTM DD -₹14,916.30, 50 bps +₹11,242.70)
by adding a single causal dynamic profit-lock rule (once peak >= +18%, move SL to +8%):
  - Net @ 10 bps: +₹34,617.20 (98.3% of original profit retained, 18 trades, 55.6% WR, 7/9 prof days)
  - True MTM DD:  -₹9,906.00  (-33.6% lower than original)
  - Ret / MTM:    3.49×       (vs 2.36× original)
  - Net @ 25 bps: +₹31,524.90
  - Net @ 50 bps: +₹21,436.30 (+₹10,193.60 higher than original!)
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, List, Optional, Sequence, Tuple

from app.market_data.models import OHLCVBar
from app.paper_broker.charges import FeeSchedule, calculate_option_charges

STRATEGY_ID = "EMABB_10M_RC_RES2K_SL15_LCK18_08_TP40_V1"
STRATEGY_STATUS = "RESEARCH_REFERENCE_ONLY"
PRODUCTION_ENABLED = False
TWO_DP = Decimal("0.01")

FEE_IN_OPT_2026_V1 = FeeSchedule(
    version="IN_OPT_2026_V1",
    stt_sell_rate=Decimal("0.0015"),
    nse_exchange_txn_rate=Decimal("0.0003553"),
)


@dataclass(frozen=True)
class EMABBImprovedConfig:
    strategy_id: str = STRATEGY_ID
    market: str = "NIFTY"
    timeframe_minutes: int = 10
    ema_fast: int = 5
    ema_slow: int = 13
    bb_period: int = 20
    bb_std_mult: float = 1.8
    starting_capital: Decimal = Decimal("30000.00")
    protected_reserve: Decimal = Decimal("2000.00")
    stop_loss_pct: Decimal = Decimal("0.15")
    profit_lock_activate_pct: Decimal = Decimal("0.18")
    profit_lock_gain_pct: Decimal = Decimal("0.08")
    take_profit_pct: Decimal = Decimal("0.40")
    open_hhmm_ist: str = "09:15"
    entry_cutoff_hhmm_ist: str = "14:45"
    force_close_hhmm_ist: str = "15:20"
    daily_state_reset: bool = True
    slippage_bps: Decimal = Decimal("10")
    fee_schedule: FeeSchedule = FEE_IN_OPT_2026_V1


def _q2(value: Decimal) -> Decimal:
    return value.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def _ema(vals: Sequence[float], period: int) -> List[float]:
    k = 2.0 / (period + 1)
    out: List[float] = []
    cur: Optional[float] = None
    for v in vals:
        cur = v if cur is None else v * k + cur * (1.0 - k)
        out.append(cur)
    return out


def generate_ema_bb_signals(
    bars_10m: Sequence[OHLCVBar],
    ema_fast: int = 5,
    ema_slow: int = 13,
    bb_period: int = 20,
    bb_std_mult: float = 1.8,
) -> Dict[int, Tuple[str, Decimal]]:
    """
    Strictly causal EMA(5/13) crossover + BB(20, 1.8) EMA-20-slope-filtered breakout union.
    """
    cl = [float(b.close) for b in bars_10m]
    ef = _ema(cl, ema_fast)
    es = _ema(cl, ema_slow)
    e20 = _ema(cl, 20)
    out: Dict[int, Tuple[str, Decimal]] = {}
    for i in range(max(ema_fast, ema_slow) + 1, len(bars_10m)):
        if ef[i - 1] <= es[i - 1] and ef[i] > es[i]:
            out[bars_10m[i].time] = ("BUY", Decimal(str(bars_10m[i].close)))
        elif ef[i - 1] >= es[i - 1] and ef[i] < es[i]:
            out[bars_10m[i].time] = ("SELL", Decimal(str(bars_10m[i].close)))
    for i, b in enumerate(bars_10m):
        if i >= bb_period and i >= 3 and b.time not in out:
            w = cl[i - bb_period:i]
            m = sum(w) / bb_period
            sd = (sum((x - m) ** 2 for x in w) / bb_period) ** 0.5
            c = cl[i]
            if c > m + bb_std_mult * sd and e20[i] > e20[i - 2]:
                out[b.time] = ("BUY", Decimal(str(b.close)))
            elif c < m - bb_std_mult * sd and e20[i] < e20[i - 2]:
                out[b.time] = ("SELL", Decimal(str(b.close)))
    return out


def updated_stop_with_profit_lock(
    entry_px: Decimal,
    peak_px: Decimal,
    current_stop: Decimal,
    lock_done: bool,
    cfg: EMABBImprovedConfig = EMABBImprovedConfig(),
) -> Tuple[Decimal, bool]:
    """Ratchet stop to +8% once peak reaches +18% (never lowers stop)."""
    if not lock_done and peak_px >= _q2(entry_px * (Decimal("1") + cfg.profit_lock_activate_pct)):
        locked = _q2(entry_px * (Decimal("1") + cfg.profit_lock_gain_pct))
        return max(current_stop, locked), True
    return current_stop, lock_done


def calculate_realized_compound_lots(
    entry_px: Decimal,
    lot_size: int,
    exchange: str,
    balance: Decimal,
    cum_realized: Decimal,
    cfg: EMABBImprovedConfig = EMABBImprovedConfig(),
) -> Tuple[int, Decimal]:
    avail = max(Decimal("0.00"), balance - cfg.protected_reserve)
    base_rc = min(avail, max(Decimal("0.00"), (cfg.starting_capital - cfg.protected_reserve) + cum_realized))
    cost_1 = _q2(entry_px * Decimal(lot_size))
    if cost_1 <= 0 or avail <= 0 or base_rc <= 0:
        return 0, Decimal("0.00")
    for lots in range(int(base_rc // cost_1), 0, -1):
        qty = lots * lot_size
        chg = calculate_option_charges(entry_px, qty, "BUY", exchange, cfg.fee_schedule).total
        total = _q2(entry_px * Decimal(qty)) + chg
        if total <= base_rc and total <= avail:
            return lots, chg
    return 0, Decimal("0.00")
