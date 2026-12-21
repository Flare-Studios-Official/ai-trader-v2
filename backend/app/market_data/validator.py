from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Iterable, List, Optional, Tuple

from app.market_data.models import OHLCVBar, SeriesValidationReport


def validate_and_clean_candles(
    raw_bars: Iterable[OHLCVBar],
    interval_seconds: int = 60,
    session_start_utc: Optional[datetime] = None,
    session_end_utc: Optional[datetime] = None,
    now_utc: Optional[datetime] = None,
    min_coverage_pct: Decimal = Decimal("90.00"),
) -> Tuple[List[OHLCVBar], SeriesValidationReport]:
    now = now_utc or datetime.now(timezone.utc)
    now_epoch = int(now.timestamp())

    bars_list = list(raw_bars)
    out_of_order = 0
    prev_ts: Optional[int] = None
    for b in bars_list:
        if prev_ts is not None and b.time < prev_ts:
            out_of_order += 1
        prev_ts = b.time

    dropped_duplicates = 0
    future_bars = 0
    invalid_ohlc = 0
    non_positive = 0
    warnings: List[str] = []
    errors: List[str] = []

    by_time: dict[int, OHLCVBar] = {}
    start_epoch = int(session_start_utc.timestamp()) if session_start_utc else None
    end_epoch = int(session_end_utc.timestamp()) if session_end_utc else None

    for bar in sorted(bars_list, key=lambda x: x.time):
        if bar.time > now_epoch + 60:
            future_bars += 1
            continue
        if start_epoch is not None and bar.time < start_epoch:
            continue
        if end_epoch is not None and bar.time >= end_epoch:
            continue
        if bar.open <= 0 or bar.high <= 0 or bar.low <= 0 or bar.close <= 0:
            non_positive += 1
            continue
        if bar.high < max(bar.open, bar.close) or bar.low > min(bar.open, bar.close) or bar.high < bar.low:
            invalid_ohlc += 1
            continue
        if bar.time in by_time:
            dropped_duplicates += 1
        by_time[bar.time] = bar

    clean = [by_time[t] for t in sorted(by_time.keys())]
    max_gap = 0
    for i in range(1, len(clean)):
        gap = round((clean[i].time - clean[i - 1].time) / interval_seconds) - 1
        if gap > max_gap:
            max_gap = gap

    if start_epoch is not None and end_epoch is not None and end_epoch > start_epoch:
        expected_bars = max(1, (end_epoch - start_epoch) // interval_seconds)
    else:
        expected_bars = len(clean)

    actual_bars = len(clean)
    coverage = (
        (Decimal(actual_bars) * Decimal("100") / Decimal(expected_bars)).quantize(Decimal("0.01"))
        if expected_bars > 0
        else Decimal("0.00")
    )

    if actual_bars == 0:
        errors.append("EMPTY_CANDLE_SERIES")
    if non_positive > 0:
        errors.append(f"NON_POSITIVE_PRICES:{non_positive}")
    if invalid_ohlc > 0:
        errors.append(f"INVALID_OHLC:{invalid_ohlc}")
    if future_bars > 0:
        warnings.append(f"DROPPED_FUTURE_BARS:{future_bars}")
    if dropped_duplicates > 0:
        warnings.append(f"DEDUPLICATED_BARS:{dropped_duplicates}")
    if out_of_order > 0:
        warnings.append(f"REORDERED_INPUT_BARS:{out_of_order}")
    if expected_bars > 0 and coverage < min_coverage_pct:
        errors.append(f"COVERAGE_BELOW_THRESHOLD:{coverage}%<{min_coverage_pct}%")
    if max_gap > 5:
        warnings.append(f"LARGE_GAP_BARS:{max_gap}")

    return clean, SeriesValidationReport(
        valid=len(errors) == 0,
        expected_bars=expected_bars,
        actual_bars=actual_bars,
        coverage_pct=coverage,
        dropped_duplicates=dropped_duplicates,
        dropped_out_of_order=out_of_order,
        future_bars=future_bars,
        invalid_ohlc_bars=invalid_ohlc,
        non_positive_bars=non_positive,
        max_gap_bars=max_gap,
        warnings=warnings,
        errors=errors,
    )
