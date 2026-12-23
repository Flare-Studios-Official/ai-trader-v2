"""
Immutable Versioned Strategy: EMABB_10M_B16_FULLBAL_R2K_SL13_LCK18_08_TRL10_20_V1

RESEARCH / REFERENCE ONLY — NOT the active production/live default strategy.
Paper trading only (REAL_TRADING_ENABLED = False).

Replaces fixed TP40 cap with a dynamic 10% trailing stop activated at +20%
(with profit lock +8% @ +18%, SL 13%, BB(16, 1.8), EMA(5/13), TRUE full-balance
whole-lot compounding with ₹2,000 reserve, no ₹30K cap, no borrowing):
  - Net @  0 bps: +₹44,537.80
  - Net @ 10 bps: +₹43,649.16 (Final bal ₹73,649.16, 18 trades, PF 3.69, MTM DD -₹9,906.00, R/M 4.41×)
  - Net @ 25 bps: +₹42,296.70
  - Net @ 50 bps: +₹41,856.10 (only -4.1% decay from 10 to 50 bps!)
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, List, Optional, Sequence, Tuple

from app.market_data.models import OHLCVBar
from app.paper_broker.charges import FeeSchedule, calculate_option_charges

STRATEGY_ID = "EMABB_10M_B16_FULLBAL_R2K_SL13_LCK18_08_TRL10_20_V1"
STRATEGY_STATUS = "RESEARCH_REFERENCE_ONLY"
PRODUCTION_ENABLED = False
TWO_DP = Decimal("0.01")

FEE_IN_OPT_2026_V1 = FeeSchedule(
    version="IN_OPT_2026_V1",
    stt_sell_rate=Decimal("0.0015"),
    nse_exchange_txn_rate=Decimal("0.0003553"),
)


@dataclass(frozen=True)
class EMABBTrailConfig:
    strategy_id: str = STRATEGY_ID
    market: str = "NIFTY"
    timeframe_minutes: int = 10
    ema_fast: int = 5
    ema_slow: int = 13
    bb_period: int = 16
    bb_std_mult: float = 1.8
    starting_capital: Decimal = Decimal("30000.00")
    protected_reserve: Decimal = Decimal("2000.00")
    stop_loss_pct: Decimal = Decimal("0.13")
    profit_lock_activate_pct: Decimal = Decimal("0.18")
    profit_lock_gain_pct: Decimal = Decimal("0.08")
    trail_activate_pct: Decimal = Decimal("0.20")
    trail_pct: Decimal = Decimal("0.10")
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


def generate_signals(
    bars_10m: Sequence[OHLCVBar],
    cfg: EMABBTrailConfig = EMABBTrailConfig(),
) -> Dict[int, Tuple[str, Decimal]]:
    cl = [float(b.close) for b in bars_10m]
    ef = _ema(cl, cfg.ema_fast)
    es = _ema(cl, cfg.ema_slow)
    e20 = _ema(cl, 20)
    out: Dict[int, Tuple[str, Decimal]] = {}
    for i in range(max(cfg.ema_fast, cfg.ema_slow) + 1, len(bars_10m)):
        if ef[i - 1] <= es[i - 1] and ef[i] > es[i]:
            out[bars_10m[i].time] = ("BUY", Decimal(str(bars_10m[i].close)))
        elif ef[i - 1] >= es[i - 1] and ef[i] < es[i]:
            out[bars_10m[i].time] = ("SELL", Decimal(str(bars_10m[i].close)))
    for i, b in enumerate(bars_10m):
        if i >= cfg.bb_period and i >= 3 and b.time not in out:
            w = cl[i - cfg.bb_period:i]
            m = sum(w) / cfg.bb_period
            sd = (sum((x - m) ** 2 for x in w) / cfg.bb_period) ** 0.5
            c = cl[i]
            if c > m + cfg.bb_std_mult * sd and e20[i] > e20[i - 2]:
                out[b.time] = ("BUY", Decimal(str(b.close)))
            elif c < m - cfg.bb_std_mult * sd and e20[i] < e20[i - 2]:
                out[b.time] = ("SELL", Decimal(str(b.close)))
    return out


def update_dynamic_stop(
    entry_px: Decimal,
    peak_px: Decimal,
    current_stop: Decimal,
    lock_done: bool,
    cfg: EMABBTrailConfig = EMABBTrailConfig(),
) -> Tuple[Decimal, bool]:
    """Ratchet stop: +8% @ +18% lock, then 10% trailing stop once peak >= +20%."""
    stop = current_stop
    if not lock_done and peak_px >= _q2(entry_px * (Decimal("1") + cfg.profit_lock_activate_pct)):
        stop = max(stop, _q2(entry_px * (Decimal("1") + cfg.profit_lock_gain_pct)))
        lock_done = True
    if peak_px >= _q2(entry_px * (Decimal("1") + cfg.trail_activate_pct)):
        stop = max(stop, _q2(peak_px * (Decimal("1") - cfg.trail_pct)))
    return stop, lock_done


def calc_full_balance_lots(
    entry_px: Decimal,
    lot_size: int,
    exchange: str,
    balance: Decimal,
    cfg: EMABBTrailConfig = EMABBTrailConfig(),
) -> Tuple[int, Decimal]:
    """TRUE full-balance compounding: max(0, balance - reserve), no ₹30K cap, no borrowing."""
    avail = max(Decimal("0.00"), balance - cfg.protected_reserve)
    cost_1 = _q2(entry_px * Decimal(lot_size))
    if cost_1 <= 0 or avail <= 0:
        return 0, Decimal("0.00")
    for lots in range(int(avail // cost_1), 0, -1):
        qty = lots * lot_size
        chg = calculate_option_charges(entry_px, qty, "BUY", exchange, cfg.fee_schedule).total
        if _q2(entry_px * Decimal(qty)) + chg <= avail:
            return lots, chg
    return 0, Decimal("0.00")
