from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from fastapi.testclient import TestClient

from app.config import Settings
from app.market_data.angel_one import normalize_scrip_master_options
from app.market_data.models import OptionContract
from main import create_app


def _isolated_settings() -> Settings:
    return Settings(
        supabase_url="",
        supabase_service_key="",
        supabase_anon_key="",
        angel_api_key="",
        angel_client_code="",
        angel_pin="",
        angel_totp_secret="",
        api_admin_token="",
    )


def test_api_contract_endpoints():
    app = create_app(_isolated_settings())
    client = TestClient(app)

    health = client.get("/api/v1/health")
    assert health.status_code == 200
    h = health.json()
    assert h["schedulerIntervalSeconds"] == 7
    assert h["schedulerStatus"] == "STOPPED"  # honest: no worker heartbeat
    assert h["apiStatus"] == "HEALTHY"

    dash = client.get("/api/v1/dashboard?accountMode=LIVE_PAPER")
    assert dash.status_code == 200
    d = dash.json()
    assert d["account"]["startingCapital"] == "30000.00"
    assert d["account"]["reservedCapital"] == "5000.00"
    assert d["account"]["realTradingEnabled"] is False
    assert len(d["markets"]) == 4

    settings = client.get("/api/v1/settings")
    assert settings.status_code == 200
    s = settings.json()
    assert s["schedulerIntervalSeconds"] == 7
    assert s["maxOpenPositions"] == 1
    assert s["forceCloseTimeIst"] == "15:20"
    assert s["realTradingEnabled"] is False

    # Fail-closed auth: without API_ADMIN_TOKEN configured, mutating POST MUST return 503
    replay_no_auth = client.post("/api/v1/replay/start")
    assert replay_no_auth.status_code == 503
    assert replay_no_auth.json()["code"] == "AUTH_NOT_CONFIGURED"

    # With API_ADMIN_TOKEN configured: missing/wrong token -> 401; valid token -> 200 BLOCKED
    auth_settings = Settings(
        supabase_url="",
        supabase_service_key="",
        supabase_anon_key="",
        angel_api_key="",
        angel_client_code="",
        angel_pin="",
        angel_totp_secret="",
        api_admin_token="test-secret-token-123",
    )
    auth_client = TestClient(create_app(auth_settings))
    assert auth_client.post("/api/v1/auto-trade/disable").status_code == 401
    assert auth_client.post("/api/v1/replay/start", headers={"X-Admin-Token": "wrong"}).status_code == 401

    replay = auth_client.post("/api/v1/replay/start", headers={"X-Admin-Token": "test-secret-token-123"})
    assert replay.status_code == 200
    assert replay.json()["state"] == "BLOCKED"


def test_scrip_master_strike_normalization_regression():
    rows = [
        {
            "name": "SENSEX",
            "exch_seg": "BFO",
            "instrumenttype": "OPTIDX",
            "symbol": "SENSEX24DEC80000CE",
            "expiry": "24DEC2026",
            "strike": "8000000.000000",  # Angel One x100 format
            "lotsize": "20",
            "tick_size": "5",
            "token": "111",
        },
        {
            "name": "SENSEX",
            "exch_seg": "BFO",
            "instrumenttype": "OPTIDX",
            "symbol": "SENSEX24DEC80100CE",
            "expiry": "24DEC2026",
            "strike": "80100",  # Already normalized strike must NOT be divided by 100
            "lotsize": "20",
            "tick_size": "5",
            "token": "112",
        },
        {
            "name": "NIFTY",
            "exch_seg": "NFO",
            "instrumenttype": "OPTIDX",
            "symbol": "NIFTY24DEC24500PE",
            "expiry": "24DEC2026",
            "strike": "2450000.000000",
            "lotsize": "75",
            "tick_size": "5",
            "token": "211",
        },
    ]
    sensex = normalize_scrip_master_options(rows, "SENSEX")
    nifty = normalize_scrip_master_options(rows, "NIFTY")
    assert [c.strike for c in sensex] == [Decimal("80000"), Decimal("80100")]
    assert [c.strike for c in nifty] == [Decimal("24500")]


def test_trades_date_filters_and_analytics_series():
    isolated = Settings(
        supabase_url="",
        supabase_service_key="",
        supabase_anon_key="",
        angel_api_key="",
        angel_client_code="",
        angel_pin="",
        angel_totp_secret="",
        api_admin_token="",
    )
    app = create_app(isolated)
    rt = app.state.runtime
    c = OptionContract(
        underlying="NIFTY",
        symbol="NIFTY24DEC24800CE",
        token="12345",
        exchange="NFO",
        expiry_raw="24DEC2026",
        expiry_date="2026-12-24",
        strike=Decimal("24800"),
        option_type="CE",
        lot_size=75,
    )
    t1 = datetime(2026, 12, 18, 4, 0, tzinfo=timezone.utc).isoformat()
    t2 = datetime(2026, 12, 18, 5, 0, tzinfo=timezone.utc).isoformat()
    rt.broker.open_position("LIVE_PAPER", c, Decimal("100.00"), "k1", entry_time_utc=t1)
    rt.broker.close_position("LIVE_PAPER", Decimal("110.00"), "OPPOSITE_SIGNAL_SELL", exit_time_utc=t2)

    client = TestClient(app)
    in_range = client.get("/api/v1/trades?accountMode=LIVE_PAPER&dateFrom=2026-12-18&dateTo=2026-12-18")
    out_range = client.get("/api/v1/trades?accountMode=LIVE_PAPER&dateFrom=2026-12-19")
    assert len(in_range.json()) == 1
    assert len(out_range.json()) == 0

    analytics = client.get("/api/v1/analytics?accountMode=LIVE_PAPER&range=ALL").json()
    assert analytics["totalTrades"] == 1
    assert len(analytics["pnlOverTime"]) == 1
    assert len(analytics["dailyPerformance"]) == 1
    assert len(analytics["chargesOverTime"]) == 1
    assert len(analytics["drawdownSeries"]) == 1


def test_live_engine_blocks_entry_after_1520_and_closes_overnight():
    from app.calendar.exchange_calendar import IST
    from app.market_data.models import OHLCVBar
    from app.trading.engine import LivePaperTradingEngine

    app = create_app()
    rt = app.state.runtime
    c = OptionContract(
        underlying="NIFTY",
        symbol="NIFTY24DEC24800CE",
        token="12345",
        exchange="NFO",
        expiry_raw="24DEC2026",
        expiry_date="2026-12-24",
        strike=Decimal("24800"),
        option_type="CE",
        lot_size=75,
    )
    # Simulate an overnight position opened on 2026-12-18 still open on 2026-12-21 at 09:20 IST
    open_time = datetime(2026, 12, 18, 10, 0, tzinfo=IST).astimezone(timezone.utc).isoformat()
    next_day_open = datetime(2026, 12, 21, 9, 20, tzinfo=IST).astimezone(timezone.utc)
    rt.broker.open_position("LIVE_PAPER", c, Decimal("100.00"), "overnight-k", entry_time_utc=open_time)

    engine = LivePaperTradingEngine(rt.calendar, rt.broker, rt.auto_trade)
    bar = OHLCVBar(
        time=int(next_day_open.timestamp()),
        timestamp=next_day_open,
        open=Decimal("24800"),
        high=Decimal("24810"),
        low=Decimal("24790"),
        close=Decimal("24805"),
        volume=Decimal("100"),
    )
    decisions = engine.process_confirmed_candles(
        {"NIFTY": bar},
        {"NIFTY": [c]},
        {"12345": Decimal("105.00")},
        now_utc=next_day_open,
    )
    assert any(d["event"] == "FORCE_CLOSE" for d in decisions)
    assert rt.broker.get_account("LIVE_PAPER").open_position is None
