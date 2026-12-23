"""Independent NIFTY Quant Brain: EB(5/13, B16) + ST(10, 2.0) Union + Dynamic Exit Engine."""
from __future__ import annotations

from collections.abc import Sequence
from decimal import ROUND_HALF_UP, Decimal

from app.market_data.models import OHLCVBar

from .brain_config import NIFTY_DEFAULT_CONFIG, BrainConfig, BrainDecision, MarketRegime
from .capital_manager import CapitalManager

TWO_DP = Decimal("0.01")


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


def _supertrend_flips(bars: Sequence[OHLCVBar], atr_n: int = 10, mult: float = 2.0) -> dict[int, tuple[str, Decimal]]:
    trs: list[float] = []
    sigs: dict[int, tuple[str, Decimal]] = {}
    prev_c: float | None = None
    f_ub = f_lb = 0.0
    direction = 0
    for i, b in enumerate(bars):
        h, lo, c = float(b.high), float(b.low), float(b.close)
        tr = (h - lo) if prev_c is None else max(h - lo, abs(h - prev_c), abs(lo - prev_c))
        trs.append(tr)
        prev_c = c
        if len(trs) < atr_n:
            continue
        a = sum(trs[-atr_n:]) / atr_n
        hl2 = (h + lo) / 2.0
        b_ub, b_lb = hl2 + mult * a, hl2 - mult * a
        if direction == 0:
            f_ub, f_lb = b_ub, b_lb
            direction = 1 if c >= hl2 else -1
            continue
        pc = float(bars[i - 1].close)
        f_ub = b_ub if (b_ub < f_ub or pc > f_ub) else f_ub
        f_lb = b_lb if (b_lb > f_lb or pc < f_lb) else f_lb
        nd = 1 if (direction == -1 and c > f_ub) else (-1 if (direction == 1 and c < f_lb) else direction)
        if nd != direction:
            direction = nd
            sigs[b.time] = ("BUY" if direction == 1 else "SELL", Decimal(str(b.close)))
    return sigs


class NiftyQuantBrain:
    """Strictly NIFTY-isolated brain using Phase 23's verified EB(5/13, B16) + ST(10, 2.0) union."""

    def __init__(self, config: BrainConfig = NIFTY_DEFAULT_CONFIG) -> None:
        if config.market != "NIFTY":
            raise ValueError(f"NiftyQuantBrain rejected non-NIFTY config: {config.market}")
        self.config = config

    def generate_signals(self, bars_10m: Sequence[OHLCVBar]) -> dict[int, tuple[str, Decimal]]:
        cl = [float(b.close) for b in bars_10m]
        e5, e13, e20 = _ema(cl, 5), _ema(cl, 13), _ema(cl, 20)
        out: dict[int, tuple[str, Decimal]] = {}
        for i in range(14, len(bars_10m)):
            if e5[i - 1] <= e13[i - 1] and e5[i] > e13[i]:
                out[bars_10m[i].time] = ("BUY", Decimal(str(bars_10m[i].close)))
            elif e5[i - 1] >= e13[i - 1] and e5[i] < e13[i]:
                out[bars_10m[i].time] = ("SELL", Decimal(str(bars_10m[i].close)))
        for i, b in enumerate(bars_10m):
            if i >= 16 and i >= 3 and b.time not in out:
                w = cl[i - 16:i]
                m = sum(w) / 16.0
                sd = (sum((x - m) ** 2 for x in w) / 16.0) ** 0.5
                c = cl[i]
                if c > m + 1.8 * sd and e20[i] > e20[i - 2]:
                    out[b.time] = ("BUY", Decimal(str(b.close)))
                elif c < m - 1.8 * sd and e20[i] < e20[i - 2]:
                    out[b.time] = ("SELL", Decimal(str(b.close)))
        for t, v in _supertrend_flips(bars_10m, 10, 2.0).items():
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
        t_act = self.config.expiry_trail_activate_pct if (is_expiry and self.config.expiry_trail_activate_pct) else self.config.trail_activate_pct
        t_pct = self.config.expiry_trail_pct if (is_expiry and self.config.expiry_trail_pct) else self.config.trail_pct
        return BrainDecision(
            market="NIFTY",
            brain_id=self.config.brain_id,
            action="BUY_CE" if signal_action == "BUY" else "BUY_PE",
            instrument=option_symbol,
            entry_price=_q2(option_entry_px),
            stop_loss=sl,
            target=tp,
            trail_activate_pct=t_act,
            trail_pct=t_pct,
            lots=lots,
            confidence=0.80,
            regime=regime,
            reason="EB_ST_10M_CONFIRMED",
        )
