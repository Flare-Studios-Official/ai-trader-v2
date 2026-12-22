"""
Phase 2 multi-session validation, regime classification, walk-forward splitting,
and execution stress-testing utilities for AI Trader V2.

Strictly zero-lookahead for execution; regime classification is used ONLY for
post-hoc performance breakdown reporting (never fed back into trade decisions).
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from app.market_data.models import OHLCVBar
from app.replay.metrics import summarize
from app.research.experiments import ExperimentReport

TWO_DP = Decimal("0.01")


def _q2(val: Decimal) -> Decimal:
    return val.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def max_consecutive_losses(net_pnls: Sequence[Decimal]) -> int:
    worst = 0
    cur = 0
    for p in net_pnls:
        if p < 0:
            cur += 1
            if cur > worst:
                worst = cur
        else:
            cur = 0
    return worst


def classify_session_regime(bars: Sequence[OHLCVBar]) -> Dict[str, str]:
    """
    Post-hoc session label for reporting breakdown ONLY (never used as a live filter).
    Labels:
      - direction: BULLISH | BEARISH | SIDEWAYS
      - volatility: HIGH_VOL | LOW_VOL
    """
    if not bars:
        return {"direction": "UNKNOWN", "volatility": "UNKNOWN"}
    o = Decimal(str(bars[0].open))
    c = Decimal(str(bars[-1].close))
    hi = max(Decimal(str(b.high)) for b in bars)
    lo = min(Decimal(str(b.low)) for b in bars)
    rng = hi - lo
    ret_pct = ((c - o) * Decimal("100") / o) if o > 0 else Decimal("0")
    rng_pct = (rng * Decimal("100") / o) if o > 0 else Decimal("0")

    if ret_pct >= Decimal("0.35"):
        direction = "BULLISH"
    elif ret_pct <= Decimal("-0.35"):
        direction = "BEARISH"
    else:
        direction = "SIDEWAYS"

    volatility = "HIGH_VOL" if rng_pct >= Decimal("0.90") else "LOW_VOL"
    return {
        "direction": direction,
        "volatility": volatility,
        "return_pct": str(_q2(ret_pct)),
        "range_pct": str(_q2(rng_pct)),
    }


def chronological_splits(
    ordered_days: Sequence[str],
    dev_ratio: float = 0.50,
    val_ratio: float = 0.25,
) -> Dict[str, List[str]]:
    """
    Strict chronological dev / validation / OOS split without shuffling or leakage.
    """
    days = sorted(ordered_days)
    n = len(days)
    if n <= 2:
        return {"dev": days[:1], "val": [], "oos": days[1:]}
    dev_end = max(1, int(round(n * dev_ratio)))
    val_end = max(dev_end + 1, int(round(n * (dev_ratio + val_ratio))))
    if val_end >= n:
        val_end = n - 1
    return {
        "dev": days[:dev_end],
        "val": days[dev_end:val_end],
        "oos": days[val_end:],
    }


@dataclass(frozen=True)
class Phase2SummaryRow:
    name: str
    sessions: int
    trades: int
    trades_per_session: Decimal
    net_pnl: Decimal
    total_charges: Decimal
    win_rate_pct: Decimal
    profit_factor: Optional[Decimal]
    expectancy: Decimal
    avg_win: Optional[Decimal]
    avg_loss: Optional[Decimal]
    max_drawdown: Decimal
    max_consecutive_losses: int
    profitable_sessions_pct: Decimal
    per_day_net: Tuple[Tuple[str, Decimal], ...]


def summarize_phase2(name: str, reports: Sequence[ExperimentReport]) -> Phase2SummaryRow:
    ordered = sorted(reports, key=lambda r: r.day)
    all_pnls = [t.net_pnl for r in ordered for t in r.trades]
    start_cap = ordered[0].config.starting_capital if ordered else Decimal("30000.00")
    s = summarize(all_pnls, start_capital=start_cap)
    n_sess = len(ordered)
    prof_sess = sum(1 for r in ordered if r.summary.net_pnl > 0)
    tot_chg = _q2(sum((r.total_charges for r in ordered), Decimal("0")))
    mdd = min((r.summary.max_drawdown for r in ordered), default=Decimal("0.00"))
    return Phase2SummaryRow(
        name=name,
        sessions=n_sess,
        trades=s.trades,
        trades_per_session=_q2(Decimal(s.trades) / Decimal(n_sess)) if n_sess else Decimal("0.00"),
        net_pnl=_q2(s.net_pnl),
        total_charges=tot_chg,
        win_rate_pct=_q2(s.win_rate_pct) if s.win_rate_pct is not None else Decimal("0.00"),
        profit_factor=_q2(s.profit_factor) if s.profit_factor is not None else None,
        expectancy=_q2(s.expectancy) if s.expectancy is not None else Decimal("0.00"),
        avg_win=_q2(s.avg_win) if s.avg_win is not None else None,
        avg_loss=_q2(s.avg_loss) if s.avg_loss is not None else None,
        max_drawdown=_q2(mdd),
        max_consecutive_losses=max_consecutive_losses(all_pnls),
        profitable_sessions_pct=_q2(Decimal(prof_sess) * Decimal("100") / Decimal(n_sess)) if n_sess else Decimal("0.00"),
        per_day_net=tuple((r.day, _q2(r.summary.net_pnl)) for r in ordered),
    )


def breakdown_by_regime(
    reports: Sequence[ExperimentReport],
    day_regimes: Mapping[str, Mapping[str, str]],
) -> Dict[str, Dict[str, str]]:
    """Aggregates net P&L and trade counts by direction and volatility labels."""
    buckets: Dict[str, List[Decimal]] = {}
    for r in reports:
        reg = day_regimes.get(r.day, {})
        for key in (reg.get("direction", "UNKNOWN"), reg.get("volatility", "UNKNOWN")):
            buckets.setdefault(key, []).extend(t.net_pnl for t in r.trades)
    out: Dict[str, Dict[str, str]] = {}
    for k, pnls in sorted(buckets.items()):
        s = summarize(pnls)
        out[k] = {
            "trades": str(s.trades),
            "net_pnl": str(_q2(s.net_pnl)),
            "expectancy": str(_q2(s.expectancy)) if s.expectancy is not None else "0.00",
            "win_rate_pct": str(_q2(s.win_rate_pct)) if s.win_rate_pct is not None else "0.00",
        }
    return out
