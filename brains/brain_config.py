"""Shared configuration and decision contracts for independent NIFTY & SENSEX Quant Brains."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Literal

PRODUCTION_ENABLED = False
REAL_TRADING_ENABLED = False


class MarketRegime(str, Enum):
    ORDINARY = "ORDINARY"
    EXPIRY = "EXPIRY"
    HIGH_VOLATILITY = "HIGH_VOLATILITY"
    LOW_VOLATILITY = "LOW_VOLATILITY"
    TRENDING = "TRENDING"
    SIDEWAYS = "SIDEWAYS"


@dataclass(frozen=True)
class BrainConfig:
    brain_id: str
    market: Literal["NIFTY", "SENSEX"]
    exchange: Literal["NFO", "BFO"]
    lot_size: int
    timeframe_minutes: int
    starting_capital: Decimal = Decimal("30000.00")
    protected_reserve: Decimal = Decimal("0.00")
    sl_pct: Decimal = Decimal("0.08")
    tp_pct: Decimal | None = None
    lock_activate_pct: Decimal | None = Decimal("0.18")
    lock_gain_pct: Decimal = Decimal("0.08")
    trail_activate_pct: Decimal | None = Decimal("0.10")
    trail_pct: Decimal | None = Decimal("0.04")
    # Expiry-specific overrides (never forced wider without evidence)
    expiry_trail_activate_pct: Decimal | None = None
    expiry_trail_pct: Decimal | None = None
    open_hhmm_ist: str = "09:15"
    entry_cutoff_hhmm_ist: str = "14:45"
    force_close_hhmm_ist: str = "15:20"
    slippage_bps: Decimal = Decimal(10)
    production_enabled: bool = False
    real_trading_enabled: bool = False

    def __post_init__(self) -> None:
        if self.market == "NIFTY" and self.exchange != "NFO":
            raise ValueError("NIFTY brain must use NFO exchange")
        if self.market == "SENSEX" and self.exchange != "BFO":
            raise ValueError("SENSEX brain must use BFO exchange")
        if self.production_enabled or self.real_trading_enabled:
            raise ValueError("Safety violation: research brains must keep production & real trading disabled")


NIFTY_DEFAULT_CONFIG = BrainConfig(
    brain_id="NIFTY_QUANT_BRAIN_EB_ST_10M_SL8_A10_D4_V1",
    market="NIFTY",
    exchange="NFO",
    lot_size=65,
    timeframe_minutes=10,
    starting_capital=Decimal("30000.00"),
    protected_reserve=Decimal("0.00"),
    sl_pct=Decimal("0.08"),
    tp_pct=None,
    lock_activate_pct=Decimal("0.18"),
    lock_gain_pct=Decimal("0.08"),
    trail_activate_pct=Decimal("0.10"),
    trail_pct=Decimal("0.04"),
    expiry_trail_activate_pct=Decimal("0.15"),
    expiry_trail_pct=Decimal("0.06"),
)

SENSEX_DEFAULT_CONFIG = BrainConfig(
    brain_id="SENSEX_QUANT_BRAIN_ORB_10M_SL12_A15_D6_V1",
    market="SENSEX",
    exchange="BFO",
    lot_size=20,
    timeframe_minutes=10,
    starting_capital=Decimal("30000.00"),
    protected_reserve=Decimal("0.00"),
    sl_pct=Decimal("0.12"),
    tp_pct=None,
    lock_activate_pct=Decimal("0.18"),
    lock_gain_pct=Decimal("0.08"),
    trail_activate_pct=Decimal("0.15"),
    trail_pct=Decimal("0.06"),
    expiry_trail_activate_pct=Decimal("0.15"),
    expiry_trail_pct=Decimal("0.06"),
)


@dataclass(frozen=True)
class BrainDecision:
    market: Literal["NIFTY", "SENSEX"]
    brain_id: str
    action: Literal["BUY_CE", "BUY_PE", "NO_TRADE"]
    instrument: str | None
    entry_price: Decimal | None
    stop_loss: Decimal | None
    target: Decimal | None
    trail_activate_pct: Decimal | None
    trail_pct: Decimal | None
    lots: int
    confidence: float
    regime: MarketRegime
    reason: str
