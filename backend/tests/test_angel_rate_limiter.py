from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from app.config import Settings
from app.market_data.angel_one import (
    SMARTAPI_LIMITS,
    AngelOneRateCoordinator,
    AngelOneSmartApiClient,
    EndpointQuota,
    parse_retry_after,
)
from app.market_data.models import OHLCVBar


def test_parse_retry_after_header():
    assert parse_retry_after(None) is None
    assert parse_retry_after("5") == 5.0
    assert parse_retry_after("999") == 60.0
    assert parse_retry_after("invalid") is None


def test_documented_smartapi_limits_present():
    assert SMARTAPI_LIMITS["auth"].per_second == 1
    assert SMARTAPI_LIMITS["quote"].per_second == 10
    assert SMARTAPI_LIMITS["quote"].per_minute == 500
    assert SMARTAPI_LIMITS["historical"].per_second == 3
    assert SMARTAPI_LIMITS["historical"].per_minute == 120


def test_rate_coordinator_shared_cooldown_and_telemetry():
    async def _run() -> None:
        coord = AngelOneRateCoordinator({"historical": EndpointQuota(per_second=3, per_minute=120, per_hour=5000)})
        await coord.acquire("historical")
        coord.trigger_cooldown(0.15)
        assert coord.cooldown_remaining() > 0.0
        await coord.acquire("historical")
        snap = coord.snapshot()
        assert snap["requests_sent"]["historical"] == 2
        assert snap["rate_limit_hits"] == 1
        assert snap["cooldown_remaining_s"] == 0.0

    asyncio.run(_run())


def test_historical_disk_cache_and_single_flight_reuse(tmp_path: Path):
    async def _run() -> None:
        settings = Settings(
            supabase_url="",
            supabase_service_key="",
            supabase_anon_key="",
            angel_api_key="",
            angel_client_code="",
            angel_pin="",
            angel_totp_secret="",
        )
        client = AngelOneSmartApiClient(settings, cache_dir=tmp_path)
        from_dt = datetime(2026, 12, 21, 3, 45, tzinfo=timezone.utc)
        to_dt = from_dt + timedelta(minutes=10)
        key = "NSE:99926000:ONE_MINUTE:2026-12-21 09:15:2026-12-21 09:25"
        sample_bar = OHLCVBar(
            time=int(from_dt.timestamp()),
            timestamp=from_dt,
            open=Decimal("25600.00"),
            high=Decimal("25610.00"),
            low=Decimal("25595.00"),
            close=Decimal("25605.00"),
            volume=Decimal("100"),
            exchange="NSE",
            token="99926000",
        )
        client._save_hist_to_disk(key, [sample_bar])

        # Brand-new client with empty memory MUST reuse disk cache with 0 network calls!
        client2 = AngelOneSmartApiClient(settings, cache_dir=tmp_path)
        loaded = await client2.get_historical_1m_candles("NSE", "99926000", from_dt, to_dt)
        assert len(loaded) == 1
        assert loaded[0].close == Decimal("25605.00")
        stats = client2.get_rate_stats()
        assert stats["cache_hits"] == 1
        assert stats["requests_sent"]["historical"] == 0

    asyncio.run(_run())
