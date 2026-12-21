# AI Trader V2 — ApexPulse Integration (`APEXPULSE_INTEGRATION.md`)

## Vendored Source & Integrity
- Original source directory: `pine-python/`
- Vendored engine (unmodified): `backend/app/strategy/vendor/apexpulse.py`
- Manifest with SHA-256 hashes: `backend/app/strategy/vendor/MANIFEST.json`
- Verified SHA-256 of `apexpulse.py`:
  `BBD306B0D8ABD3E29E5AD1AB06F97E2EAEBA5021C63FAFAA3BC6B528520C80A9`

## Verification Status
- **Internal test suite (`pine-python/test_apexpulse.py`):** 41/41 passed on Python 3.12.10.
- **Adapter test suite (`backend/tests/test_apexpulse_adapter.py`):** hash verification, BUY/SELL alternation, forming-bar rollback, restart state serialization/restore, duplicate rejection, and 5m/15m reconstruction from 1m base.
- **TradingView CSV Parity:** **PENDING** real TradingView export (`pine_debug_part1.pine` / `pine_debug_part2.pine` + `parity_test.py`). Parity against TradingView is NOT claimed until that export diff reports 0 mismatches.
