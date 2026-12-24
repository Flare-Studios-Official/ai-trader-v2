"""Configuration and decision contracts for APEX_NOVA_NIFTY_V1 (RESEARCH_ONLY)."""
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
    orb_minutes: int = 15
    ema_fast: int = 5
    ema_slow: int = 13
    bb_period: int = 16
    bb_std_mult: float = 1.8
    mtf_timeframe_minutes: int = 15
    mtf_ema_fast: int = 8
    mtf_ema_slow: int = 21
    strike_offset: int = 0  # 0 = ATM
    starting_capital: Decimal = Decimal("30000.00")
    protected_reserve: Decimal = Decimal("0.00")
    reserve_pct: Decimal = Decimal("0.00")
    sl_pct: Decimal = Decimal("0.12")
    tp_pct: Decimal | None = Decimal("0.35")
    lock_activate_pct: Decimal | None = None
    lock_gain_pct: Decimal = Decimal("0.00")
    trail_activate_pct: Decimal | None = Decimal("0.16")
    trail_pct: Decimal | None = Decimal("0.05")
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


# Final NIFTY Brain: APEX_NOVA_NIFTY_V1
# 15d INCL Dec 22: +₹91,020.02 (12/15 green, PF 3.75, WR 66.7%, 100 bps +₹48,024, 150 bps +₹37,369)
# 15d EXCL Dec 22: +₹61,940.10 (11/15 green, PF 3.05, LODO 15/15, 100 bps +₹36,323, 150 bps +₹21,196)
APEX_NOVA_NIFTY_V1_CONFIG = BrainConfig(
    brain_id="APEX_NOVA_NIFTY_V1",
    market="NIFTY",
    exchange="NFO",
    lot_size=65,
    timeframe_minutes=10,
    orb_minutes=10,  # True 10m ORB (09:15-09:24 on end-stamped 10m bars)
    ema_fast=5,
    ema_slow=13,
    bb_period=16,
    bb_std_mult=1.8,
    mtf_timeframe_minutes=15,
    mtf_ema_fast=9,
    mtf_ema_slow=21,
    strike_offset=0,
    starting_capital=Decimal("30000.00"),
    protected_reserve=Decimal("0.00"),
    reserve_pct=Decimal("0.00"),
    sl_pct=Decimal("0.12"),
    tp_pct=Decimal("0.35"),
    lock_activate_pct=None,
    lock_gain_pct=Decimal("0.00"),
    trail_activate_pct=Decimal("0.16"),
    trail_pct=Decimal("0.05"),
)

NIFTY_DEFAULT_CONFIG = APEX_NOVA_NIFTY_V1_CONFIG

# Compatibility config for SensexQuantBrain (no SENSEX strategy behavior changed)
SENSEX_DEFAULT_CONFIG = BrainConfig(
    brain_id="SENSEX_ORB_10M_SL12_A15_D6_V1",
    market="SENSEX",
    exchange="BFO",
    lot_size=20,
    timeframe_minutes=10,
    orb_minutes=15,
    strike_offset=0,
    starting_capital=Decimal("30000.00"),
    protected_reserve=Decimal("0.00"),
    reserve_pct=Decimal("0.05"),
    sl_pct=Decimal("0.12"),
    tp_pct=None,
    lock_activate_pct=Decimal("0.10"),
    lock_gain_pct=Decimal("0.05"),
    trail_activate_pct=Decimal("0.15"),
    trail_pct=Decimal("0.06"),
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
