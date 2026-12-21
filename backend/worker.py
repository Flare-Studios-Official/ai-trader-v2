"""
Portable persistent Python worker for AI Trader V2.

Runs:
  - Locked 7-second monotonic server-side scheduler
  - Single managed Angel One WebSocket 2.0 binary tick stream -> 1m candle aggregator
  - REST historical gap recovery when a minute gap is detected
  - Live Paper ApexPulse V13 engine (exact unmodified strategy brain)
  - Full Supabase hydration on startup & persistence for heartbeats, accounts,
    positions, trades, transactions, signals, and Auto Trade state

NOTE: Do NOT run this as a Vercel serverless function or browser timer.
Deploy on a persistent container host (Docker / VPS / dedicated worker).
"""
from __future__ import annotations

import asyncio
import logging
import signal
from datetime import datetime, timedelta, timezone
from typing import Dict

from app.api.routes import AppRuntime
from app.calendar.exchange_calendar import MARKET_EXCHANGE, MARKET_INDEX_TOKENS
from app.config import LOCKED_SCHEDULER_INTERVAL_SECONDS, PRIORITY_ORDER, Settings
from app.logging_setup import configure_logging
from app.market_data.aggregator import MinuteCandleAggregator, parse_angel_ws_binary_tick
from app.market_data.models import OHLCVBar
from app.scheduler.scheduler import SchedulerMetrics, SevenSecondScheduler

logger = logging.getLogger(__name__)

# Reverse map from (exchange, index_token) -> market symbol
_INDEX_TOKEN_TO_MARKET: Dict[tuple[str, str], str] = {
    (MARKET_EXCHANGE[m], MARKET_INDEX_TOKENS[m]): m for m in PRIORITY_ORDER
}


async def main() -> None:
    configure_logging()
    settings = Settings()
    runtime = AppRuntime(settings)
    aggregator = MinuteCandleAggregator()
    pending_confirmed_bars: Dict[str, OHLCVBar] = {}
    stop_event = asyncio.Event()

    # Restart recovery: hydrate accounts, open positions, trades, transactions & Auto Trade state
    if runtime.repo.enabled:
        await runtime.repo.hydrate_broker(runtime.broker)
        await runtime.repo.hydrate_auto_trade_state(runtime.auto_trade)
        logger.info("Hydrated broker and Auto Trade state from Supabase", extra={"event": "worker_hydrated"})

    loop = asyncio.get_running_loop()
    for sig_name in ("SIGINT", "SIGTERM"):
        sig = getattr(signal, sig_name, None)
        if sig is not None:
            try:
                loop.add_signal_handler(sig, stop_event.set)
            except NotImplementedError:
                pass

    async def persist_heartbeat(metrics: SchedulerMetrics) -> None:
        now = datetime.now(timezone.utc)
        runtime.worker_last_heartbeat = now
        if runtime.db.enabled:
            await runtime.db.upsert(
                "engine_heartbeats",
                {
                    "worker_id": settings.worker_id,
                    "scheduler_interval_seconds": LOCKED_SCHEDULER_INTERVAL_SECONDS,
                    "status": "HEALTHY" if metrics.error_count == 0 else "DEGRADED",
                    "tick_count": metrics.tick_count,
                    "missed_ticks": metrics.missed_ticks,
                    "error_count": metrics.error_count,
                    "ws_connected": runtime.angel.ws_connected,
                    "last_tick_at": metrics.last_tick_completed_at,
                    "last_quote_at": (
                        runtime.angel.ws_last_tick_at.isoformat()
                        if runtime.angel.ws_last_tick_at
                        else None
                    ),
                    "last_error": metrics.last_error,
                    "lease_expires_at": (now + timedelta(seconds=21)).isoformat(),
                    "updated_at": now.isoformat(),
                },
                on_conflict="worker_id",
            )

    def should_run_heavy_work() -> bool:
        has_open = runtime.broker.get_account("LIVE_PAPER").open_position is not None
        return runtime.auto_trade.state.enabled or has_open

    async def _recover_gaps() -> None:
        for exch, tok, missing_from, missing_to in aggregator.pop_gaps():
            market = _INDEX_TOKEN_TO_MARKET.get((exch, tok))
            if not market:
                continue
            try:
                recovered = await runtime.angel.get_historical_1m_candles(
                    exchange=exch,
                    token=tok,
                    from_dt_utc=datetime.fromtimestamp(missing_from, tz=timezone.utc),
                    to_dt_utc=datetime.fromtimestamp(missing_to, tz=timezone.utc),
                )
                for rb in recovered:
                    # Feed strictly chronological bars directly into strategy engine adapter
                    if rb.time > runtime.engine.last_processed_candle.get(market, 0):
                        pending_confirmed_bars[market] = rb
            except Exception:
                logger.warning("REST gap recovery failed", extra={"event": "gap_recovery_failed", "market": market})

    async def engine_tick() -> None:
        if not settings.angel_configured:
            return
        now = datetime.now(timezone.utc)
        for closed_bar in aggregator.flush_closed(now):
            market = _INDEX_TOKEN_TO_MARKET.get((closed_bar.exchange, closed_bar.token))
            if market:
                pending_confirmed_bars[market] = closed_bar

        await _recover_gaps()

        if not pending_confirmed_bars and runtime.broker.get_account("LIVE_PAPER").open_position is None:
            return

        bars_snapshot = dict(pending_confirmed_bars)
        pending_confirmed_bars.clear()

        contracts_by_mkt = {}
        for m in bars_snapshot:
            try:
                contracts_by_mkt[m] = await runtime.angel.fetch_option_contracts(m)
            except Exception:
                contracts_by_mkt[m] = []

        decisions = runtime.engine.process_confirmed_candles(
            confirmed_bars_by_market=bars_snapshot,
            option_contracts_by_market=contracts_by_mkt,
            option_ltp_map=dict(aggregator.last_ltp),
            now_utc=now,
        )
        if decisions and runtime.repo.enabled:
            for sig in runtime.engine.last_signals.values():
                await runtime.repo.persist_signal(sig, "LIVE_PAPER")
            acct = runtime.broker.get_account("LIVE_PAPER")
            await runtime.repo.persist_account(runtime.broker, "LIVE_PAPER")
            if acct.open_position is not None:
                await runtime.repo.persist_position(acct.open_position)
            if acct.transactions:
                await runtime.repo.persist_transaction(acct.transactions[-1])

    scheduler = SevenSecondScheduler(
        tick_fn=engine_tick,
        should_run_heavy_work=should_run_heavy_work,
        heartbeat_fn=persist_heartbeat,
        interval_seconds=LOCKED_SCHEDULER_INTERVAL_SECONDS,
    )

    tasks = [asyncio.create_task(scheduler.run_forever(stop_event))]

    if settings.angel_configured:
        tokens_by_exch: dict[str, list[str]] = {}
        for m in PRIORITY_ORDER:
            exch = MARKET_EXCHANGE[m]
            tokens_by_exch.setdefault(exch, []).append(MARKET_INDEX_TOKENS[m])

        async def on_ws_message(msg: bytes | str) -> None:
            tick = parse_angel_ws_binary_tick(msg)
            if tick is None:
                return
            confirmed = aggregator.ingest_tick(tick)
            if confirmed is not None:
                market = _INDEX_TOKEN_TO_MARKET.get((confirmed.exchange, confirmed.token))
                if market:
                    pending_confirmed_bars[market] = confirmed

        tasks.append(
            asyncio.create_task(
                runtime.angel.run_websocket_loop(tokens_by_exch, on_ws_message, stop_event)
            )
        )
    else:
        logger.warning("Angel One credentials not configured — worker running in heartbeat-only mode.")

    logger.info(
        "AI Trader V2 worker started (locked 7s scheduler)",
        extra={"event": "worker_started"},
    )
    await asyncio.gather(*tasks)


if __name__ == "__main__":
    asyncio.run(main())
