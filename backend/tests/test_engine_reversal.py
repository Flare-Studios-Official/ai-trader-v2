from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict

from app.calendar.exchange_calendar import IST, ExchangeCalendar
from app.market_data.models import OHLCVBar, OptionContract
from app.paper_broker.broker import PaperBroker
from app.strategy.adapter import StrategySignal
from app.trading.auto_trade import AutoTradeManager
from app.trading.engine import LivePaperTradingEngine


def _contract(symbol: str = "NIFTY22DEC2625600CE", token: str = "58598", opt_type: str = "CE") -> OptionContract:
    return OptionContract(
        underlying="NIFTY",
        symbol=symbol,
        token=token,
        exchange="NFO",
        expiry_raw="22DEC2026",
        expiry_date="2026-12-22",
        strike=Decimal("25600"),
        option_type=opt_type,
        lot_size=65,
    )


def _bar(ts_utc: datetime, close: str = "25600.00") -> OHLCVBar:
    p = Decimal(close)
    return OHLCVBar(
        time=int(ts_utc.timestamp()),
        timestamp=ts_utc,
        open=p,
        high=p + Decimal("2"),
        low=p - Decimal("2"),
        close=p,
        volume=Decimal("100"),
    )


def _fake_sig(market: str, action: str, opt_type: str | None, ts_utc: datetime) -> StrategySignal:
    return StrategySignal(
        idempotency_key=f"{market}:{action}:{int(ts_utc.timestamp())}",
        market=market,
        strategy_version="apexpulse-v13.1m",
        strategy_sha256="test",
        action=action,
        option_type=opt_type,
        confirmed=True,
        signal_status="CONFIRMED" if action in ("BUY", "SELL") else "NONE",
        candle_time_utc=ts_utc.isoformat(),
        candle_epoch=int(ts_utc.timestamp()),
        close_price=Decimal("25600.00"),
        trend_dir=1 if action == "BUY" else -1,
        st_baseline=25580.0,
        quality_score=50,
        quality_tier="STANDARD",
        fuel_state="NORMAL",
        alert_message=None,
        tooltip=None,
        bar_index=1,
        raw_values={},
    )


def test_lookup_ltp_prefers_exchange_token_tuple():
    ltp_map: Dict = {("NFO", "12345"): Decimal("99.50"), ("BFO", "12345"): Decimal("210.00"), "99999": Decimal("50.00")}
    assert LivePaperTradingEngine._lookup_ltp(ltp_map, "NFO", "12345") == Decimal("99.50")
    assert LivePaperTradingEngine._lookup_ltp(ltp_map, "BFO", "12345") == Decimal("210.00")
    assert LivePaperTradingEngine._lookup_ltp(ltp_map, "NFO", "99999") == Decimal("50.00")
    assert LivePaperTradingEngine._lookup_ltp(ltp_map, "NFO", "00000") is None


def test_unpriced_opposite_signal_logs_reversal_exit_unpriced_and_keeps_position():
    cal = ExchangeCalendar()
    broker = PaperBroker()
    mgr = AutoTradeManager(cal)
    mgr.enable(policy="MARKET", selected_market="NIFTY", now_utc=datetime(2026, 12, 21, 10, 0, tzinfo=IST).astimezone(timezone.utc))

    c_ce = _contract()
    pos, _ = broker.open_position("LIVE_PAPER", c_ce, Decimal("100.00"), "open-ce-1")
    assert pos is not None

    engine = LivePaperTradingEngine(cal, broker, mgr)
    ts = datetime(2026, 12, 21, 10, 5, tzinfo=IST).astimezone(timezone.utc)
    # Inject a stub adapter emitting opposite SELL signal
    class _StubAdapter:
        def process_bar(self, bar: OHLCVBar, confirmed: bool = True) -> StrategySignal:
            return _fake_sig("NIFTY", "SELL", "PE", bar.timestamp)

    engine.adapters["NIFTY"] = _StubAdapter()  # type: ignore[assignment]
    events = engine.process_confirmed_candles(
        confirmed_bars_by_market={"NIFTY": _bar(ts)},
        option_contracts_by_market={"NIFTY": [c_ce]},
        option_ltp_map={},  # No fresh option price!
        now_utc=ts,
    )
    assert broker.get_account("LIVE_PAPER").open_position is not None
    assert any(e["event"] == "REVERSAL_EXIT_UNPRICED" for e in events)


def test_per_market_adapter_error_isolated_and_force_close_advances_adapter():
    cal = ExchangeCalendar()
    broker = PaperBroker()
    mgr = AutoTradeManager(cal)
    engine = LivePaperTradingEngine(cal, broker, mgr)

    called = {"NIFTY": 0}

    class _BoomAdapter:
        def process_bar(self, bar: OHLCVBar, confirmed: bool = True) -> StrategySignal:
            raise RuntimeError("boom")

    class _CountingAdapter:
        def process_bar(self, bar: OHLCVBar, confirmed: bool = True) -> StrategySignal:
            called["NIFTY"] += 1
            return _fake_sig("NIFTY", "HOLD", None, bar.timestamp)  # type: ignore[arg-type]

    engine.adapters["SENSEX"] = _BoomAdapter()  # type: ignore[assignment]
    engine.adapters["NIFTY"] = _CountingAdapter()  # type: ignore[assignment]

    # After 15:20 IST (force close window) adapter MUST still advance (P1-3)
    ts = datetime(2026, 12, 21, 15, 22, tzinfo=IST).astimezone(timezone.utc)
    events = engine.process_confirmed_candles(
        confirmed_bars_by_market={"SENSEX": _bar(ts), "NIFTY": _bar(ts)},
        option_contracts_by_market={},
        option_ltp_map={},
        now_utc=ts,
    )
    assert called["NIFTY"] == 1
    assert any(e["event"] == "BAR_ERROR" and e["market"] == "SENSEX" for e in events)
