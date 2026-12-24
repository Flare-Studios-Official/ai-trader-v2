"""
FINAL NIFTY BRAIN: NIFTY_10M_MTF821_ORB_EB_O0_SL12_A14_D5_TP35_V1

Saved as our final research brain inside final-brains/nifty-brain/.
Updated to true 10m ORB (09:15-09:24), MTF EMA 9/21, trail +16%/5%, lock disabled, 0% reserve,
expiry-agnostic available-token selection, and buy+sell charges in lot sizing.

SAFETY: RESEARCH_ONLY — PRODUCTION_ENABLED = False, REAL_TRADING_ENABLED = False.
"""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path
import sys

_CB = Path(__file__).resolve().parents[2] / "close-brains"
if str(_CB) not in sys.path:
    sys.path.insert(0, str(_CB))

from nifty_mtf_orb_eb_o1_sl12_a15_d6 import (
    FEE_IN_OPT_2026_V1,
    CloseBrainConfig,
    calc_whole_lots,
    generate_mtf_orb_eb_signals,
    q2,
    select_contract,
    update_stop,
)

STRATEGY_ID = "NIFTY_10M_MTF821_ORB_EB_O0_SL12_A14_D5_TP35_V1"
PRODUCTION_ENABLED = False
REAL_TRADING_ENABLED = False

FINAL_CONFIG = CloseBrainConfig(
    strategy_id=STRATEGY_ID,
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
    strike_offset=0,  # ATM
    starting_capital=Decimal("30000.00"),
    protected_reserve=Decimal("0.00"),
    reserve_pct=Decimal("0.00"),
    sl_pct=Decimal("0.12"),
    tp_pct=Decimal("0.35"),
    lock_activate_pct=None,
    lock_gain_pct=Decimal("0.00"),
    trail_activate_pct=Decimal("0.16"),
    trail_pct=Decimal("0.05"),
    open_hhmm_ist="09:15",
    entry_cutoff_hhmm_ist="14:45",
    force_close_hhmm_ist="15:20",
    slippage_bps=Decimal(10),
    fee_schedule=FEE_IN_OPT_2026_V1,
)

__all__ = [
    "FEE_IN_OPT_2026_V1",
    "FINAL_CONFIG",
    "PRODUCTION_ENABLED",
    "REAL_TRADING_ENABLED",
    "STRATEGY_ID",
    "CloseBrainConfig",
    "calc_whole_lots",
    "generate_mtf_orb_eb_signals",
    "q2",
    "select_contract",
    "update_stop",
]
