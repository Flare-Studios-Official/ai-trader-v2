from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from app.calendar.exchange_calendar import IST, ExchangeCalendar
from app.market_data.models import OHLCVBar, OptionContract
from app.replay.engine import FullReplayEngine
from app.strategy.donchian import DONCHIAN_STRATEGY_ID, DONCHIAN_STRATEGY_VERSION, DONCHIAN_TIMEFRAME


def _bar(ts_utc: datetime, o: float, h: float, lo: float, c: float) -> OHLCVBar:
    return OHLCVBar(
        time=int(ts_utc.timestamp()),
        timestamp=ts_utc,
        open=Decimal(str(o)),
        high=Decimal(str(h)),
        low=Decimal(str(lo)),
        close=Decimal(str(c)),
        volume=Decimal("100"),
    )


def test_replay_engine_defaults_to_donchian_10_15m_and_reports_version():
    cal = ExchangeCalendar()
    default_engine = FullReplayEngine(calendar=cal)
    assert default_engine.strategy_id == "BOLLINGER_20_2_10M"

    engine = FullReplayEngine(calendar=cal, strategy_id=DONCHIAN_STRATEGY_ID, sizing_policy="fixed_1_lot")
    assert engine.strategy_id == DONCHIAN_STRATEGY_ID
    assert engine.strategy_version == DONCHIAN_STRATEGY_VERSION
    assert engine.strategy_timeframe == DONCHIAN_TIMEFRAME
    assert engine.sizing_policy == "fixed_1_lot"

    # Build 10 prior 15m warmup buckets (150 1m bars ending before 2026-12-22 09:15 IST)
    prev_open = datetime(2026, 12, 21, 9, 15, tzinfo=IST).astimezone(timezone.utc)
    warmup = [_bar(prev_open + timedelta(minutes=i), 25500, 25550, 25450, 25500) for i in range(180)]
    # Session open 2026-12-22: 30 bars flat, then breakout above 25550 on bucket 2
    sess_open = datetime(2026, 12, 22, 9, 15, tzinfo=IST).astimezone(timezone.utc)
    sess = []
    opt = []
    for i in range(375):
        t = sess_open + timedelta(minutes=i)
        px = 25620 if i >= 20 else 25500
        sess.append(_bar(t, px, px + 5, px - 5, px))
        opt.append(_bar(t, 100 + (i // 20), 105 + (i // 20), 98 + (i // 20), 101 + (i // 20)))

    c_ce = OptionContract(
        underlying="NIFTY",
        symbol="NIFTY22DEC2625600CE",
        token="58598",
        exchange="NFO",
        expiry_raw="22DEC2026",
        expiry_date="2026-12-22",
        strike=Decimal("25600"),
        option_type="CE",
        lot_size=65,
    )
    session, report = engine.run_consolidated_replay(
        underlying_bars_by_market={"NIFTY": sess},
        option_contracts_by_market={"NIFTY": [c_ce]},
        option_bars_by_token={"58598": opt},
        trading_date=sess_open.astimezone(IST).date(),
        warmup_bars_by_market={"NIFTY": warmup},
    )
    assert DONCHIAN_STRATEGY_VERSION in session.session_key
    assert any(DONCHIAN_STRATEGY_ID in a for a in report.execution_assumptions)
    assert report.total_trades >= 1
    assert all(t.lots == 1 for t in report.trades)
