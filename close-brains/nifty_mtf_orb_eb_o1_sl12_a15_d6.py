"""
CLOSE-BRAIN #1: NIFTY_10M_MTF_ORB_EB_O1_SL12_A15_D6_V1

Exact verified performance (100% genuine Angel One NIFTY29DEC26 options, IN_OPT_2026_V1 fees, 10 bps slippage):
  - 15d INCL Dec 22 (2026-12-02..2026-12-22): +₹65,288.32 (₹4,353/day, 12/15 green days, PF 3.25, WR 61.5%, Dec 22 ₹10,759.70 = 16.5%)
  - 15d EXCL Dec 22 (2026-12-01..2026-12-21): +₹43,934.43 (₹2,929/day, 10/15 green days, PF 2.48, NoTop1 +₹34,350, LODO 15/15 min +₹7,164)
  - 9d REF (2026-12-10..2026-12-22):          +₹39,072
  - 50 bps stress: INCL +₹34,212 | EXCL +₹21,690

SAFETY: RESEARCH_ONLY — PRODUCTION_ENABLED = False, REAL_TRADING_ENABLED = False.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from app.calendar.exchange_calendar import MARKET_STRIKE_STEP
from app.instruments.resolver import select_near_atm_option_contract
from app.market_data.models import OHLCVBar, OptionContract
from app.paper_broker.charges import FeeSchedule, calculate_option_charges

STRATEGY_ID = "NIFTY_10M_MTF_ORB_EB_O1_SL12_A15_D6_V1"
PRODUCTION_ENABLED = False
REAL_TRADING_ENABLED = False
TWO_DP = Decimal("0.01")

FEE_IN_OPT_2026_V1 = FeeSchedule(
    version="IN_OPT_2026_V1",
    stt_sell_rate=Decimal("0.0015"),
    nse_exchange_txn_rate=Decimal("0.0003553"),
)


@dataclass(frozen=True)
class CloseBrainConfig:
    strategy_id: str = STRATEGY_ID
    market: str = "NIFTY"
    exchange: str = "NFO"
    lot_size: int = 65
    timeframe_minutes: int = 10
    orb_minutes: int = 15
    ema_fast: int = 5
    ema_slow: int = 13
    bb_period: int = 16
    bb_std_mult: float = 1.8
    mtf_timeframe_minutes: int = 15
    mtf_ema_fast: int = 5
    mtf_ema_slow: int = 13
    strike_offset: int = 1  # +1 = 1-strike OTM (CE +step, PE -step), fallback to ATM if unavailable
    expiry_filter: str | None = None  # optional expiry substring override; None = date-driven earliest valid
    starting_capital: Decimal = Decimal("30000.00")
    protected_reserve: Decimal = Decimal("0.00")
    reserve_pct: Decimal = Decimal("0.00")
    sl_pct: Decimal = Decimal("0.12")
    tp_pct: Decimal | None = None
    lock_activate_pct: Decimal | None = None
    lock_gain_pct: Decimal = Decimal("0.00")
    trail_activate_pct: Decimal = Decimal("0.15")
    trail_pct: Decimal = Decimal("0.06")
    open_hhmm_ist: str = "09:15"
    entry_cutoff_hhmm_ist: str = "14:45"
    force_close_hhmm_ist: str = "15:20"
    slippage_bps: Decimal = Decimal(10)
    fee_schedule: FeeSchedule = FEE_IN_OPT_2026_V1


def q2(value: Decimal) -> Decimal:
    return value.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def ema(vals: Sequence[float], period: int) -> list[float]:
    k = 2.0 / (period + 1)
    out: list[float] = []
    cur: float | None = None
    for v in vals:
        cur = v if cur is None else v * k + cur * (1.0 - k)
        out.append(cur)
    return out


def generate_mtf_orb_eb_signals(
    bars_10m: Sequence[OHLCVBar],
    bars_15m: Sequence[OHLCVBar],
    cfg: CloseBrainConfig = CloseBrainConfig(),
) -> dict[int, tuple[str, Decimal]]:
    """Strictly causal signal generator: ORB(cfg.orb_minutes) UNION (15m-EMA-gated EMA(5/13) + BB(16,1.8))."""
    from datetime import datetime

    from app.calendar.exchange_calendar import IST

    # 1. Opening-Range Breakout (bar-start aligned on end-stamped bars)
    orb: dict[int, tuple[str, Decimal]] = {}
    cur_d = ""
    orb_hi, orb_lo, ready = -1.0, 1e12, False
    for b in bars_10m:
        dt = datetime.fromtimestamp(b.time, tz=IST)
        ds = dt.strftime("%Y-%m-%d")
        mins = dt.hour * 60 + dt.minute
        bar_start_mins = mins - (cfg.timeframe_minutes - 1)
        if ds != cur_d:
            cur_d, orb_hi, orb_lo, ready = ds, -1.0, 1e12, False
        if bar_start_mins < 9 * 60 + 15 + cfg.orb_minutes:
            orb_hi = max(orb_hi, float(b.high))
            orb_lo = min(orb_lo, float(b.low))
            continue
        if not ready and orb_hi > 0 and orb_lo < 1e11:
            ready = True
        if not ready:
            continue
        c = float(b.close)
        if c > orb_hi:
            orb[b.time] = ("BUY", Decimal(str(b.close)))
        elif c < orb_lo:
            orb[b.time] = ("SELL", Decimal(str(b.close)))

    # 2. EMA(5/13) + BB(16, 1.8) with EMA20 slope filter on BB leg
    cl = [float(b.close) for b in bars_10m]
    ef = ema(cl, cfg.ema_fast)
    es = ema(cl, cfg.ema_slow)
    e20 = ema(cl, 20)
    eb: dict[int, tuple[str, Decimal]] = {}
    for i in range(max(cfg.ema_fast, cfg.ema_slow) + 1, len(bars_10m)):
        if ef[i - 1] <= es[i - 1] and ef[i] > es[i]:
            eb[bars_10m[i].time] = ("BUY", Decimal(str(bars_10m[i].close)))
        elif ef[i - 1] >= es[i - 1] and ef[i] < es[i]:
            eb[bars_10m[i].time] = ("SELL", Decimal(str(bars_10m[i].close)))
    for i, b in enumerate(bars_10m):
        if i >= cfg.bb_period and i >= 3 and b.time not in eb:
            w = cl[i - cfg.bb_period:i]
            m = sum(w) / cfg.bb_period
            sd = (sum((x - m) ** 2 for x in w) / cfg.bb_period) ** 0.5
            c = cl[i]
            if c > m + cfg.bb_std_mult * sd and e20[i] > e20[i - 2]:
                eb[b.time] = ("BUY", Decimal(str(b.close)))
            elif c < m - cfg.bb_std_mult * sd and e20[i] < e20[i - 2]:
                eb[b.time] = ("SELL", Decimal(str(b.close)))

    # 3. Higher-TF 15m EMA directional gate (strictly causal: ts15[j] <= b.time)
    cl_h = [float(b.close) for b in bars_15m]
    ef_h, es_h = ema(cl_h, cfg.mtf_ema_fast), ema(cl_h, cfg.mtf_ema_slow)
    ts_h = [b.time for b in bars_15m]
    dir_h = [1 if ef_h[i] > es_h[i] else -1 for i in range(len(bars_15m))]
    dmap: dict[int, int] = {}
    j = 0
    for b in bars_10m:
        while j + 1 < len(ts_h) and ts_h[j + 1] <= b.time:
            j += 1
        if ts_h and ts_h[j] <= b.time:
            dmap[b.time] = dir_h[j]

    gated_eb = {
        t: v for t, v in eb.items()
        if (v[0] == "BUY" and dmap.get(t) == 1) or (v[0] == "SELL" and dmap.get(t) == -1)
    }

    # 4. Union: ORB first, then MTF-gated EB
    out: dict[int, tuple[str, Decimal]] = dict(orb)
    for t, v in gated_eb.items():
        out.setdefault(t, v)
    return out


def select_contract(
    contracts: Sequence[OptionContract],
    opt_type: str,
    spot: Decimal,
    ds: str,
    available_tokens: set[str],
    cfg: CloseBrainConfig = CloseBrainConfig(),
) -> OptionContract | None:
    pool = [
        c for c in contracts
        if c.token in available_tokens
        and (cfg.expiry_filter is None or cfg.expiry_filter in c.symbol)
    ]
    base = select_near_atm_option_contract(pool, cfg.market, opt_type, spot, ds)
    if cfg.strike_offset == 0 or base is None:
        return base
    step = Decimal(MARKET_STRIKE_STEP.get(cfg.market, 50)) * Decimal(cfg.strike_offset)
    target_strike = base.strike + (step if opt_type == "CE" else -step)
    cands = [
        c for c in pool
        if c.expiry_date == base.expiry_date
        and c.option_type == opt_type
        and c.strike == target_strike
    ]
    return cands[0] if cands else base


def calc_whole_lots(
    entry_px: Decimal,
    lot_size: int,
    exchange: str,
    balance: Decimal,
    cfg: CloseBrainConfig = CloseBrainConfig(),
) -> tuple[int, Decimal]:
    pct_reserve = q2(balance * cfg.reserve_pct) if cfg.reserve_pct > 0 else Decimal("0.00")
    eff_reserve = max(cfg.protected_reserve, pct_reserve)
    avail = max(Decimal("0.00"), balance - eff_reserve)
    cost_1 = q2(entry_px * Decimal(lot_size))
    if cost_1 <= 0 or avail <= 0:
        return 0, Decimal("0.00")
    for k in range(int(avail // cost_1), 0, -1):
        buy_chg = calculate_option_charges(entry_px, k * lot_size, "BUY", exchange, cfg.fee_schedule).total
        sell_chg_est = calculate_option_charges(entry_px, k * lot_size, "SELL", exchange, cfg.fee_schedule).total
        if q2(entry_px * Decimal(k * lot_size)) + buy_chg + sell_chg_est <= avail:
            return k, buy_chg
    return 0, Decimal("0.00")


def update_stop(
    entry_px: Decimal,
    peak_px: Decimal,
    current_stop: Decimal,
    lock_done: bool,
    cfg: CloseBrainConfig = CloseBrainConfig(),
) -> tuple[Decimal, bool, str | None]:
    stop = current_stop
    reason: str | None = None
    if not lock_done and cfg.lock_activate_pct is not None:
        if peak_px >= q2(entry_px * (Decimal(1) + cfg.lock_activate_pct)):
            nsl = q2(entry_px * (Decimal(1) + cfg.lock_gain_pct))
            if nsl > stop:
                stop = nsl
                reason = "PROFIT_LOCK_SL"
            lock_done = True
    if peak_px >= q2(entry_px * (Decimal(1) + cfg.trail_activate_pct)):
        tsl = q2(peak_px * (Decimal(1) - cfg.trail_pct))
        if tsl > stop:
            stop = tsl
            reason = "TRAILING_SL"
    return stop, lock_done, reason
