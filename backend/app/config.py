from __future__ import annotations

import os
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import List, Tuple

from dotenv import load_dotenv

# Always load backend/.env regardless of cwd (e.g., repo root or api/index.py), without overriding OS env
_BACKEND_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
if _BACKEND_ENV_FILE.exists():
    load_dotenv(_BACKEND_ENV_FILE, override=False)
load_dotenv(override=False)

MARKET_SYMBOLS: Tuple[str, ...] = ("NIFTY", "SENSEX", "BANKNIFTY", "BANKEX")
PRIORITY_ORDER: Tuple[str, ...] = ("NIFTY", "SENSEX", "BANKNIFTY", "BANKEX")

# Locked V2 product constants
LOCKED_SCHEDULER_INTERVAL_SECONDS = 7
LOCKED_STARTING_CAPITAL_INR = Decimal("30000.00")
LOCKED_RESERVED_CAPITAL_INR = Decimal("5000.00")
LOCKED_MAX_OPEN_POSITIONS = 1
LOCKED_FORCE_CLOSE_TIME_IST = "15:20"
DEFAULT_REPLAY_SCHEDULE_IST = "18:00"
PRIMARY_STRATEGY_ID = "BOLLINGER_20_2_10M"
PRIMARY_STRATEGY_VERSION = "bollinger-20-2-10m-v1.0.0"
PRIMARY_STRATEGY_TIMEFRAME = "10m"
LOCKED_SIZING_POLICY = "full_capital"
APP_TIMEZONE = "Asia/Kolkata"
APP_VERSION = "2.3.0-bollinger-10m"
REAL_TRADING_ENABLED = False  # Permanently disabled in V2


@dataclass(frozen=True)
class Settings:
    """Server-side runtime settings. Secrets are read from environment only."""

    env: str = field(default_factory=lambda: os.getenv("APP_ENV", "production"))
    cors_origins: List[str] = field(
        default_factory=lambda: [
            o.strip()
            for o in os.getenv(
                "CORS_ORIGINS",
                "http://localhost:5173,https://flare-studios-official.github.io",
            ).split(",")
            if o.strip()
        ]
    )

    # Supabase V2 (server-only service role key MUST never be exposed to frontend)
    supabase_url: str = field(default_factory=lambda: os.getenv("SUPABASE_URL", "").rstrip("/"))
    supabase_service_key: str = field(
        default_factory=lambda: os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    )
    supabase_anon_key: str = field(default_factory=lambda: os.getenv("SUPABASE_ANON_KEY", ""))

    # Optional admin API token protecting state-changing endpoints when deployed publicly
    api_admin_token: str = field(default_factory=lambda: os.getenv("API_ADMIN_TOKEN", ""))

    # Angel One SmartAPI (backend only)
    angel_api_key: str = field(default_factory=lambda: os.getenv("ANGEL_API_KEY", ""))
    angel_client_code: str = field(default_factory=lambda: os.getenv("ANGEL_CLIENT_CODE", ""))
    angel_pin: str = field(default_factory=lambda: os.getenv("ANGEL_PIN", ""))
    angel_totp_secret: str = field(default_factory=lambda: os.getenv("ANGEL_TOTP_SECRET", ""))
    angel_client_public_ip: str = field(
        default_factory=lambda: os.getenv("ANGEL_CLIENT_PUBLIC_IP", "")
    )

    # Engine & replay settings (scheduler interval is locked to 7s)
    scheduler_interval_seconds: int = LOCKED_SCHEDULER_INTERVAL_SECONDS
    starting_capital_inr: Decimal = LOCKED_STARTING_CAPITAL_INR
    reserved_capital_inr: Decimal = LOCKED_RESERVED_CAPITAL_INR
    force_close_time_ist: str = LOCKED_FORCE_CLOSE_TIME_IST
    replay_schedule_ist: str = field(
        default_factory=lambda: os.getenv("REPLAY_SCHEDULE_IST", DEFAULT_REPLAY_SCHEDULE_IST)
    )
    quote_stale_seconds: int = field(
        default_factory=lambda: int(os.getenv("QUOTE_STALE_SECONDS", "30"))
    )
    replay_min_coverage_pct: Decimal = field(
        default_factory=lambda: Decimal(os.getenv("REPLAY_MIN_COVERAGE_PCT", "90.00"))
    )
    replay_slippage_bps: Decimal = field(
        default_factory=lambda: Decimal(os.getenv("REPLAY_SLIPPAGE_BPS", "10"))
    )
    build_id: str = field(
        default_factory=lambda: os.getenv("VERCEL_GIT_COMMIT_SHA", os.getenv("BUILD_ID", "local"))
    )
    worker_id: str = field(
        default_factory=lambda: os.getenv("WORKER_ID", f"worker-{os.getpid()}")
    )

    @property
    def supabase_configured(self) -> bool:
        return bool(self.supabase_url and self.supabase_service_key)

    @property
    def angel_configured(self) -> bool:
        return bool(
            self.angel_api_key
            and self.angel_client_code
            and self.angel_pin
            and self.angel_totp_secret
        )

    @property
    def real_trading_enabled(self) -> bool:
        return False
