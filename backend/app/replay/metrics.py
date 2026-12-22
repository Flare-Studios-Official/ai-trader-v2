"""
Pure Decimal-exact performance metrics and walk-forward window utilities.
No strategy logic, no external dependencies.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Iterator, List, Optional, Sequence, Tuple


@dataclass(frozen=True)
class PerformanceSummary:
    trades: int
    net_pnl: Decimal
    win_rate_pct: Optional[Decimal]
    avg_win: Optional[Decimal]
    avg_loss: Optional[Decimal]        # negative number
    profit_factor: Optional[Decimal]
    max_drawdown: Decimal              # <= 0
    expectancy: Optional[Decimal]      # net per trade


def summarize(
    net_pnls: Sequence[Decimal],
    start_capital: Decimal = Decimal("30000"),
) -> PerformanceSummary:
    n = len(net_pnls)
    if n == 0:
        return PerformanceSummary(
            0, Decimal("0"), None, None, None, None, Decimal("0"), None
        )
    wins = [p for p in net_pnls if p > 0]
    losses = [p for p in net_pnls if p < 0]
    gross_win = sum(wins, Decimal("0"))
    gross_loss = -sum(losses, Decimal("0"))
    equity, peak, mdd = start_capital, start_capital, Decimal("0")
    for p in net_pnls:
        equity += p
        if equity > peak:
            peak = equity
        dd = equity - peak
        if dd < mdd:
            mdd = dd
    total = sum(net_pnls, Decimal("0"))
    return PerformanceSummary(
        trades=n,
        net_pnl=total,
        win_rate_pct=Decimal(len(wins)) * Decimal("100") / Decimal(n),
        avg_win=gross_win / Decimal(len(wins)) if wins else None,
        avg_loss=-(gross_loss / Decimal(len(losses))) if losses else None,
        profit_factor=gross_win / gross_loss if gross_loss else None,
        max_drawdown=mdd,
        expectancy=total / Decimal(n),
    )


def walk_forward_windows(
    dates: Sequence[str],
    window: int = 20,
) -> Iterator[Tuple[List[str], List[str]]]:
    """
    Non-overlapping test windows of `window` sessions, ascending.
    Yields (history_dates, test_dates). Parameters are FROZEN, so history is used
    only for warmup/diagnostics, never for choosing settings.
    """
    ordered = sorted(dates)
    for i in range(window, len(ordered) - window + 1, window):
        yield ordered[:i], ordered[i : i + window]
