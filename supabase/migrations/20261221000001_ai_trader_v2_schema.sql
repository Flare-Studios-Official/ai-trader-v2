-- ============================================================================
-- AI Trader V2 — Initial Production PostgreSQL Schema (Supabase PG 17)
-- Applied to project: ai-trader-v2 (xuuqwhgckjjzuxfhqtlu)
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS public.paper_accounts (
    account_mode         TEXT PRIMARY KEY CHECK (account_mode IN ('LIVE_PAPER', 'REPLAY')),
    currency             TEXT NOT NULL DEFAULT 'INR' CHECK (currency = 'INR'),
    starting_capital     NUMERIC(18,2) NOT NULL DEFAULT 30000.00 CHECK (starting_capital > 0),
    reserved_capital     NUMERIC(18,2) NOT NULL DEFAULT 5000.00 CHECK (reserved_capital >= 0),
    current_balance      NUMERIC(18,2) NOT NULL DEFAULT 30000.00 CHECK (current_balance >= 0),
    realized_pnl         NUMERIC(18,2) NOT NULL DEFAULT 0.00,
    total_charges        NUMERIC(18,2) NOT NULL DEFAULT 0.00,
    winning_trades       INTEGER NOT NULL DEFAULT 0 CHECK (winning_trades >= 0),
    losing_trades        INTEGER NOT NULL DEFAULT 0 CHECK (losing_trades >= 0),
    total_trades         INTEGER NOT NULL DEFAULT 0 CHECK (total_trades >= 0),
    lot_sizing_mode      TEXT NOT NULL DEFAULT 'WHOLE_LOT' CHECK (lot_sizing_mode = 'WHOLE_LOT'),
    compounding_enabled  BOOLEAN NOT NULL DEFAULT TRUE,
    real_trading_enabled BOOLEAN NOT NULL DEFAULT FALSE CHECK (real_trading_enabled = FALSE),
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO public.paper_accounts (account_mode, starting_capital, reserved_capital, current_balance)
VALUES
    ('LIVE_PAPER', 30000.00, 5000.00, 30000.00),
    ('REPLAY',     30000.00, 5000.00, 30000.00)
ON CONFLICT (account_mode) DO NOTHING;

CREATE TABLE IF NOT EXISTS public.account_settings (
    id                          SMALLINT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    scheduler_interval_seconds  INTEGER NOT NULL DEFAULT 7 CHECK (scheduler_interval_seconds = 7),
    force_close_time_ist        TEXT NOT NULL DEFAULT '15:20',
    replay_schedule_ist         TEXT NOT NULL DEFAULT '18:00',
    max_open_positions          INTEGER NOT NULL DEFAULT 1 CHECK (max_open_positions = 1),
    strategy_name               TEXT NOT NULL DEFAULT 'ApexPulse V13 (1m)',
    strategy_version            TEXT NOT NULL DEFAULT 'v13.1m-python-port-1',
    strategy_sha256             TEXT NOT NULL,
    auto_trade_enabled          BOOLEAN NOT NULL DEFAULT FALSE,
    auto_trade_state            TEXT NOT NULL DEFAULT 'OFF'
        CHECK (auto_trade_state IN ('OFF','ARMED_WAITING_OPEN','ACTIVE','MARKET_UNAVAILABLE','DISABLED_WITH_OPEN_POSITION','ERROR')),
    auto_trade_policy           TEXT
        CHECK (auto_trade_policy IS NULL OR auto_trade_policy IN ('SINGLE_MARKET','CHOOSE_BEST','AUTO_SELECT_ON_OPEN','SELECTED_MARKETS_ON_OPEN')),
    auto_trade_markets          TEXT[] NOT NULL DEFAULT '{}'::TEXT[],
    auto_trade_active_market    TEXT,
    auto_trade_next_session     TIMESTAMPTZ,
    auto_trade_message          TEXT NOT NULL DEFAULT 'Auto Trade is OFF.',
    updated_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO public.account_settings (id, strategy_sha256)
VALUES (1, 'BBD306B0D8ABD3E29E5AD1AB06F97E2EAEBA5021C63FAFAA3BC6B528520C80A9')
ON CONFLICT (id) DO NOTHING;

CREATE TABLE IF NOT EXISTS public.fee_configurations (
    version                 TEXT PRIMARY KEY,
    effective_from          DATE NOT NULL,
    brokerage_per_order_inr NUMERIC(10,2) NOT NULL,
    stt_sell_rate           NUMERIC(12,8) NOT NULL,
    nse_exchange_txn_rate   NUMERIC(12,8) NOT NULL,
    bse_exchange_txn_rate   NUMERIC(12,8) NOT NULL,
    sebi_turnover_rate      NUMERIC(12,8) NOT NULL,
    stamp_duty_buy_rate     NUMERIC(12,8) NOT NULL,
    gst_rate                NUMERIC(8,4)  NOT NULL,
    notes                   TEXT,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO public.fee_configurations (
    version, effective_from, brokerage_per_order_inr, stt_sell_rate,
    nse_exchange_txn_rate, bse_exchange_txn_rate, sebi_turnover_rate,
    stamp_duty_buy_rate, gst_rate, notes
) VALUES (
    'IN_OPT_2025_V1', '2024-10-01', 20.00, 0.00100000,
    0.00035030, 0.00032500, 0.00000100,
    0.00003000, 0.1800,
    'Standard Indian index-option fee schedule post-Oct 2024 STT revision.'
) ON CONFLICT (version) DO NOTHING;

CREATE TABLE IF NOT EXISTS public.market_calendar (
    trading_date    DATE PRIMARY KEY,
    exchange        TEXT NOT NULL DEFAULT 'ALL' CHECK (exchange IN ('ALL','NSE','BSE')),
    is_trading_day  BOOLEAN NOT NULL,
    holiday_name    TEXT,
    notes           TEXT,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.instrument_master (
    token           TEXT PRIMARY KEY,
    exch_seg        TEXT NOT NULL CHECK (exch_seg IN ('NSE','BSE','NFO','BFO')),
    symbol          TEXT NOT NULL,
    name            TEXT NOT NULL,
    instrumenttype  TEXT NOT NULL,
    option_type     TEXT CHECK (option_type IS NULL OR option_type IN ('CE','PE')),
    expiry_raw      TEXT,
    expiry_date     DATE,
    strike          NUMERIC(18,4),
    lotsize         INTEGER NOT NULL CHECK (lotsize > 0),
    tick_size       NUMERIC(10,4) NOT NULL DEFAULT 0.05,
    synced_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_inst_lookup
    ON public.instrument_master (name, exch_seg, instrumenttype, option_type, expiry_date, strike);

CREATE TABLE IF NOT EXISTS public.instrument_master_snapshots (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    synced_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    row_count   INTEGER NOT NULL,
    source      TEXT NOT NULL DEFAULT 'ANGEL_ONE_SCRIP_MASTER',
    status      TEXT NOT NULL CHECK (status IN ('SUCCESS','FAILED')),
    error       TEXT
);

CREATE TABLE IF NOT EXISTS public.market_quotes_cache (
    market          TEXT PRIMARY KEY CHECK (market IN ('NIFTY','SENSEX','BANKNIFTY','BANKEX')),
    exchange        TEXT NOT NULL,
    token           TEXT NOT NULL,
    ltp             NUMERIC(18,4) NOT NULL,
    open_price      NUMERIC(18,4),
    high_price      NUMERIC(18,4),
    low_price       NUMERIC(18,4),
    prev_close      NUMERIC(18,4),
    abs_change      NUMERIC(18,4),
    pct_change      NUMERIC(10,4),
    volume          NUMERIC(20,2) DEFAULT 0,
    open_interest   BIGINT,
    freshness       TEXT NOT NULL DEFAULT 'FRESH',
    received_at     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.market_candles (
    exchange        TEXT NOT NULL,
    token           TEXT NOT NULL,
    candle_time     TIMESTAMPTZ NOT NULL,
    interval_sec    INTEGER NOT NULL DEFAULT 60 CHECK (interval_sec = 60),
    open_price      NUMERIC(18,4) NOT NULL CHECK (open_price > 0),
    high_price      NUMERIC(18,4) NOT NULL CHECK (high_price > 0),
    low_price       NUMERIC(18,4) NOT NULL CHECK (low_price > 0),
    close_price     NUMERIC(18,4) NOT NULL CHECK (close_price > 0),
    volume          NUMERIC(20,2) NOT NULL DEFAULT 0,
    open_interest   BIGINT,
    source          TEXT NOT NULL DEFAULT 'ANGEL_ONE',
    PRIMARY KEY (exchange, token, candle_time, interval_sec),
    CHECK (high_price >= GREATEST(open_price, close_price)),
    CHECK (low_price  <= LEAST(open_price, close_price))
);
CREATE INDEX IF NOT EXISTS idx_candles_time ON public.market_candles (token, candle_time DESC);

CREATE TABLE IF NOT EXISTS public.strategy_signals (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    idempotency_key     TEXT NOT NULL UNIQUE,
    account_mode        TEXT NOT NULL CHECK (account_mode IN ('LIVE_PAPER','REPLAY')),
    market              TEXT NOT NULL CHECK (market IN ('NIFTY','SENSEX','BANKNIFTY','BANKEX')),
    strategy_version    TEXT NOT NULL,
    strategy_sha256     TEXT NOT NULL,
    action              TEXT NOT NULL CHECK (action IN ('BUY','SELL','HOLD')),
    option_type         TEXT CHECK (option_type IS NULL OR option_type IN ('CE','PE')),
    candle_time         TIMESTAMPTZ NOT NULL,
    signal_time         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    close_price         NUMERIC(18,4) NOT NULL,
    trend_dir           SMALLINT NOT NULL,
    quality_score       INTEGER,
    validity            TEXT NOT NULL DEFAULT 'VALID',
    metadata            JSONB NOT NULL DEFAULT '{}'::JSONB
);
CREATE INDEX IF NOT EXISTS idx_signals_market_time
    ON public.strategy_signals (account_mode, market, candle_time DESC);

CREATE TABLE IF NOT EXISTS public.positions (
    id                  TEXT PRIMARY KEY,
    account_mode        TEXT NOT NULL REFERENCES public.paper_accounts(account_mode),
    market              TEXT NOT NULL CHECK (market IN ('NIFTY','SENSEX','BANKNIFTY','BANKEX')),
    exchange            TEXT NOT NULL,
    option_symbol       TEXT NOT NULL,
    option_token        TEXT NOT NULL,
    option_type         TEXT NOT NULL CHECK (option_type IN ('CE','PE')),
    strike_price        NUMERIC(18,2) NOT NULL,
    expiry_date         DATE NOT NULL,
    lots                INTEGER NOT NULL CHECK (lots >= 1),
    lot_size            INTEGER NOT NULL CHECK (lot_size >= 1),
    quantity            INTEGER NOT NULL CHECK (quantity = lots * lot_size),
    entry_price         NUMERIC(18,4) NOT NULL CHECK (entry_price > 0),
    current_price       NUMERIC(18,4) NOT NULL CHECK (current_price > 0),
    exit_price          NUMERIC(18,4),
    entry_charges       NUMERIC(18,2) NOT NULL DEFAULT 0.00,
    total_charges       NUMERIC(18,2) NOT NULL DEFAULT 0.00,
    gross_pnl           NUMERIC(18,2),
    net_pnl             NUMERIC(18,2),
    status              TEXT NOT NULL CHECK (status IN ('OPEN','CLOSING','EXIT_PENDING','CLOSED')),
    result              TEXT CHECK (result IS NULL OR result IN ('WIN','LOSS','BREAKEVEN')),
    exit_reason         TEXT,
    fee_version         TEXT NOT NULL REFERENCES public.fee_configurations(version),
    idempotency_key     TEXT NOT NULL UNIQUE,
    replay_session_id   TEXT,
    entry_time          TIMESTAMPTZ NOT NULL,
    exit_time           TIMESTAMPTZ,
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_one_open_position_per_mode
    ON public.positions (account_mode)
    WHERE status IN ('OPEN', 'CLOSING', 'EXIT_PENDING');

CREATE TABLE IF NOT EXISTS public.transactions (
    id              TEXT PRIMARY KEY,
    account_mode    TEXT NOT NULL REFERENCES public.paper_accounts(account_mode),
    timestamp       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    type            TEXT NOT NULL CHECK (type IN ('INITIAL_CAPITAL','TRADE_ENTRY_MARGIN','TRADE_EXIT_PNL','CHARGES','RESERVE_ALLOCATION','ADJUSTMENT')),
    description     TEXT NOT NULL,
    market          TEXT,
    trade_id        TEXT,
    amount          NUMERIC(18,2) NOT NULL,
    balance_after   NUMERIC(18,2) NOT NULL,
    idempotency_key TEXT UNIQUE
);
CREATE INDEX IF NOT EXISTS idx_txns_mode_time
    ON public.transactions (account_mode, timestamp DESC);

CREATE TABLE IF NOT EXISTS public.daily_summaries (
    account_mode    TEXT NOT NULL REFERENCES public.paper_accounts(account_mode),
    trading_date    DATE NOT NULL,
    total_trades    INTEGER NOT NULL DEFAULT 0,
    winning_trades  INTEGER NOT NULL DEFAULT 0,
    losing_trades   INTEGER NOT NULL DEFAULT 0,
    gross_pnl       NUMERIC(18,2) NOT NULL DEFAULT 0.00,
    total_charges   NUMERIC(18,2) NOT NULL DEFAULT 0.00,
    net_pnl         NUMERIC(18,2) NOT NULL DEFAULT 0.00,
    ending_balance  NUMERIC(18,2) NOT NULL,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (account_mode, trading_date)
);

CREATE TABLE IF NOT EXISTS public.replay_sessions (
    id                      TEXT PRIMARY KEY,
    session_key             TEXT NOT NULL UNIQUE,
    trading_date            DATE NOT NULL,
    state                   TEXT NOT NULL CHECK (state IN (
        'IDLE','QUEUED','CHECKING_CALENDAR','CHECKING_DATA','DOWNLOADING_CANDLES',
        'PROCESSING_MARKETS','PROCESSING_TRADES','SAVING_RESULTS',
        'COMPLETED','INCOMPLETE','BLOCKED','FAILED'
    )),
    progress_percent        INTEGER NOT NULL DEFAULT 0 CHECK (progress_percent BETWEEN 0 AND 100),
    strategy_version        TEXT NOT NULL,
    data_quality_status     TEXT NOT NULL,
    underlying_verified     BOOLEAN NOT NULL DEFAULT FALSE,
    option_verified         BOOLEAN NOT NULL DEFAULT FALSE,
    coverage_percent        NUMERIC(6,2),
    missing_contracts       JSONB NOT NULL DEFAULT '[]'::JSONB,
    warnings                JSONB NOT NULL DEFAULT '[]'::JSONB,
    errors                  JSONB NOT NULL DEFAULT '[]'::JSONB,
    execution_assumptions   JSONB NOT NULL DEFAULT '[]'::JSONB,
    total_trades            INTEGER NOT NULL DEFAULT 0,
    winning_trades          INTEGER NOT NULL DEFAULT 0,
    losing_trades           INTEGER NOT NULL DEFAULT 0,
    gross_pnl               NUMERIC(18,2) NOT NULL DEFAULT 0.00,
    total_charges           NUMERIC(18,2) NOT NULL DEFAULT 0.00,
    net_pnl                 NUMERIC(18,2) NOT NULL DEFAULT 0.00,
    starting_capital        NUMERIC(18,2) NOT NULL DEFAULT 30000.00,
    ending_capital          NUMERIC(18,2) NOT NULL DEFAULT 30000.00,
    max_drawdown            NUMERIC(18,2) NOT NULL DEFAULT 0.00,
    started_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at            TIMESTAMPTZ,
    scheduled_for_ist       TEXT NOT NULL DEFAULT '18:00'
);
CREATE INDEX IF NOT EXISTS idx_replay_sessions_date
    ON public.replay_sessions (trading_date DESC, started_at DESC);

CREATE TABLE IF NOT EXISTS public.replay_market_results (
    session_id          TEXT NOT NULL REFERENCES public.replay_sessions(id) ON DELETE CASCADE,
    market              TEXT NOT NULL CHECK (market IN ('NIFTY','SENSEX','BANKNIFTY','BANKEX')),
    state               TEXT NOT NULL,
    progress_percent    INTEGER NOT NULL DEFAULT 0,
    candles_processed   INTEGER NOT NULL DEFAULT 0,
    candles_expected    INTEGER NOT NULL DEFAULT 0,
    trades              INTEGER NOT NULL DEFAULT 0,
    winning_trades      INTEGER NOT NULL DEFAULT 0,
    losing_trades       INTEGER NOT NULL DEFAULT 0,
    gross_pnl           NUMERIC(18,2) NOT NULL DEFAULT 0.00,
    charges             NUMERIC(18,2) NOT NULL DEFAULT 0.00,
    net_pnl             NUMERIC(18,2) NOT NULL DEFAULT 0.00,
    data_quality        JSONB NOT NULL DEFAULT '{}'::JSONB,
    message             TEXT,
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (session_id, market)
);

CREATE TABLE IF NOT EXISTS public.engine_heartbeats (
    worker_id                   TEXT PRIMARY KEY,
    scheduler_interval_seconds  INTEGER NOT NULL DEFAULT 7 CHECK (scheduler_interval_seconds = 7),
    status                      TEXT NOT NULL,
    tick_count                  BIGINT NOT NULL DEFAULT 0,
    missed_ticks                BIGINT NOT NULL DEFAULT 0,
    error_count                 BIGINT NOT NULL DEFAULT 0,
    ws_connected                BOOLEAN NOT NULL DEFAULT FALSE,
    last_tick_at                TIMESTAMPTZ,
    last_quote_at               TIMESTAMPTZ,
    last_error                  TEXT,
    lease_expires_at            TIMESTAMPTZ,
    updated_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.system_kv (
    key         TEXT PRIMARY KEY,
    value       JSONB NOT NULL DEFAULT '{}'::JSONB,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.audit_log (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    timestamp       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    correlation_id  TEXT,
    event_type      TEXT NOT NULL,
    severity        TEXT NOT NULL DEFAULT 'INFO' CHECK (severity IN ('INFO','SUCCESS','WARNING','ERROR')),
    market          TEXT,
    account_mode    TEXT,
    summary         TEXT NOT NULL,
    details         JSONB NOT NULL DEFAULT '{}'::JSONB
);
CREATE INDEX IF NOT EXISTS idx_audit_time ON public.audit_log (timestamp DESC);

DO $$
DECLARE
    tbl TEXT;
BEGIN
    FOREACH tbl IN ARRAY ARRAY[
        'paper_accounts', 'account_settings', 'fee_configurations',
        'market_calendar', 'instrument_master', 'instrument_master_snapshots',
        'market_quotes_cache', 'market_candles', 'strategy_signals',
        'positions', 'transactions', 'daily_summaries',
        'replay_sessions', 'replay_market_results',
        'engine_heartbeats', 'system_kv', 'audit_log'
    ]
    LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY;', tbl);
    END LOOP;
END $$;
