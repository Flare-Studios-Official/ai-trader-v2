"""
Production Bollinger Bands 20/2 (10m) primary strategy brain for AI Trader V2.

Exact promotion of research experiment `C11_BB20_10m_FC` (+₹21,601.91 net over
9 real NIFTY29DEC26 sessions, 7 trades, 71.4% WR, PF 9.99, MDD -₹2,124.61).

Source disclosure:
- This strategy is a NEW independent Python brain originating from the local
  76-experiment research lab (`C11_BB20_10m_FC` in `advanced_lab_40.py`).
- It is NOT part of the original Pine Script V13 (`pine-python/Pine-script.txt`)
  or ApexPulse (`backend/app/strategy/vendor/apexpulse.py`).
- Research caveats: SMALL_N(7) trades, OOS (Dec 21-22) = -₹878.33; monitor in
  paper-only mode across 20-40+ forward sessions before drawing conclusions.

Exact rules (100% matched to C11_BB20_10m_FC):
- Strategy ID: BOLLINGER_20_2_10M
- Strategy Version: bollinger-20-2-10m-v1.0.0
- Decision Timeframe: 10m COMPLETED exchange-aligned candles ONLY (09:15 IST anchor)
- Period: 20 strictly PRIOR completed 10m candle closes (zero lookahead!)
- Moving Average: Simple Moving Average (SMA)
- Standard Deviation: POPULATION standard deviation (`sqrt(sum((x - mean)^2) / N)`)
- Multiplier: 2.0
- Position Sizing: `full_capital` (100% of available capital above ₹5,000 reserve, whole lots only)
- Stop-loss: None (opposite confirmed signal reversal or 15:20 IST force-close)
- Signal logic:
    upper = mean + 2.0 * sd
    lower = mean - 2.0 * sd
    if close > upper and state != "BUY"   -> BUY  (buy CE), state = "BUY"
    elif close < lower and state != "SELL" -> SELL (buy PE), state = "SELL"
    else -> HOLD
- SELL means buying a PE option (never naked shorting).
- Keeps BOLLINGER_20_2_15M, DONCHIAN_10_15M, and immutable ApexPulse V13 untouched as reference brains.
"""
from __future__ import annotations

import base64
import json
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Deque, Dict, Iterable, List, Optional

from app.market_data.models import OHLCVBar
from app.strategy.adapter import StrategySignal

BOLLINGER_10M_STRATEGY_ID = "BOLLINGER_20_2_10M"
BOLLINGER_10M_STRATEGY_VERSION = "bollinger-20-2-10m-v1.0.0"
BOLLINGER_10M_TIMEFRAME = "10m"
BOLLINGER_10M_SIZING_POLICY = "full_capital"
BOLLINGER_10M_PERIOD = 20
BOLLINGER_10M_MULT = 2.0


@dataclass(frozen=True)
class Bollinger10mSnapshot:
    market: str
    timeframe: str
    period: int
    mult: float
    sizing_policy: str
    strategy_id: str
    strategy_version: str
    state: Optional[str]
    bars_seen: int
    last_candle_epoch: Optional[int]
    last_basis: Optional[float]
    last_upper: Optional[float]
    last_lower: Optional[float]


class Bollinger20x2x10mBrain:
    """
    Deterministic, stateful Bollinger Bands (20, 2.0, population std dev) breakout
    brain on strictly completed 10-minute candles (`C11_BB20_10m_FC`).

    Guarantees:
    - Uses ONLY strictly prior `period` completed 10m closes (zero lookahead).
    - Uses SMA basis and population standard deviation (`variance / period`).
    - Incomplete candles (confirmed=False) and duplicate/out-of-order epochs NEVER mutate state.
    - Exact JSON state serialization/restoration for worker restart recovery.
    """

    def __init__(
        self,
        market: str,
        account_mode: str = "LIVE_PAPER",
        period: int = BOLLINGER_10M_PERIOD,
        mult: float = BOLLINGER_10M_MULT,
    ) -> None:
        if period < 2:
            raise ValueError(f"Bollinger period must be >= 2, got {period}")
        if mult <= 0:
            raise ValueError(f"Bollinger multiplier must be > 0, got {mult}")
        self.market = market
        self.account_mode = account_mode
        self.period = period
        self.mult = float(mult)
        self.strategy_id = BOLLINGER_10M_STRATEGY_ID
        self.strategy_version = BOLLINGER_10M_STRATEGY_VERSION
        self.timeframe = BOLLINGER_10M_TIMEFRAME
        self.sizing_policy = BOLLINGER_10M_SIZING_POLICY
        self._closes: Deque[float] = deque(maxlen=period)
        self.state: Optional[str] = None  # None | "BUY" | "SELL"
        self.bars_seen: int = 0
        self.last_candle_epoch: Optional[int] = None
        self.last_basis: Optional[float] = None
        self.last_upper: Optional[float] = None
        self.last_lower: Optional[float] = None

    def build_idempotency_key(self, candle_epoch: int, action: str) -> str:
        return f"{self.account_mode}:{self.strategy_version}:{self.market}:{candle_epoch}:{action}"

    def process_bar(self, bar: OHLCVBar, confirmed: bool = True) -> StrategySignal:
        candle_iso = datetime.fromtimestamp(bar.time, tz=timezone.utc).isoformat()
        close_d = Decimal(str(bar.close))
        close_f = float(bar.close)

        if not confirmed:
            return StrategySignal(
                idempotency_key=self.build_idempotency_key(bar.time, "HOLD"),
                market=self.market,
                strategy_version=self.strategy_version,
                strategy_sha256="BOLLINGER_NATIVE_20_2_10M",
                action="HOLD",
                option_type=None,
                confirmed=False,
                signal_status="FORMING",
                candle_time_utc=candle_iso,
                candle_epoch=bar.time,
                close_price=close_d,
                trend_dir=1 if self.state == "BUY" else (-1 if self.state == "SELL" else 0),
                st_baseline=float(self.last_basis if self.last_basis is not None else close_f),
                quality_score=None,
                quality_tier=None,
                fuel_state=None,
                alert_message=None,
                tooltip="Incomplete 10m candle ignored for strategy decision.",
                bar_index=self.bars_seen,
                raw_values={
                    "strategy_id": self.strategy_id,
                    "timeframe": self.timeframe,
                    "sizing_policy": self.sizing_policy,
                    "period": self.period,
                    "mult": self.mult,
                    "stddev_type": "population",
                    "reason": "INCOMPLETE_CANDLE",
                },
            )

        if self.last_candle_epoch is not None and bar.time <= self.last_candle_epoch:
            return StrategySignal(
                idempotency_key=self.build_idempotency_key(bar.time, "HOLD"),
                market=self.market,
                strategy_version=self.strategy_version,
                strategy_sha256="BOLLINGER_NATIVE_20_2_10M",
                action="HOLD",
                option_type=None,
                confirmed=True,
                signal_status="CONFIRMED",
                candle_time_utc=candle_iso,
                candle_epoch=bar.time,
                close_price=close_d,
                trend_dir=1 if self.state == "BUY" else (-1 if self.state == "SELL" else 0),
                st_baseline=float(self.last_basis if self.last_basis is not None else close_f),
                quality_score=None,
                quality_tier=None,
                fuel_state=None,
                alert_message=None,
                tooltip="Duplicate/out-of-order 10m candle ignored.",
                bar_index=self.bars_seen,
                raw_values={
                    "strategy_id": self.strategy_id,
                    "timeframe": self.timeframe,
                    "sizing_policy": self.sizing_policy,
                    "period": self.period,
                    "mult": self.mult,
                    "stddev_type": "population",
                    "reason": "DUPLICATE_OR_OUT_OF_ORDER_CANDLE",
                },
            )

        action = "HOLD"
        option_type: Optional[str] = None
        basis: Optional[float] = None
        upper: Optional[float] = None
        lower: Optional[float] = None
        reason = "WARMUP"

        if len(self._closes) >= self.period:
            win = self._closes
            mean = sum(win) / self.period
            sd = (sum((x - mean) ** 2 for x in win) / self.period) ** 0.5
            basis = mean
            upper = mean + self.mult * sd
            lower = mean - self.mult * sd
            self.last_basis = basis
            self.last_upper = upper
            self.last_lower = lower
            if close_f > upper and self.state != "BUY":
                action = "BUY"
                option_type = "CE"
                self.state = "BUY"
                reason = "BREAKOUT_ABOVE_UPPER_BAND"
            elif close_f < lower and self.state != "SELL":
                action = "SELL"
                option_type = "PE"
                self.state = "SELL"
                reason = "BREAKDOWN_BELOW_LOWER_BAND"
            else:
                reason = "INSIDE_BANDS_OR_SAME_TREND"

        # Advance window strictly AFTER evaluating the current bar (zero lookahead!)
        self._closes.append(close_f)
        self.last_candle_epoch = bar.time
        bar_idx = self.bars_seen
        self.bars_seen += 1

        trend_dir = 1 if self.state == "BUY" else (-1 if self.state == "SELL" else 0)
        alert_msg = None
        if action == "BUY" and upper is not None:
            alert_msg = f"BOLLINGER 20/2 10m BUY CE: close {close_d} > upper {upper:.2f}"
        elif action == "SELL" and lower is not None:
            alert_msg = f"BOLLINGER 20/2 10m SELL PE: close {close_d} < lower {lower:.2f}"

        return StrategySignal(
            idempotency_key=self.build_idempotency_key(bar.time, action),
            market=self.market,
            strategy_version=self.strategy_version,
            strategy_sha256="BOLLINGER_NATIVE_20_2_10M",
            action=action,
            option_type=option_type,
            confirmed=True,
            signal_status="CONFIRMED",
            candle_time_utc=candle_iso,
            candle_epoch=bar.time,
            close_price=close_d,
            trend_dir=trend_dir,
            st_baseline=float(basis if basis is not None else close_f),
            quality_score=None,
            quality_tier=None,
            fuel_state=None,
            alert_message=alert_msg,
            tooltip=alert_msg or f"Bollinger 20/2 10m HOLD ({reason})",
            bar_index=bar_idx,
            raw_values={
                "strategy_id": self.strategy_id,
                "timeframe": self.timeframe,
                "sizing_policy": self.sizing_policy,
                "period": self.period,
                "mult": self.mult,
                "stddev_type": "population",
                "basis": round(basis, 4) if basis is not None else None,
                "upper": round(upper, 4) if upper is not None else None,
                "lower": round(lower, 4) if lower is not None else None,
                "state": self.state,
                "reason": reason,
            },
        )

    def process_bars(self, bars: Iterable[OHLCVBar]) -> List[StrategySignal]:
        ordered = sorted(bars, key=lambda b: b.time)
        return [self.process_bar(b, confirmed=True) for b in ordered]

    def snapshot(self) -> Bollinger10mSnapshot:
        return Bollinger10mSnapshot(
            market=self.market,
            timeframe=self.timeframe,
            period=self.period,
            mult=self.mult,
            sizing_policy=self.sizing_policy,
            strategy_id=self.strategy_id,
            strategy_version=self.strategy_version,
            state=self.state,
            bars_seen=self.bars_seen,
            last_candle_epoch=self.last_candle_epoch,
            last_basis=self.last_basis,
            last_upper=self.last_upper,
            last_lower=self.last_lower,
        )

    def dump_state_b64(self) -> str:
        payload: Dict[str, object] = {
            "strategy_id": self.strategy_id,
            "strategy_version": self.strategy_version,
            "market": self.market,
            "period": self.period,
            "mult": self.mult,
            "sizing_policy": self.sizing_policy,
            "state": self.state,
            "bars_seen": self.bars_seen,
            "last_candle_epoch": self.last_candle_epoch,
            "closes": list(self._closes),
            "last_basis": self.last_basis,
            "last_upper": self.last_upper,
            "last_lower": self.last_lower,
        }
        return base64.b64encode(json.dumps(payload).encode("utf-8")).decode("ascii")

    def restore_state_b64(self, encoded: str) -> None:
        payload = json.loads(base64.b64decode(encoded.encode("ascii")).decode("utf-8"))
        if payload.get("strategy_id") != self.strategy_id:
            raise ValueError("Cannot restore state: strategy_id mismatch")
        if payload.get("strategy_version") != self.strategy_version:
            raise ValueError("Cannot restore state: strategy_version mismatch")
        if payload.get("market") != self.market:
            raise ValueError("Cannot restore state: market mismatch")
        if int(payload.get("period", 0)) != self.period:
            raise ValueError("Cannot restore state: period mismatch")
        if float(payload.get("mult", 0.0)) != self.mult:
            raise ValueError("Cannot restore state: mult mismatch")
        self.state = payload.get("state")
        self.bars_seen = int(payload.get("bars_seen", 0))
        self.last_candle_epoch = payload.get("last_candle_epoch")
        self._closes = deque((float(x) for x in payload.get("closes", [])), maxlen=self.period)
        self.last_basis = payload.get("last_basis")
        self.last_upper = payload.get("last_upper")
        self.last_lower = payload.get("last_lower")
