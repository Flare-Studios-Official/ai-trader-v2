# AI Trader V2 — Database Schema (`DATABASE.md`)

- **Supabase Project:** `ai-trader-v2`
- **Project Ref:** `xuuqwhgckjjzuxfhqtlu`
- **Region:** `eu-west-1`
- **Engine:** PostgreSQL `17.12`
- **Migration Applied:** `supabase/migrations/20261221000001_ai_trader_v2_schema.sql`

## Key Tables (17 total, RLS enabled on ALL)
- `paper_accounts` — Seeded with `LIVE_PAPER` and `REPLAY` (`₹30,000.00` starting, `₹5,000.00` reserve, `real_trading_enabled = FALSE`).
- `account_settings` — Locked `scheduler_interval_seconds = 7`, `max_open_positions = 1`, `force_close_time_ist = '15:20'`, ApexPulse SHA-256 hash, persisted Auto Trade state.
- `fee_configurations` — Versioned Indian F&O fee schedule (`IN_OPT_2025_V1`).
- `market_calendar` — Dynamic NSE/BSE exchange calendar overrides.
- `instrument_master` / `instrument_master_snapshots` — Normalized broker option contracts (`expiry_raw` kept separate from ISO `expiry_date`).
- `market_quotes_cache` / `market_candles` — Validated 1m base candles and quote cache.
- `strategy_signals` — Exact ApexPulse V13 signals with unique `idempotency_key`.
- `positions` — Enforces **max 1 open position per account mode atomically** via partial unique index `uq_one_open_position_per_mode`.
- `transactions` — Append-only `NUMERIC(18,2)` ledger.
- `daily_summaries`, `replay_sessions`, `replay_market_results`, `engine_heartbeats`, `system_kv`, `audit_log`.

## Financial Safety
- Zero `FLOAT` columns for money/prices — all use `NUMERIC(18,2)` or `NUMERIC(18,4)`.
- Public access blocked via Row Level Security; server-side `service_role` only.
