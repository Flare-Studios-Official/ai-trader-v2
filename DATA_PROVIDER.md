# AI Trader V2 — Market Data Provider (`DATA_PROVIDER.md`)

- **Provider:** Angel One SmartAPI (REST + Scrip Master + WebSocket Streaming 2.0)
- **Adapter:** `backend/app/market_data/angel_one.py`
- **Validator:** `backend/app/market_data/validator.py`
- **Resolver:** `backend/app/instruments/resolver.py`

## Credentials Required (Backend Only)
- `ANGEL_API_KEY`
- `ANGEL_CLIENT_CODE`
- `ANGEL_PIN`
- `ANGEL_TOTP_SECRET`
- `ANGEL_CLIENT_PUBLIC_IP` (for historical candles API)

## Core Guarantees
- Single managed WebSocket 2.0 connection (`wss://smartapisocket.angelone.in/smart-stream`) with exponential backoff + jitter. Never creates a connection per 7s tick.
- Token-spacing rate limiter protecting REST quotas.
- Strict candle validation: positive OHLC, OHLC invariants, future timestamp rejection, deduplication, ordering, and gap/coverage reporting.
- **No synthetic option candles or expired-contract substitution.**

## Expired Historical Option Verification Status
- **Not yet live-tested against your Angel One account** because Angel One credentials have not yet been configured in this environment via `scripts/configure_secrets.py`.
- Once credentials are configured, run an authenticated preflight test for `NIFTY`, `SENSEX`, `BANKNIFTY`, and `BANKEX` before claiming Full Replay historical option coverage is live-verified.
