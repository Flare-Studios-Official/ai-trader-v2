"""
Production Donchian 10/15m primary strategy brain for AI Trader V2.

Exact rules (matching the local strategy lab benchmark):
- Strategy ID: DONCHIAN_10_15M
- Strategy Version: donchian-10-15m-v1.0.0
- Decision Timeframe: 15m COMPLETED exchange-aligned candles ONLY (09:15 IST anchor)
- Channel Window: 10 strictly PRIOR completed 15m candles (zero lookahead!)
- Signal logic:
    hi_n = max(high of prior 10 completed 15m candles)
    lo_n = min(low of prior 10 completed 15m candles)
    if close > hi_n and state != "BUY"  -> BUY  (buy CE), state = "BUY"
    elif close < lo_n and state != "SELL" -> SELL (buy PE), state = "SELL"
    else -> HOLD
- SELL means buying a PE option (never naked shorting).
- Never modifies or replaces the immutable ApexPulse V13 vendor baseline.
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

DONCHIAN_STRATEGY_ID = "DONCHIAN_10_15M"
DONCHIAN_STRATEGY_VERSION = "donchian-10-15m-v1.0.0"
DONCHIAN_TIMEFRAME = "15m"
DONCHIAN_CHANNEL_WINDOW = 10


@dataclass(frozen=True)
class DonchianSnapshot:
    market: str
    timeframe: str
    channel_window: int
    strategy_id: str
    strategy_version: str
    state: Optional[str]
    bars_seen: int
    last_candle_epoch: Optional[int]
    last_upper: Optional[Decimal]
    last_lower: Optional[Decimal]


class Donchian10x15mBrain:
    """
    Deterministic, stateful Donchian Channel Breakout engine on completed 15-minute candles.

    Guarantees:
    - Uses ONLY strictly prior `window` completed 15m candles (never includes current bar in hi/lo).
    - Idempotent per `(account_mode, strategy_version, market, candle_epoch, action)`.
    - Rejects out-of-order / duplicate candle epochs cleanly without corrupting channel state.
    - Supports exact JSON state serialization/restoration for worker restart recovery.
    """

    def __init__(
        self,
        market: str,
        account_mode: str = "LIVE_PAPER",
        window: int = DONCHIAN_CHANNEL_WINDOW,
    ) -> None:
        if window < 2:
            raise ValueError(f"Donchian window must be >= 2, got {window}")
        self.market = market
        self.account_mode = account_mode
        self.window = window
        self.strategy_id = DONCHIAN_STRATEGY_ID
        self.strategy_version = DONCHIAN_STRATEGY_VERSION
        self.timeframe = DONCHIAN_TIMEFRAME
        self._history_highs: Deque[Decimal] = deque(maxlen=window)
        self._history_lows: Deque[Decimal] = deque(maxlen=window)
        self.state: Optional[str] = None  # None | "BUY" | "SELL"
        self.bars_seen: int = 0
        self.last_candle_epoch: Optional[int] = None
        self.last_upper: Optional[Decimal] = None
        self.last_lower: Optional[Decimal] = None

    def build_idempotency_key(self, candle_epoch: int, action: str) -> str:
        return f"{self.account_mode}:{self.strategy_version}:{self.market}:{candle_epoch}:{action}"

    def process_bar(self, bar: OHLCVBar, confirmed: bool = True) -> StrategySignal:
        """
        Evaluate one 15m candle. Incomplete candles (confirmed=False) NEVER advance state
        or emit actionable BUY/SELL signals.
        """
        candle_iso = datetime.fromtimestamp(bar.time, tz=timezone.utc).isoformat()
        close_d = Decimal(str(bar.close))
        high_d = Decimal(str(bar.high))
        low_d = Decimal(str(bar.low))

        if not confirmed:
            return StrategySignal(
                idempotency_key=self.build_idempotency_key(bar.time, "HOLD"),
                market=self.market,
                strategy_version=self.strategy_version,
                strategy_sha256="DONCHIAN_NATIVE_10_15M",
                action="HOLD",
                option_type=None,
                confirmed=False,
                signal_status="FORMING",
                candle_time_utc=candle_iso,
                candle_epoch=bar.time,
                close_price=close_d,
                trend_dir=1 if self.state == "BUY" else (-1 if self.state == "SELL" else 0),
                st_baseline=float(self.last_upper or close_d),
                quality_score=None,
                quality_tier=None,
                fuel_state=None,
                alert_message=None,
                tooltip="Incomplete 15m candle ignored for strategy decision.",
                bar_index=self.bars_seen,
                raw_values={
                    "strategy_id": self.strategy_id,
                    "timeframe": self.timeframe,
                    "channel_window": self.window,
                    "reason": "INCOMPLETE_CANDLE",
                },
            )

        # Duplicate / out-of-order candle guard — never corrupt channel window!
        if self.last_candle_epoch is not None and bar.time <= self.last_candle_epoch:
            return StrategySignal(
                idempotency_key=self.build_idempotency_key(bar.time, "HOLD"),
                market=self.market,
                strategy_version=self.strategy_version,
                strategy_sha256="DONCHIAN_NATIVE_10_15M",
                action="HOLD",
                option_type=None,
                confirmed=True,
                signal_status="CONFIRMED",
                candle_time_utc=candle_iso,
                candle_epoch=bar.time,
                close_price=close_d,
                trend_dir=1 if self.state == "BUY" else (-1 if self.state == "SELL" else 0),
                st_baseline=float(self.last_upper or close_d),
                quality_score=None,
                quality_tier=None,
                fuel_state=None,
                alert_message=None,
                tooltip="Duplicate/out-of-order 15m candle ignored.",
                bar_index=self.bars_seen,
                raw_values={
                    "strategy_id": self.strategy_id,
                    "timeframe": self.timeframe,
                    "channel_window": self.window,
                    "reason": "DUPLICATE_OR_OUT_OF_ORDER_CANDLE",
                },
            )

        action = "HOLD"
        option_type: Optional[str] = None
        upper: Optional[Decimal] = None
        lower: Optional[Decimal] = None
        reason = "WARMUP"

        if len(self._history_highs) >= self.window:
            upper = max(self._history_highs)
            lower = min(self._history_lows)
            self.last_upper = upper
            self.last_lower = lower
            if close_d > upper and self.state != "BUY":
                action = "BUY"
                option_type = "CE"
                self.state = "BUY"
                reason = "BREAKOUT_ABOVE_DONCHIAN_HIGH"
            elif close_d < lower and self.state != "SELL":
                action = "SELL"
                option_type = "PE"
                self.state = "SELL"
                reason = "BREAKDOWN_BELOW_DONCHIAN_LOW"
            else:
                reason = "INSIDE_CHANNEL_OR_SAME_TREND"

        # Advance channel window strictly AFTER evaluating the current bar (zero lookahead!)
        self._history_highs.append(high_d)
        self._history_lows.append(low_d)
        self.last_candle_epoch = bar.time
        bar_idx = self.bars_seen
        self.bars_seen += 1

        trend_dir = 1 if self.state == "BUY" else (-1 if self.state == "SELL" else 0)
        baseline = float(upper if trend_dir >= 0 else lower) if (upper is not None and lower is not None) else float(close_d)
        alert_msg = None
        if action == "BUY":
            alert_msg = f"DONCHIAN 10/15m BUY CE: close {close_d} > {self.window}-bar high {upper}"
        elif action == "SELL":
            alert_msg = f"DONCHIAN 10/15m SELL PE: close {close_d} < {self.window}-bar low {lower}"

        return StrategySignal(
            idempotency_key=self.build_idempotency_key(bar.time, action),
            market=self.market,
            strategy_version=self.strategy_version,
            strategy_sha256="DONCHIAN_NATIVE_10_15M",
            action=action,
            option_type=option_type,
            confirmed=True,
            signal_status="CONFIRMED",
            candle_time_utc=candle_iso,
            candle_epoch=bar.time,
            close_price=close_d,
            trend_dir=trend_dir,
            st_baseline=baseline,
            quality_score=None,
            quality_tier=None,
            fuel_state=None,
            alert_message=alert_msg,
            tooltip=alert_msg or f"Donchian 10/15m HOLD ({reason})",
            bar_index=bar_idx,
            raw_values={
                "strategy_id": self.strategy_id,
                "timeframe": self.timeframe,
                "channel_window": self.window,
                "upper": str(upper) if upper is not None else None,
                "lower": str(lower) if lower is not None else None,
                "state": self.state,
                "reason": reason,
            },
        )

    def process_bars(self, bars: Iterable[OHLCVBar]) -> List[StrategySignal]:
        ordered = sorted(bars, key=lambda b: b.time)
        return [self.process_bar(b, confirmed=True) for b in ordered]

    def snapshot(self) -> DonchianSnapshot:
        return DonchianSnapshot(
            market=self.market,
            timeframe=self.timeframe,
            channel_window=self.window,
            strategy_id=self.strategy_id,
            strategy_version=self.strategy_version,
            state=self.state,
            bars_seen=self.bars_seen,
            last_candle_epoch=self.last_candle_epoch,
            last_upper=self.last_upper,
            last_lower=self.last_lower,
        )

    def dump_state_b64(self) -> str:
        payload: Dict[str, object] = {
            "strategy_id": self.strategy_id,
            "strategy_version": self.strategy_version,
            "market": self.market,
            "window": self.window,
            "state": self.state,
            "bars_seen": self.bars_seen,
            "last_candle_epoch": self.last_candle_epoch,
            "highs": [str(x) for x in self._history_highs],
            "lows": [str(x) for x in self._history_lows],
            "last_upper": str(self.last_upper) if self.last_upper is not None else None,
            "last_lower": str(self.last_lower) if self.last_lower is not None else None,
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
        if int(payload.get("window", 0)) != self.window:
            raise ValueError("Cannot restore state: channel window mismatch")
        self.state = payload.get("state")
        self.bars_seen = int(payload.get("bars_seen", 0))
        self.last_candle_epoch = payload.get("last_candle_epoch")
        self._history_highs = deque((Decimal(x) for x in payload.get("highs", [])), maxlen=self.window)
        self._history_lows = deque((Decimal(x) for x in payload.get("lows", [])), maxlen=self.window)
        self.last_upper = Decimal(payload["last_upper"]) if payload.get("last_upper") is not None else None
        self.last_lower = Decimal(payload["last_lower"]) if payload.get("last_lower") is not None else None
