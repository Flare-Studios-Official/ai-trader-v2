from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import random
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Awaitable, Callable, Deque, Dict, List, Optional, Tuple

import httpx
import pyotp

from app.calendar.exchange_calendar import IST, MARKET_OPTION_EXCHANGE
from app.config import Settings
from app.market_data.models import MarketQuote, OHLCVBar, OptionContract

logger = logging.getLogger(__name__)

ANGEL_REST_BASE = "https://apiconnect.angelone.in"
ANGEL_WS_URL = "wss://smartapisocket.angelone.in/smart-stream"
ANGEL_SCRIP_MASTER_URL = (
    "https://margincalculator.angelbroking.com/OpenAPI_File/files/OpenAPIScripMaster.json"
)
DEFAULT_CACHE_DIR = Path(__file__).resolve().parent.parent.parent / ".cache" / "angel_one"

# Official Angel One SmartAPI documented rate limits (per client ID / account):
# - loginByPassword: 1/s
# - market/v1/quote: 10/s, 500/min, 5000/hr (supports bulk <=50 symbols)
# - historical/v1/getCandleData: 3/s, 120-180/min (use 120/min safe ceiling), 5000/hr
SMARTAPI_LIMITS: Dict[str, "EndpointQuota"] = {}


@dataclass(frozen=True)
class EndpointQuota:
    per_second: int
    per_minute: int
    per_hour: int


SMARTAPI_LIMITS.update(
    {
        "auth": EndpointQuota(per_second=1, per_minute=30, per_hour=1000),
        "quote": EndpointQuota(per_second=10, per_minute=500, per_hour=5000),
        "historical": EndpointQuota(per_second=3, per_minute=120, per_hour=5000),
    }
)


def parse_retry_after(header_value: Optional[str]) -> Optional[float]:
    """Parse HTTP Retry-After header (seconds) safely."""
    if not header_value:
        return None
    try:
        secs = float(header_value.strip())
        return max(0.0, min(secs, 60.0))
    except ValueError:
        return None


class AngelOneError(RuntimeError):
    def __init__(self, code: str, message: str, retryable: bool = False) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable


class RateLimiter:
    """Async token-spacing rate limiter protecting Angel One SmartAPI quotas."""

    def __init__(self, min_interval_seconds: float = 0.4) -> None:
        self._min_interval = min_interval_seconds
        self._last_call = 0.0
        self._lock = asyncio.Lock()

    async def wait(self) -> None:
        async with self._lock:
            now = time.monotonic()
            delta = self._min_interval - (now - self._last_call)
            if delta > 0:
                await asyncio.sleep(delta)
            self._last_call = time.monotonic()


class AngelOneRateCoordinator:
    """
    Centralized sliding-window rate limiter shared across auth, quote, and historical paths.

    Guarantees:
    - Enforces per-second, per-minute, and per-hour SmartAPI limits using monotonic clock.
    - Respects a shared cooldown gate (`pause_until`) whenever ANY endpoint hits 403/429/AB1021
      so concurrent callers never storm Angel One and prolong account-level blocks.
    - Tracks exact telemetry (requests sent, cache hits, dedup hits, rate-limit hits, retries).
    """

    def __init__(self, quotas: Optional[Dict[str, EndpointQuota]] = None) -> None:
        self.quotas = quotas or dict(SMARTAPI_LIMITS)
        self._lock = asyncio.Lock()
        self._buckets: Dict[str, Deque[float]] = {k: deque() for k in self.quotas}
        self._global_pause_until: float = 0.0
        self.requests_sent: Dict[str, int] = {k: 0 for k in self.quotas}
        self.cache_hits: int = 0
        self.dedup_hits: int = 0
        self.rate_limit_hits: int = 0
        self.retries: int = 0

    def trigger_cooldown(self, seconds: float) -> None:
        target = time.monotonic() + max(0.0, min(seconds, 60.0))
        if target > self._global_pause_until:
            self._global_pause_until = target
        self.rate_limit_hits += 1

    def cooldown_remaining(self) -> float:
        return max(0.0, self._global_pause_until - time.monotonic())

    async def acquire(self, endpoint: str) -> None:
        quota = self.quotas[endpoint]
        while True:
            async with self._lock:
                now = time.monotonic()
                pause_left = self._global_pause_until - now
                if pause_left > 0:
                    wait_for = pause_left
                else:
                    dq = self._buckets.setdefault(endpoint, deque())
                    while dq and now - dq[0] >= 3600.0:
                        dq.popleft()
                    waits: List[float] = []
                    sec_hits = [t for t in dq if now - t < 1.0]
                    if len(sec_hits) >= quota.per_second:
                        waits.append(1.0 - (now - sec_hits[0]) + 0.01)
                    min_hits = [t for t in dq if now - t < 60.0]
                    if len(min_hits) >= quota.per_minute:
                        waits.append(60.0 - (now - min_hits[0]) + 0.02)
                    if len(dq) >= quota.per_hour:
                        waits.append(3600.0 - (now - dq[0]) + 0.05)
                    if not waits:
                        dq.append(now)
                        self.requests_sent[endpoint] = self.requests_sent.get(endpoint, 0) + 1
                        return
                    wait_for = max(waits)
            await asyncio.sleep(min(wait_for, 60.0))

    def snapshot(self) -> Dict[str, Any]:
        return {
            "requests_sent": dict(self.requests_sent),
            "cache_hits": self.cache_hits,
            "dedup_hits": self.dedup_hits,
            "rate_limit_hits": self.rate_limit_hits,
            "retries": self.retries,
            "cooldown_remaining_s": round(self.cooldown_remaining(), 2),
        }


def parse_broker_expiry(expiry_raw: str) -> Optional[str]:
    """Convert Angel One DDMMMYYYY (e.g. 24DEC2026) into ISO YYYY-MM-DD."""
    if not expiry_raw:
        return None
    raw = expiry_raw.strip().upper()
    for fmt in ("%d%b%Y", "%Y-%m-%d", "%d-%b-%Y"):
        try:
            return datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def normalize_scrip_master_options(
    rows: List[Dict[str, Any]],
    underlying: str,
) -> List[OptionContract]:
    """Normalize Angel One scrip master JSON into verified OptionContract objects."""
    option_exch = MARKET_OPTION_EXCHANGE.get(underlying)
    if not option_exch:
        return []

    contracts: List[OptionContract] = []
    for row in rows:
        if str(row.get("name", "")).upper() != underlying:
            continue
        if str(row.get("exch_seg", "")).upper() != option_exch:
            continue
        if str(row.get("instrumenttype", "")).upper() != "OPTIDX":
            continue
        symbol = str(row.get("symbol", "")).upper()
        if symbol.endswith("CE"):
            option_type = "CE"
        elif symbol.endswith("PE"):
            option_type = "PE"
        else:
            continue

        expiry_raw = str(row.get("expiry", "")).strip()
        expiry_iso = parse_broker_expiry(expiry_raw)
        if not expiry_iso:
            continue

        try:
            # Angel One scrip master encodes option strikes multiplied by 100 (e.g. 2450000 for NIFTY 24500, 8000000 for SENSEX 80000).
            # Using >= 500000 avoids corrupting already-normalized index strikes like 24500 or 80000.
            raw_strike = Decimal(str(row.get("strike", "0")))
            strike = (raw_strike / Decimal("100")) if raw_strike >= Decimal("500000") else raw_strike
            lot_size = int(float(str(row.get("lotsize", "0"))))
            tick_size = Decimal(str(row.get("tick_size", "5"))) / Decimal("100")
            if tick_size <= 0:
                tick_size = Decimal("0.05")
        except Exception:
            continue

        if lot_size <= 0 or strike <= 0:
            continue

        contracts.append(
            OptionContract(
                underlying=underlying,
                symbol=symbol,
                token=str(row.get("token", "")).strip(),
                exchange=option_exch,
                expiry_raw=expiry_raw,
                expiry_date=expiry_iso,
                strike=strike,
                option_type=option_type,
                lot_size=lot_size,
                tick_size=tick_size,
                instrument_type="OPTIDX",
            )
        )

    return contracts


class AngelOneSmartApiClient:
    """
    Production Angel One SmartAPI adapter.

    Separates:
    - TOTP authentication & token caching
    - Rate-limited REST quote & historical 1m candles
    - Instrument master download & normalization
    - Managed single WebSocket Streaming 2.0 connection with backoff + jitter
    - Zero secrets printed in logs or exceptions
    """

    def __init__(
        self,
        settings: Settings,
        coordinator: Optional[AngelOneRateCoordinator] = None,
        cache_dir: Optional[Path] = DEFAULT_CACHE_DIR,
    ) -> None:
        self.settings = settings
        self._jwt_token: Optional[str] = None
        self._feed_token: Optional[str] = None
        self._jwt_expires_at: Optional[datetime] = None
        self._auth_lock = asyncio.Lock()
        self.coordinator = coordinator or AngelOneRateCoordinator()
        self._cache_dir = cache_dir
        self._hist_cache: Dict[str, List[OHLCVBar]] = {}
        self._hist_inflight: Dict[str, asyncio.Task[List[OHLCVBar]]] = {}
        self._scrip_cache: List[Dict[str, Any]] = []
        self._scrip_cached_at: Optional[datetime] = None
        self.last_error: Optional[str] = None
        self.last_success_at: Optional[datetime] = None
        self.ws_connected: bool = False
        self.ws_last_tick_at: Optional[datetime] = None

    def get_rate_stats(self) -> Dict[str, Any]:
        return self.coordinator.snapshot()

    def _hist_cache_path(self, cache_key: str) -> Optional[Path]:
        if self._cache_dir is None:
            return None
        digest = hashlib.sha256(cache_key.encode("utf-8")).hexdigest()[:24]
        return self._cache_dir / "hist" / f"{digest}.json"

    def _load_hist_from_disk(self, cache_key: str) -> Optional[List[OHLCVBar]]:
        path = self._hist_cache_path(cache_key)
        if path is None or not path.exists():
            return None
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            bars: List[OHLCVBar] = []
            for row in raw:
                bars.append(
                    OHLCVBar(
                        time=int(row["t"]),
                        timestamp=datetime.fromtimestamp(int(row["t"]), tz=timezone.utc),
                        open=Decimal(row["o"]),
                        high=Decimal(row["h"]),
                        low=Decimal(row["l"]),
                        close=Decimal(row["c"]),
                        volume=Decimal(row["v"]),
                        exchange=row.get("e", ""),
                        token=row.get("tok", ""),
                    )
                )
            return bars
        except Exception:
            return None

    def _save_hist_to_disk(self, cache_key: str, bars: List[OHLCVBar]) -> None:
        if not bars:
            return
        path = self._hist_cache_path(cache_key)
        if path is None:
            return
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            serialized = [
                {
                    "t": b.time,
                    "o": str(b.open),
                    "h": str(b.high),
                    "l": str(b.low),
                    "c": str(b.close),
                    "v": str(b.volume),
                    "e": b.exchange,
                    "tok": b.token,
                }
                for b in bars
            ]
            path.write_text(json.dumps(serialized), encoding="utf-8")
        except Exception:
            logger.debug("Could not persist historical candle cache entry", exc_info=True)

    def _headers(self, jwt: Optional[str] = None) -> Dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-UserType": "USER",
            "X-SourceID": "WEB",
            "X-ClientLocalIP": "127.0.0.1",
            "X-ClientPublicIP": self.settings.angel_client_public_ip or "127.0.0.1",
            "X-MACAddress": "fe80::1",
            "X-PrivateKey": self.settings.angel_api_key,
        }
        if jwt:
            headers["Authorization"] = f"Bearer {jwt}"
        return headers

    async def authenticate(self, force_refresh: bool = False) -> Tuple[str, str]:
        if not self.settings.angel_configured:
            raise AngelOneError(
                "ANGEL_NOT_CONFIGURED",
                "Angel One SmartAPI credentials are not configured in backend environment.",
            )

        async with self._auth_lock:
            now = datetime.now(timezone.utc)
            if (
                not force_refresh
                and self._jwt_token
                and self._feed_token
                and self._jwt_expires_at
                and now < self._jwt_expires_at
            ):
                return self._jwt_token, self._feed_token

            await self.coordinator.acquire("auth")
            totp = pyotp.TOTP(self.settings.angel_totp_secret.replace(" ", "")).now()
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    f"{ANGEL_REST_BASE}/rest/auth/angelbroking/user/v1/loginByPassword",
                    headers=self._headers(),
                    json={
                        "clientcode": self.settings.angel_client_code,
                        "password": self.settings.angel_pin,
                        "totp": totp,
                    },
                )
            is_json = resp.headers.get("content-type", "").lower().startswith("application/json")
            data = resp.json() if is_json else {}
            payload_data = data.get("data") if isinstance(data, dict) else None
            if not isinstance(payload_data, dict):
                payload_data = {}
            if resp.status_code != 200 or not data.get("status") or not payload_data.get("jwtToken"):
                msg = str(data.get("message") or f"Angel One login failed (HTTP {resp.status_code})")
                self.last_error = msg
                raise AngelOneError("ANGEL_AUTH_FAILED", msg)

            self._jwt_token = str(payload_data["jwtToken"])
            self._feed_token = str(payload_data.get("feedToken") or "")
            self._jwt_expires_at = now + timedelta(hours=6)
            self.last_success_at = now
            return self._jwt_token, self._feed_token

    async def fetch_quotes(self, exchange_tokens: Dict[str, List[str]]) -> List[MarketQuote]:
        clean = {k: sorted(set(v)) for k, v in exchange_tokens.items() if v}
        if not clean:
            return []

        jwt, _ = await self.authenticate(force_refresh=False)
        for attempt in range(2):
            await self.coordinator.acquire("quote")
            async with httpx.AsyncClient(timeout=12.0) as client:
                resp = await client.post(
                    f"{ANGEL_REST_BASE}/rest/secure/angelbroking/market/v1/quote",
                    headers=self._headers(jwt),
                    json={"mode": "FULL", "exchangeTokens": clean},
                )
            if resp.status_code in (403, 429):
                retry_after = parse_retry_after(resp.headers.get("Retry-After"))
                self.coordinator.trigger_cooldown(retry_after or 2.0)
                if attempt == 0:
                    self.coordinator.retries += 1
                    continue
                raise AngelOneError("RATE_LIMITED", "Angel One quote rate limit reached", retryable=True)
            if resp.status_code == 401 and attempt == 0:
                jwt, _ = await self.authenticate(force_refresh=True)
                continue
            is_json = resp.headers.get("content-type", "").lower().startswith("application/json")
            data = resp.json() if is_json else {}
            if not isinstance(data, dict) or not data.get("status"):
                code = str((data.get("errorcode") if isinstance(data, dict) else None) or f"HTTP_{resp.status_code}")
                if attempt == 0 and code == "AG8001":
                    jwt, _ = await self.authenticate(force_refresh=True)
                    continue
                msg = str((data.get("message") if isinstance(data, dict) else None) or "Angel One quote request failed")
                self.last_error = msg
                raise AngelOneError("ANGEL_QUOTE_FAILED", msg)

            now = datetime.now(timezone.utc)
            self.last_success_at = now
            quotes: List[MarketQuote] = []
            fetched_items = (data.get("data") or {}).get("fetched") if isinstance(data.get("data"), dict) else []
            for item in fetched_items or []:
                try:
                    quotes.append(
                        MarketQuote(
                            market=str(item.get("tradingSymbol", "")),
                            exchange=str(item.get("exchange", "")),
                            token=str(item.get("symbolToken", "")),
                            trading_symbol=str(item.get("tradingSymbol", "")),
                            ltp=Decimal(str(item.get("ltp", "0"))),
                            open=Decimal(str(item["open"])) if item.get("open") is not None else None,
                            high=Decimal(str(item["high"])) if item.get("high") is not None else None,
                            low=Decimal(str(item["low"])) if item.get("low") is not None else None,
                            previous_close=Decimal(str(item["close"])) if item.get("close") is not None else None,
                            net_change=Decimal(str(item["netChange"])) if item.get("netChange") is not None else None,
                            percent_change=Decimal(str(item["percentChange"])) if item.get("percentChange") is not None else None,
                            volume=Decimal(str(item.get("tradeVolume", "0"))),
                            open_interest=int(item["opnInterest"]) if item.get("opnInterest") is not None else None,
                            received_at=now,
                        )
                    )
                except Exception:
                    continue
            return quotes

        raise AngelOneError("ANGEL_QUOTE_RETRIES_EXHAUSTED", "Quote request exhausted retries.")

    async def get_live_quote(self, exchange: str, token: str, market: str) -> MarketQuote:
        quotes = await self.fetch_quotes({exchange: [token]})
        for q in quotes:
            if q.token == token:
                return MarketQuote(**{**q.__dict__, "market": market})
        raise AngelOneError("QUOTE_NOT_FOUND", f"No quote returned for {exchange}:{token}")

    async def get_historical_1m_candles(
        self,
        exchange: str,
        token: str,
        from_dt_utc: datetime,
        to_dt_utc: datetime,
        use_cache: bool = True,
    ) -> List[OHLCVBar]:
        """
        Fetch real 1-minute historical candles using centralized SmartAPI rate limiting,
        in-flight single-flight dedup, and completed-session disk caching.
        Never fabricates missing bars.
        """
        from_ist = from_dt_utc.astimezone(IST).strftime("%Y-%m-%d %H:%M")
        to_ist = to_dt_utc.astimezone(IST).strftime("%Y-%m-%d %H:%M")
        cache_key = f"{exchange}:{token}:ONE_MINUTE:{from_ist}:{to_ist}"

        # Only cache windows that ended strictly in the past (never cache forming candles).
        is_completed_window = to_dt_utc < datetime.now(timezone.utc) - timedelta(minutes=2)
        if use_cache and is_completed_window:
            mem = self._hist_cache.get(cache_key)
            if mem is not None:
                self.coordinator.cache_hits += 1
                return list(mem)
            disk = self._load_hist_from_disk(cache_key)
            if disk is not None:
                self._hist_cache[cache_key] = disk
                self.coordinator.cache_hits += 1
                return list(disk)

        inflight = self._hist_inflight.get(cache_key)
        if inflight is not None:
            self.coordinator.dedup_hits += 1
            return list(await inflight)

        async def _fetch() -> List[OHLCVBar]:
            jwt, _ = await self.authenticate(force_refresh=False)
            for attempt in range(3):
                await self.coordinator.acquire("historical")
                try:
                    async with httpx.AsyncClient(timeout=20.0) as client:
                        resp = await client.post(
                            f"{ANGEL_REST_BASE}/rest/secure/angelbroking/historical/v1/getCandleData",
                            headers=self._headers(jwt),
                            json={
                                "exchange": exchange,
                                "symboltoken": token,
                                "interval": "ONE_MINUTE",
                                "fromdate": from_ist,
                                "todate": to_ist,
                            },
                        )
                except httpx.HTTPError as exc:
                    if attempt == 2:
                        raise AngelOneError("ANGEL_NETWORK_ERROR", f"Historical fetch failed: {exc}", retryable=True) from exc
                    self.coordinator.retries += 1
                    await asyncio.sleep(min(20.0, 1.0 * (2**attempt) + random.uniform(0, 0.35)))
                    continue

                text = resp.text
                low_text = text.lower()
                if resp.status_code in (403, 429) or "exceeding access rate" in low_text or "too many requests" in low_text:
                    retry_after = parse_retry_after(resp.headers.get("Retry-After"))
                    backoff = retry_after if retry_after is not None else min(20.0, 2.5 * (2**attempt) + random.uniform(0.2, 0.8))
                    self.coordinator.trigger_cooldown(backoff)
                    logger.warning(
                        "Angel One rate limit on %s:%s (HTTP %s, attempt %d/3, cooldown %.1fs)",
                        exchange,
                        token,
                        resp.status_code,
                        attempt + 1,
                        backoff,
                    )
                    if attempt < 2:
                        self.coordinator.retries += 1
                        continue
                    raise AngelOneError("RATE_LIMITED", f"Angel One historical rate limit reached (HTTP {resp.status_code})", retryable=True)
                if resp.status_code == 401 and attempt == 0:
                    jwt, _ = await self.authenticate(force_refresh=True)
                    self.coordinator.retries += 1
                    continue

                try:
                    payload = resp.json()
                except ValueError as exc:
                    raise AngelOneError("BAD_RESPONSE", f"Non-JSON response (HTTP {resp.status_code})") from exc

                if not isinstance(payload, dict) or not payload.get("status"):
                    code = str((payload.get("errorcode") if isinstance(payload, dict) else None) or "NO_HISTORY")
                    msg = str((payload.get("message") if isinstance(payload, dict) else None) or f"No historical candles ({resp.status_code})")
                    if attempt == 0 and code == "AG8001":
                        jwt, _ = await self.authenticate(force_refresh=True)
                        self.coordinator.retries += 1
                        continue
                    if code == "AB1021" or "too many requests" in msg.lower():
                        backoff = min(20.0, 3.0 * (2**attempt) + random.uniform(0.2, 0.8))
                        self.coordinator.trigger_cooldown(backoff)
                        if attempt < 2:
                            self.coordinator.retries += 1
                            continue
                    raise AngelOneError(code, msg)

                self.last_success_at = datetime.now(timezone.utc)
                bars: List[OHLCVBar] = []
                for row in payload.get("data") or []:
                    if not isinstance(row, list) or len(row) < 6:
                        continue
                    try:
                        dt = datetime.fromisoformat(str(row[0]).replace("Z", "+00:00"))
                        if dt.tzinfo is None:
                            dt = dt.replace(tzinfo=IST)
                        dt_utc = dt.astimezone(timezone.utc)
                        bars.append(
                            OHLCVBar(
                                time=int(dt_utc.timestamp()),
                                timestamp=dt_utc,
                                open=Decimal(str(row[1])),
                                high=Decimal(str(row[2])),
                                low=Decimal(str(row[3])),
                                close=Decimal(str(row[4])),
                                volume=Decimal(str(row[5] or 0)),
                                exchange=exchange,
                                token=token,
                            )
                        )
                    except Exception:
                        continue
                if use_cache and is_completed_window and bars:
                    self._hist_cache[cache_key] = bars
                    self._save_hist_to_disk(cache_key, bars)
                return bars

            raise AngelOneError("RETRIES_EXHAUSTED", "Historical candle retries exhausted", retryable=True)

        task = asyncio.create_task(_fetch())
        self._hist_inflight[cache_key] = task
        try:
            return list(await task)
        finally:
            self._hist_inflight.pop(cache_key, None)

    async def fetch_option_contracts(self, underlying: str, max_age_hours: int = 12) -> List[OptionContract]:
        now = datetime.now(timezone.utc)
        disk_path = (self._cache_dir / "scrip_master.json") if self._cache_dir else None
        if (
            not self._scrip_cache
            and disk_path is not None
            and disk_path.exists()
        ):
            mtime = datetime.fromtimestamp(disk_path.stat().st_mtime, tz=timezone.utc)
            if (now - mtime) <= timedelta(hours=max_age_hours):
                try:
                    self._scrip_cache = json.loads(disk_path.read_text(encoding="utf-8"))
                    self._scrip_cached_at = mtime
                except Exception:
                    self._scrip_cache = []
        if (
            not self._scrip_cache
            or not self._scrip_cached_at
            or (now - self._scrip_cached_at) > timedelta(hours=max_age_hours)
        ):
            async with httpx.AsyncClient(timeout=45.0) as client:
                resp = await client.get(ANGEL_SCRIP_MASTER_URL)
                resp.raise_for_status()
                self._scrip_cache = resp.json()
                self._scrip_cached_at = now
                if disk_path is not None:
                    try:
                        disk_path.parent.mkdir(parents=True, exist_ok=True)
                        disk_path.write_text(resp.text, encoding="utf-8")
                    except Exception:
                        logger.debug("Could not cache scrip master to disk", exc_info=True)
        return normalize_scrip_master_options(self._scrip_cache, underlying)

    async def run_websocket_loop(
        self,
        tokens_by_exchange: Dict[str, List[str]],
        on_message: Callable[[bytes | str], Awaitable[None]],
        stop_event: asyncio.Event,
    ) -> None:
        """
        Single managed Angel One WebSocket Streaming 2.0 connection.
        Never spawns a new connection per 7-second tick; reconnects with exponential backoff + jitter.
        """
        import json

        import websockets

        exchange_type_map = {"NSE": 1, "NFO": 2, "BSE": 3, "BFO": 4}
        backoff = 1.0

        while not stop_event.is_set():
            try:
                jwt, feed_token = await self.authenticate(force_refresh=False)
                headers = {
                    "Authorization": jwt,
                    "x-api-key": self.settings.angel_api_key,
                    "x-client-code": self.settings.angel_client_code,
                    "x-feed-token": feed_token,
                }
                async with websockets.connect(
                    ANGEL_WS_URL,
                    additional_headers=headers,
                    ping_interval=20,
                    ping_timeout=20,
                ) as ws:
                    self.ws_connected = True
                    backoff = 1.0
                    token_list = [
                        {"exchangeType": exchange_type_map[exch], "tokens": toks}
                        for exch, toks in tokens_by_exchange.items()
                        if exch in exchange_type_map and toks
                    ]
                    if token_list:
                        await ws.send(
                            json.dumps(
                                {
                                    "correlationID": "ai-trader-v2",
                                    "action": 1,
                                    "params": {"mode": 1, "tokenList": token_list},
                                }
                            )
                        )
                    while not stop_event.is_set():
                        try:
                            msg = await asyncio.wait_for(ws.recv(), timeout=30.0)
                            self.ws_last_tick_at = datetime.now(timezone.utc)
                            await on_message(msg)
                        except asyncio.TimeoutError:
                            await ws.send("ping")
            except Exception as exc:
                self.ws_connected = False
                self.last_error = f"WebSocket disconnected: {exc}"
                logger.warning("Angel One WS reconnecting", extra={"event": "ws_reconnect"})
                await asyncio.sleep(min(backoff, 60.0) + random.uniform(0, 1.0))
                backoff = min(backoff * 2.0, 60.0)
            finally:
                self.ws_connected = False
