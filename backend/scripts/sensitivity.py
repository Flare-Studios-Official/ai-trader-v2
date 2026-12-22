"""
Cost-sensitivity evaluation harness for FullReplayEngine.
Runs the exact same market data and unmodified ApexPulse V13 brain across a slippage grid.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict

SLIPPAGE_GRID_BPS = (Decimal("0"), Decimal("10"), Decimal("25"), Decimal("50"))


def run_cost_grid(
    calendar: Any,
    bars: Dict[str, Any],
    contracts: Dict[str, Any],
    option_bars: Dict[str, Any],
    trading_date: Any,
    warmup: Dict[str, Any] | None = None,
    entry_cutoff_seconds: int = 0,
    fill_on_next_bar: bool = True,
) -> Dict[Decimal, Any]:
    """Same data, same brain, only fill cost varies. Returns {bps: ReplayReportRecord}."""
    from app.replay.engine import FullReplayEngine

    results: Dict[Decimal, Any] = {}
    for bps in SLIPPAGE_GRID_BPS:
        eng = FullReplayEngine(
            calendar,
            slippage_bps=bps,
            entry_cutoff_seconds=entry_cutoff_seconds,
            fill_on_next_bar=fill_on_next_bar,
        )
        _, report = eng.run_consolidated_replay(
            underlying_bars_by_market=bars,
            option_contracts_by_market=contracts,
            option_bars_by_token=option_bars,
            trading_date=trading_date,
            warmup_bars_by_market=warmup,
        )
        results[bps] = report
    return results
