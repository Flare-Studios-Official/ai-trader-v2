"""Independent SENSEX Quant Brain: Opening-Range Breakout (15m range on 10m bars, BFO)."""
from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from app.calendar.exchange_calendar import IST
from app.market_data.models import OHLCVBar

from .brain_config import (
    SENSEX_DEFAULT_CONFIG,
    BrainConfig,
    BrainDecision,
    MarketRegime,
)
from .capital_manager import CapitalManager

TWO_DP = Decimal("0.01")
SESSION_OPEN_M = 9 * 60 + 15


def _q2(v: Decimal) -> Decimal:
    return v.quantize(TWO_DP, rounding=ROUND_HALF_UP)


class SensexQuantBrain:
    """Strictly SENSEX-isolated brain using Phase 23's verified ORB(15m) on 10m BFO bars."""

    def __init__(self, config: BrainConfig = SENSEX_DEFAULT_CONFIG) -> None:
        if config.market != "SENSEX":
            raise ValueError(f"SensexQuantBrain rejected non-SENSEX config: {config.market}")
        self.config = config

    def generate_signals(self, bars_10m: Sequence[OHLCVBar], range_mins: int = 15) -> dict[int, tuple[str, Decimal]]:
        out: dict[int, tuple[str, Decimal]] = {}
        cur_d = ""
        orb_hi, orb_lo = -1.0, 1e12
        ready = False
        for b in bars_10m:
            dt = datetime.fromtimestamp(b.time, tz=IST)
            ds = dt.strftime("%Y-%m-%d")
            mins = dt.hour * 60 + dt.minute
            if ds != cur_d:
                cur_d, orb_hi, orb_lo, ready = ds, -1.0, 1e12, False
            if mins < SESSION_OPEN_M + range_mins:
                orb_hi = max(orb_hi, float(b.high))
                orb_lo = min(orb_lo, float(b.low))
                continue
            if not ready and orb_hi > 0 and orb_lo < 1e11:
                ready = True
            if not ready:
                continue
            c = float(b.close)
            if c > orb_hi:
                out[b.time] = ("BUY", Decimal(str(b.close)))
            elif c < orb_lo:
                out[b.time] = ("SELL", Decimal(str(b.close)))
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
            return BrainDecision("SENSEX", self.config.brain_id, "NO_TRADE", None, None, None, None, None, None, 0, 0.0, regime, "NO_VALID_SIGNAL_OR_OPTION")
        lots, _ = capital.calculate_whole_lots(option_entry_px, self.config.lot_size, self.config.exchange)
        if lots <= 0:
            return BrainDecision("SENSEX", self.config.brain_id, "NO_TRADE", option_symbol, option_entry_px, None, None, None, None, 0, 0.0, regime, "INSUFFICIENT_CAPITAL")
        if capital.lock.active_market is not None:
            return BrainDecision("SENSEX", self.config.brain_id, "NO_TRADE", option_symbol, option_entry_px, None, None, None, None, 0, 0.0, regime, "CAPITAL_LOCKED_BY_OTHER_POSITION")
        sl = _q2(max(Decimal("0.05"), option_entry_px * (Decimal(1) - self.config.sl_pct)))
        t_act = self.config.expiry_trail_activate_pct if (is_expiry and self.config.expiry_trail_activate_pct) else self.config.trail_activate_pct
        t_pct = self.config.expiry_trail_pct if (is_expiry and self.config.expiry_trail_pct) else self.config.trail_pct
        return BrainDecision(
            market="SENSEX",
            brain_id=self.config.brain_id,
            action="BUY_CE" if signal_action == "BUY" else "BUY_PE",
            instrument=option_symbol,
            entry_price=_q2(option_entry_px),
            stop_loss=sl,
            target=None,
            trail_activate_pct=t_act,
            trail_pct=t_pct,
            lots=lots,
            confidence=0.65,
            regime=regime,
            reason="SENSEX_ORB_10M_CONFIRMED",
        )
