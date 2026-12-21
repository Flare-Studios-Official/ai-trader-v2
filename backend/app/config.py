from __future__ import annotations

import os
from dataclasses import dataclass, field
from decimal import Decimal
from typing import List, Tuple

from dotenv import load_dotenv

load_dotenv()

MARKET_SYMBOLS: Tuple[str, ...] = ("NIFTY", "SENSEX", "BANKNIFTY", "BANKEX")
PRIORITY_ORDER: Tuple[str, ...] = ("NIFTY", "SENSEX", "BANKNIFTY", "BANKEX")

LOCKED_SCHEDULER_INTERVAL_SECONDS = 7
LOCKED_STARTING_CAPITAL_INR = Decimal("30000.00")
LOCKED_RESERVED_CAPITAL_INR = Decimal("5000.00")
LOCKED_MAX_OPEN_POSITIONS = 1
LOCKED_FORCE_CLOSE_TIME_IST = "15:20"
DEFAULT_REPLAY_SCHEDULE_IST = "18:00"
APP_TIMEZONE = "Asia/Kolkata"
APP_VERSION = "2.0.0-backend"
REAL_TRADING_ENABLED = False


@dataclass(frozen=True)
class Settings:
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
    supabase_url: str = field(default_factory=lambda: os.getenv("SUPABASE_URL", "").rstrip("/"))
    supabase_service_key: str = field(
        default_factory=lambda: os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    )
    supabase_anon_key: str = field(default_factory=lambda: os.getenv("SUPABASE_ANON_KEY", ""))
    api_admin_token: str = field(default_factory=lambda: os.getenv("API_ADMIN_TOKEN", ""))
    angel_api_key: str = field(default_factory=lambda: os.getenv("ANGEL_API_KEY", ""))
    angel_client_code: str = field(default_factory=lambda: os.getenv("ANGEL_CLIENT_CODE", ""))
    angel_pin: str = field(default_factory=lambda: os.getenv("ANGEL_PIN", ""))
    angel_totp_secret: str = field(default_factory=lambda: os.getenv("ANGEL_TOTP_SECRET", ""))
    angel_client_public_ip: str = field(
        default_factory=lambda: os.getenv("ANGEL_CLIENT_PUBLIC_IP", "")
    )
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
