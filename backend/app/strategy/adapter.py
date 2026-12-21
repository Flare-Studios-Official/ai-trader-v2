from __future__ import annotations

import base64
import hashlib
import json
import pickle
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

from app.market_data.models import OHLCVBar
from app.strategy.vendor.apexpulse import ApexPulse, BarResult, Config, SymbolInfo

STRATEGY_DIR = Path(__file__).resolve().parent / "vendor"
APEXPULSE_PATH = STRATEGY_DIR / "apexpulse.py"
MANIFEST_PATH = STRATEGY_DIR / "MANIFEST.json"

TICK_SIZES: Dict[str, float] = {
    "NIFTY": 0.05,
    "SENSEX": 0.05,
    "BANKNIFTY": 0.05,
    "BANKEX": 0.05,
}


def compute_strategy_sha256() -> str:
    return hashlib.sha256(APEXPULSE_PATH.read_bytes()).hexdigest().upper()


def verify_vendor_integrity() -> Tuple[bool, str]:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    expected = manifest["sha256_hashes"]["apexpulse.py"].upper()
    actual = compute_strategy_sha256()
    if actual != expected:
        return False, f"SHA-256 mismatch for vendor/apexpulse.py: expected {expected}, got {actual}"
    return True, actual


def load_manifest() -> dict:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


@dataclass(frozen=True)
class StrategySignal:
    """Faithful wrapper around ApexPulse V13's exact signal output — ZERO extra filtering."""

    idempotency_key: str
    market: str
    strategy_version: str
    strategy_sha256: str
    action: str  # "BUY" | "SELL" | "HOLD"
    option_type: Optional[str]  # "CE" | "PE" | None
    confirmed: bool
    signal_status: str  # "CONFIRMED" | "FORMING" | "NONE"
    candle_time_utc: str
    candle_epoch: int
    close_price: Decimal
    trend_dir: int
    st_baseline: float
    quality_score: Optional[int]
    quality_tier: Optional[str]
    fuel_state: Optional[str]
    alert_message: Optional[str]
    tooltip: Optional[str]
    bar_index: int
    raw_values: Dict[str, object]


class ApexPulseAdapter:
    """
    Production adapter around the EXACT UNMODIFIED vendor/apexpulse.py engine.

    Rules enforced:
    - Uses ONLY the original ApexPulse V13 defaults:
      min_quality_show=0, block_exhaust_lbl=False, block_chop_lbl=False, lock_on_close=True
    - BUY -> CE option, SELL -> PE option, HOLD -> None
    - NO extra RSI/MACD/AI/sentiment/confidence veto filters
    - Supports both live (`htf_mode="realtime"`) and historical (`htf_mode="tv_historical"`)
    - Deterministic state serialization/restoration across restarts
    - Strict idempotency per (account_mode, strategy_version, market, candle_epoch, action)
    """

    def __init__(
        self,
        market: str,
        account_mode: str = "LIVE_PAPER",
        htf_mode: Optional[str] = None,
        pivot_tie_rule: str = "first",
        htf_anchor_offset: int = 0,
        config: Optional[Config] = None,
    ) -> None:
        if market not in TICK_SIZES:
            raise ValueError(f"Unsupported market: {market}")
        manifest = load_manifest()
        self.strategy_version: str = manifest["strategy_version"]
        self.strategy_name: str = manifest["strategy_name"]
        ok, sha = verify_vendor_integrity()
        if not ok:
            raise RuntimeError(sha)
        self.strategy_sha256 = sha

        self.market = market
        self.account_mode = account_mode

        resolved_htf_mode = htf_mode or ("realtime" if account_mode == "LIVE_PAPER" else "tv_historical")
        self.cfg = config or Config(
            auto_market=True,
            lock_on_close=True,
            use_adaptive=True,
            min_quality_show=0,
            block_exhaust_lbl=False,
            block_chop_lbl=False,
        )
        self.sym = SymbolInfo(
            ticker=market,
            type="index",
            mintick=TICK_SIZES[market],
            chart_tf_seconds=60,
            timeframe_period="1",
        )
        self.engine = ApexPulse(
            cfg=self.cfg,
            sym=self.sym,
            htf_mode=resolved_htf_mode,
            pivot_tie_rule=pivot_tie_rule,
            htf_anchor_offset=htf_anchor_offset,
        )

    def build_idempotency_key(self, candle_epoch: int, action: str) -> str:
        return f"{self.account_mode}:{self.strategy_version}:{self.market}:{candle_epoch}:{action}"

    def process_bar(self, bar: OHLCVBar, confirmed: bool = True) -> StrategySignal:
        res: BarResult = self.engine.process_candle(
            ts=bar.time,
            o=float(bar.open),
            h=float(bar.high),
            l=float(bar.low),
            c=float(bar.close),
            v=float(bar.volume),
            confirmed=confirmed,
        )
        return self._to_signal(bar, res)

    def process_bars(self, bars: Iterable[OHLCVBar]) -> List[StrategySignal]:
        ordered = sorted(bars, key=lambda b: b.time)
        return [self.process_bar(bar, confirmed=True) for bar in ordered]

    def _to_signal(self, bar: OHLCVBar, res: BarResult) -> StrategySignal:
        candle_iso = datetime.fromtimestamp(res.ts, tz=timezone.utc).isoformat()
        if res.buy_signal:
            action = "BUY"
            option_type = "CE"
            sig = res.signals[0] if res.signals else None
            quality = sig.quality if sig else res.buy_quality
            tier = sig.tier if sig else None
            fuel = sig.fuel_state if sig else None
            alert_msg = sig.alert_message if sig else None
            tooltip = sig.tooltip if sig else None
        elif res.sell_signal:
            action = "SELL"
            option_type = "PE"
            sig = res.signals[0] if res.signals else None
            quality = sig.quality if sig else res.sell_quality
            tier = sig.tier if sig else None
            fuel = sig.fuel_state if sig else None
            alert_msg = sig.alert_message if sig else None
            tooltip = sig.tooltip if sig else None
        else:
            action = "HOLD"
            option_type = None
            quality = res.buy_quality if res.trend_dir == 1 else res.sell_quality
            tier = None
            fuel = None
            alert_msg = None
            tooltip = None

        return StrategySignal(
            idempotency_key=self.build_idempotency_key(res.ts, action),
            market=self.market,
            strategy_version=self.strategy_version,
            strategy_sha256=self.strategy_sha256,
            action=action,
            option_type=option_type,
            confirmed=res.confirmed,
            signal_status=res.signal_status,
            candle_time_utc=candle_iso,
            candle_epoch=res.ts,
            close_price=bar.close,
            trend_dir=res.trend_dir,
            st_baseline=res.st_baseline,
            quality_score=quality,
            quality_tier=tier,
            fuel_state=fuel,
            alert_message=alert_msg,
            tooltip=tooltip,
            bar_index=res.bar_index,
            raw_values={
                "trend_dir": res.trend_dir,
                "prev_trend": res.values.get("prev_trend"),
                "st_baseline": res.st_baseline,
                "safe_atr": res.values.get("safe_atr"),
                "rsi": res.values.get("rsi"),
                "adx": res.values.get("adx"),
                "chop_index": res.values.get("chop_index"),
                "htf1_dir": res.values.get("htf1_dir"),
                "htf2_dir": res.values.get("htf2_dir"),
                "buy_quality": res.buy_quality,
                "sell_quality": res.sell_quality,
                "adaptive_factor": res.values.get("adaptive_factor"),
            },
        )

    def dump_state_b64(self) -> str:
        payload = {
            "strategy_version": self.strategy_version,
            "strategy_sha256": self.strategy_sha256,
            "market": self.market,
            "state": self.engine.s,
        }
        return base64.b64encode(pickle.dumps(payload)).decode("ascii")

    def restore_state_b64(self, encoded: str) -> None:
        payload = pickle.loads(base64.b64decode(encoded.encode("ascii")))
        if payload.get("strategy_sha256") != self.strategy_sha256:
            raise ValueError("Cannot restore state: ApexPulse source SHA-256 mismatch")
        if payload.get("market") != self.market:
            raise ValueError("Cannot restore state: market mismatch")
        self.engine.s = payload["state"]
