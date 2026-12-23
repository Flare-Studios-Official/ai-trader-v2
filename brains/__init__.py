"""Independent NIFTY & SENSEX Quant Brains (RESEARCH_ONLY, PRODUCTION_ENABLED=False)."""
from .brain_config import (
    NIFTY_DEFAULT_CONFIG,
    SENSEX_DEFAULT_CONFIG,
    BrainConfig,
    BrainDecision,
    MarketRegime,
)
from .capital_manager import CapitalManager, SharedPositionLock
from .nifty_brain import NiftyQuantBrain
from .sensex_brain import SensexQuantBrain

PRODUCTION_ENABLED = False
REAL_TRADING_ENABLED = False

__all__ = [
    "NIFTY_DEFAULT_CONFIG",
    "PRODUCTION_ENABLED",
    "REAL_TRADING_ENABLED",
    "SENSEX_DEFAULT_CONFIG",
    "BrainConfig",
    "BrainDecision",
    "CapitalManager",
    "MarketRegime",
    "NiftyQuantBrain",
    "SensexQuantBrain",
    "SharedPositionLock",
]
