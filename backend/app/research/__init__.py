"""Controlled, zero-lookahead profitability research engine for AI Trader V2."""
from app.research.experiments import (
    ExperimentConfig,
    ExperimentReport,
    ResearchTrade,
    SignalAuditRecord,
    compute_causal_regime_features,
    rank_configs,
    run_experiment,
    select_option_by_offset,
)

__all__ = [
    "ExperimentConfig",
    "ExperimentReport",
    "ResearchTrade",
    "SignalAuditRecord",
    "compute_causal_regime_features",
    "rank_configs",
    "run_experiment",
    "select_option_by_offset",
]
