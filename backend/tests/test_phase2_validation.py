from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from app.market_data.models import OHLCVBar
from app.research.phase2 import (
    chronological_splits,
    classify_session_regime,
    max_consecutive_losses,
)


def _bar(ts: int, o: float, h: float, lo: float, c: float) -> OHLCVBar:
    iso = datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()
    return OHLCVBar(time=ts, timestamp=iso, open=o, high=h, low=lo, close=c, volume=100.0)


def test_max_consecutive_losses():
    assert max_consecutive_losses([]) == 0
    assert max_consecutive_losses([Decimal("10"), Decimal("20")]) == 0
    assert max_consecutive_losses(
        [Decimal("-1"), Decimal("-2"), Decimal("5"), Decimal("-1"), Decimal("-2"), Decimal("-3")]
    ) == 3


def test_classify_session_regime():
    bull = [_bar(1, 25000, 25260, 24990, 25250)]
    r_bull = classify_session_regime(bull)
    assert r_bull["direction"] == "BULLISH"
    assert r_bull["volatility"] == "HIGH_VOL"

    bear = [_bar(1, 25000, 25010, 24800, 24820)]
    r_bear = classify_session_regime(bear)
    assert r_bear["direction"] == "BEARISH"

    side = [_bar(1, 25000, 25080, 24950, 25010)]
    r_side = classify_session_regime(side)
    assert r_side["direction"] == "SIDEWAYS"
    assert r_side["volatility"] == "LOW_VOL"


def test_chronological_splits_no_overlap_and_ordered():
    days = [f"2026-12-{d:02d}" for d in range(10, 18)]
    sp = chronological_splits(days, dev_ratio=0.50, val_ratio=0.25)
    assert sp["dev"] + sp["val"] + sp["oos"] == days
    assert len(set(sp["dev"]) & set(sp["val"])) == 0
    assert len(set(sp["val"]) & set(sp["oos"])) == 0
    assert max(sp["dev"]) < min(sp["val"]) < min(sp["oos"])
