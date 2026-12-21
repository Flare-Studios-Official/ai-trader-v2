#!/usr/bin/env python3
"""
AI Trader V2 — Secure Terminal Credential Setup Wizard

Collects backend-only credentials with masked input (getpass), validates basic
format without printing values, and writes them to backend/.env (which is
gitignored). NEVER writes secrets to frontend .env files or Git-tracked files.
"""
from __future__ import annotations

import getpass
from pathlib import Path
from typing import List, Tuple

TARGET_ENV = Path(__file__).resolve().parent.parent / "backend" / ".env"

# (env_name, description, required, used_by, secret_mask)
CREDENTIALS: List[Tuple[str, str, bool, str, bool]] = [
    ("SUPABASE_URL", "Supabase V2 Project URL (https://xuuqwhgckjjzuxfhqtlu.supabase.co)", True, "API + Worker", False),
    ("SUPABASE_SERVICE_ROLE_KEY", "Supabase server-only service_role key (NEVER expose to frontend)", True, "API + Worker", True),
    ("ANGEL_API_KEY", "Angel One SmartAPI app API Key", False, "Worker + Replay + Live Data", True),
    ("ANGEL_CLIENT_CODE", "Angel One Client Code", False, "Worker + Replay + Live Data", False),
    ("ANGEL_PIN", "Angel One login PIN / MPIN", False, "Worker + Replay + Live Data", True),
    ("ANGEL_TOTP_SECRET", "Angel One Base32 TOTP secret (for automated 2FA)", False, "Worker + Replay + Live Data", True),
    ("ANGEL_CLIENT_PUBLIC_IP", "Public IP registered with Angel One API key", False, "Historical Candles API", False),
    ("API_ADMIN_TOKEN", "Optional shared secret protecting /auto-trade and /replay POST routes", False, "FastAPI Security", True),
    ("CORS_ORIGINS", "Comma-separated allowed frontend origins", False, "FastAPI CORS", False),
]


def main() -> None:
    print("=" * 72)
    print("AI Trader V2 — Secure Backend Credential Wizard")
    print("=" * 72)
    print("Secrets are masked, never echoed, and saved strictly to backend/.env")
    print("(gitignored). Press Enter on any optional value to skip it.\n")

    print("Credential Inventory:")
    for name, desc, required, used_by, _ in CREDENTIALS:
        tag = "REQUIRED" if required else "optional"
        print(f"  - {name:28s} [{tag:8s}] ({used_by}) :: {desc}")
    print()

    lines: List[str] = []
    skipped: List[str] = []

    for name, desc, required, _, is_secret in CREDENTIALS:
        prompt = f"{name} ({'required' if required else 'optional, Enter to skip'}): "
        val = getpass.getpass(prompt) if is_secret else input(prompt)
        val = val.strip()
        if not val:
            skipped.append(name)
            continue
        if name == "SUPABASE_URL" and not val.startswith("https://"):
            print(f"  [warn] {name} should start with https:// (value saved as entered).")
        lines.append(f"{name}={val}")

    TARGET_ENV.parent.mkdir(parents=True, exist_ok=True)
    TARGET_ENV.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("\nSaved backend/.env successfully (values hidden).")
    print(f"Configured keys: {len(lines)}")
    if skipped:
        print(f"Skipped keys ({len(skipped)}): {', '.join(skipped)}")
    print("\nRemember: NEVER copy server secrets into VITE_* frontend variables or commit .env files.")


if __name__ == "__main__":
    main()
