"""APEX_NOVA_NIFTY_V1 — Final NIFTY Quant Brain (RESEARCH_ONLY, PRODUCTION_ENABLED=False)."""
from .brain_config import (
    APEX_NOVA_NIFTY_V1_CONFIG,
    NIFTY_DEFAULT_CONFIG,
    SENSEX_DEFAULT_CONFIG,
    BrainConfig,
    BrainDecision,
    MarketRegime,
)
from .capital_manager import CapitalManager, SharedPositionLock
from .nifty_brain import NiftyQuantBrain
from .sensex_brain import SensexQuantBrain

STRATEGY_NAME = "APEX_NOVA_NIFTY_V1"
PRODUCTION_ENABLED = False
REAL_TRADING_ENABLED = False

__all__ = [
    "APEX_NOVA_NIFTY_V1_CONFIG",
    "NIFTY_DEFAULT_CONFIG",
    "PRODUCTION_ENABLED",
    "REAL_TRADING_ENABLED",
    "SENSEX_DEFAULT_CONFIG",
    "STRATEGY_NAME",
    "BrainConfig",
    "BrainDecision",
    "CapitalManager",
    "MarketRegime",
    "NiftyQuantBrain",
    "SensexQuantBrain",
    "SharedPositionLock",
]
