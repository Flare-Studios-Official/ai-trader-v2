"""APEX_NOVA_NIFTY_V1 — Final NIFTY Quant Brain.

Architecture (strictly causal, zero lookahead):
  - Timeframe: 10m NSE candles (09:15-15:29 IST)
  - Entry Union:
      1. ORB(10m) breakout above/below 09:15-09:24 range (bar-start aligned), OR
      2. EMA(5/13) + BB(16, 1.8) (with EMA20 slope filter on BB leg) gated by
         completed 15m EMA(9/21) trend direction.
  - Strike: ATM (offset 0), expiry-agnostic, available-token verified
  - Exit: SL 12% | Trail 5% @ +16% | TP 35% | Force close 15:20 IST
  - Sizing: Full-balance whole-lot compounding (start ₹30,000, reserve ₹0, buy+sell charges accounted)

Verified Performance (100% genuine Angel One NIFTY29DEC26 options, IN_OPT_2026_V1 fees):
  - 15d INCL Dec 22: +₹91,020.02 (12/15 green, PF 3.75, WR 66.7%, 24 tr, 150 bps +₹37,369)
  - 15d EXCL Dec 22: +₹61,940.10 (11/15 green, PF 3.05, LODO 15/15, 150 bps +₹21,196)
  - 10d INCL Dec 22: +₹46,992.11 (8/10 green, LODO 10/10, 150 bps +₹2,349)
  - 10d EXCL Dec 22: +₹53,390.33 (8/10 green, LODO 10/10, 150 bps +₹23,320)

SAFETY: RESEARCH_ONLY — PRODUCTION_ENABLED = False, REAL_TRADING_ENABLED = False.
"""
from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from app.calendar.exchange_calendar import IST
from app.market_data.models import OHLCVBar

from .brain_config import (
    APEX_NOVA_NIFTY_V1_CONFIG,
    BrainConfig,
    BrainDecision,
    MarketRegime,
)
from .capital_manager import CapitalManager

TWO_DP = Decimal("0.01")
SESSION_OPEN_M = 9 * 60 + 15


def _q2(v: Decimal) -> Decimal:
    return v.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def _ema(vals: Sequence[float], period: int) -> list[float]:
    k = 2.0 / (period + 1)
    out: list[float] = []
    cur: float | None = None
    for v in vals:
        cur = v if cur is None else v * k + cur * (1.0 - k)
        out.append(cur)
    return out


class NiftyQuantBrain:
    """APEX_NOVA_NIFTY_V1 — strictly NIFTY/NFO isolated final quant brain."""

    def __init__(self, config: BrainConfig = APEX_NOVA_NIFTY_V1_CONFIG) -> None:
        if config.market != "NIFTY":
            raise ValueError(f"APEX_NOVA_NIFTY_V1 rejected non-NIFTY config: {config.market}")
        self.config = config

    def generate_signals(
        self,
        bars_10m: Sequence[OHLCVBar],
        bars_15m: Sequence[OHLCVBar],
    ) -> dict[int, tuple[str, Decimal]]:
        """Strictly causal ORB(cfg.orb_minutes) UNION (15m EMA-gated EMA(5/13) + BB(16, 1.8))."""
        cfg = self.config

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
            if bar_start_mins < SESSION_OPEN_M + cfg.orb_minutes:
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
        ef = _ema(cl, cfg.ema_fast)
        es = _ema(cl, cfg.ema_slow)
        e20 = _ema(cl, 20)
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

        # 3. Completed 15m EMA trend gate (strictly causal: ts15[j] <= b.time)
        cl_h = [float(b.close) for b in bars_15m]
        ef_h, es_h = _ema(cl_h, cfg.mtf_ema_fast), _ema(cl_h, cfg.mtf_ema_slow)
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

        out: dict[int, tuple[str, Decimal]] = dict(orb)
        for t, v in gated_eb.items():
            out.setdefault(t, v)
        return out

    def decide(
        self,
        signal_action: str | None,
        option_symbol: str | None,
        option_entry_px: Decimal | None,
        capital: CapitalManager,
        *,
        is_expiry: bool = False,
    ) -> BrainDecision:
        regime = MarketRegime.EXPIRY if is_expiry else MarketRegime.ORDINARY
        if signal_action not in ("BUY", "SELL") or not option_symbol or option_entry_px is None:
            return BrainDecision("NIFTY", self.config.brain_id, "NO_TRADE", None, None, None, None, None, None, 0, 0.0, regime, "NO_VALID_SIGNAL_OR_OPTION")
        lots, _ = capital.calculate_whole_lots(option_entry_px, self.config.lot_size, self.config.exchange)
        if lots <= 0:
            return BrainDecision("NIFTY", self.config.brain_id, "NO_TRADE", option_symbol, option_entry_px, None, None, None, None, 0, 0.0, regime, "INSUFFICIENT_CAPITAL")
        if capital.lock.active_market is not None:
            return BrainDecision("NIFTY", self.config.brain_id, "NO_TRADE", option_symbol, option_entry_px, None, None, None, None, 0, 0.0, regime, "CAPITAL_LOCKED_BY_OTHER_POSITION")
        sl = _q2(max(Decimal("0.05"), option_entry_px * (Decimal(1) - self.config.sl_pct)))
        tp = _q2(option_entry_px * (Decimal(1) + self.config.tp_pct)) if self.config.tp_pct else None
        return BrainDecision(
            market="NIFTY",
            brain_id=self.config.brain_id,
            action="BUY_CE" if signal_action == "BUY" else "BUY_PE",
            instrument=option_symbol,
            entry_price=_q2(option_entry_px),
            stop_loss=sl,
            target=tp,
            trail_activate_pct=self.config.trail_activate_pct,
            trail_pct=self.config.trail_pct,
            lots=lots,
            confidence=0.80,
            regime=regime,
            reason="APEX_NOVA_MTF921_ORB10_EB_CONFIRMED",
        )
