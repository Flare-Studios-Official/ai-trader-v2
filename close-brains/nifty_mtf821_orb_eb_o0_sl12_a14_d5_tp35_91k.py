"""
CLOSE-BRAIN #5 (HIGH-BPS STABILITY CHAMPION): NIFTY_10M_MTF821_ORB_EB_O0_SL12_A14_D5_TP35_V1

Updated to true 10m ORB (09:15-09:24), MTF EMA 9/21, trail +16%/5%, lock disabled, 0% reserve,
expiry-agnostic available-token selection, and buy+sell charges in lot sizing.
SAFETY: RESEARCH_ONLY — PRODUCTION_ENABLED = False, REAL_TRADING_ENABLED = False.
"""
from __future__ import annotations

from decimal import Decimal

from nifty_mtf_orb_eb_o1_sl12_a15_d6 import (
    CloseBrainConfig,
    calc_whole_lots,
    generate_mtf_orb_eb_signals,
    select_contract,
    update_stop,
)

STRATEGY_ID = "NIFTY_10M_MTF821_ORB_EB_O0_SL12_A14_D5_TP35_V1"
PRODUCTION_ENABLED = False
REAL_TRADING_ENABLED = False

CONFIG = CloseBrainConfig(
    strategy_id=STRATEGY_ID,
    orb_minutes=10,
    mtf_ema_fast=9,
    mtf_ema_slow=21,
    strike_offset=0,  # ATM (strongest liquidity & high-BPS survival)
    sl_pct=Decimal("0.12"),
    tp_pct=Decimal("0.35"),
    lock_activate_pct=None,
    lock_gain_pct=Decimal("0.00"),
    trail_activate_pct=Decimal("0.16"),
    trail_pct=Decimal("0.05"),
    reserve_pct=Decimal("0.00"),
)

__all__ = [
    "CONFIG",
    "PRODUCTION_ENABLED",
    "REAL_TRADING_ENABLED",
    "STRATEGY_ID",
    "calc_whole_lots",
    "generate_mtf_orb_eb_signals",
    "select_contract",
    "update_stop",
]
