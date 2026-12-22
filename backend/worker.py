"""
Portable persistent Python worker for AI Trader V2.

Fixes implemented from the Master Forensic Audit:
- P0-1/P0-2: Refreshes Auto Trade state from `account_settings` (id=1) every tick.
- P0-3: Persists closed trades by closing the original OPEN position row in Supabase.
- P0-4: Fail-closed startup hydration — halts cleanly if DB hydration fails (never overwrites balance).
- P0-5: Subscribes resolved option tokens & open-position option token on the WS 2.0 stream.
- P1-5: Per-market chronological bar queue (List[OHLCVBar]) — never drops earlier confirmed bars.
- P1-6: Always runs signal generation & adapter state updates (gates only order entries on Auto Trade).
- P1-8/P1-9: Exchange-keyed `(exchange, token)` fresh LTP map with staleness filtering.
- P1-14/P1-15/P1-17: Persists ALL transactions per tick, durable skip decisions, and adapter state.
- DONCHIAN_10_15M: 7-second loop monitors open positions & MTM every 7s; strategy evaluates ONLY
  on strictly completed IST-aligned 15-minute candles via FifteenMinuteCandleAggregator.
"""
from __future__ import annotations

import asyncio
import logging
import signal
from datetime import datetime, timedelta, timezone
from typing import Dict, List

from app.api.routes import AppRuntime
from app.calendar.exchange_calendar import MARKET_EXCHANGE, MARKET_INDEX_TOKENS
from app.config import LOCKED_SCHEDULER_INTERVAL_SECONDS, PRIORITY_ORDER, Settings
from app.logging_setup import configure_logging
from app.market_data.aggregator import MinuteCandleAggregator, parse_angel_ws_binary_tick
from app.market_data.candles_15m import FifteenMinuteCandleAggregator
from app.market_data.models import OHLCVBar
from app.scheduler.scheduler import SchedulerMetrics, SevenSecondScheduler

logger = logging.getLogger(__name__)

_INDEX_TOKEN_TO_MARKET: Dict[tuple[str, str], str] = {
    (MARKET_EXCHANGE[m], MARKET_INDEX_TOKENS[m]): m for m in PRIORITY_ORDER
}


async def main() -> None:
    configure_logging()
    settings = Settings()
    runtime = AppRuntime(settings)
    aggregator = MinuteCandleAggregator()
    aggregator_15m = FifteenMinuteCandleAggregator()
    pending_confirmed_bars: Dict[str, List[OHLCVBar]] = {}
    cached_contracts: Dict[str, List] = {}
    last_contract_refresh: datetime | None = None
    stop_event = asyncio.Event()

    # P0-4: Fail-closed restart recovery! Halt worker if DB hydration fails.
    if runtime.repo.enabled:
        try:
            await runtime.repo.hydrate_broker(runtime.broker)
            await runtime.repo.hydrate_auto_trade_state(runtime.auto_trade)
            for m in PRIORITY_ORDER:
                saved_b64 = await runtime.repo.hydrate_adapter_state(m)
                if saved_b64:
                    try:
                        runtime.engine.adapters[m].restore_state_b64(saved_b64)
                    except ValueError as exc:
                        logger.warning("Skipped stale adapter state for %s: %s", m, exc)
            logger.info("Hydrated broker, Auto Trade, and adapter state from Supabase", extra={"event": "worker_hydrated"})
        except Exception as exc:
            logger.exception("CRITICAL: Supabase hydration failed — refusing to start worker to prevent overwriting account state (P0-4).")
            raise SystemExit(1) from exc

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

    def _enqueue_bar(market: str, bar: OHLCVBar) -> None:
        if runtime.engine.strategy_timeframe == "15m":
            closed_15m = aggregator_15m.ingest_confirmed_1m(market, bar)
            if closed_15m is None:
                return
            target_bar = closed_15m
        else:
            target_bar = bar
        queue = pending_confirmed_bars.setdefault(market, [])
        if all(existing.time != target_bar.time for existing in queue):
            queue.append(target_bar)
            queue.sort(key=lambda b: b.time)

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
                for rb in sorted(recovered, key=lambda b: b.time):
                    if rb.time > runtime.engine.last_processed_candle.get(market, 0):
                        _enqueue_bar(market, rb)
            except Exception:
                logger.warning("REST gap recovery failed", extra={"event": "gap_recovery_failed", "market": market})

    async def engine_tick() -> None:
        nonlocal last_contract_refresh
        now = datetime.now(timezone.utc)

        # P0-1/P0-2: Sync Auto Trade state from Supabase every tick
        if runtime.repo.enabled:
            try:
                await runtime.repo.hydrate_auto_trade_state(runtime.auto_trade)
            except Exception:
                logger.warning("Failed refreshing Auto Trade state from Supabase")

        if not settings.angel_configured:
            return

        # P2-2: Refresh scrip master cache at most once per 6 hours (not every tick)
        if last_contract_refresh is None or (now - last_contract_refresh) > timedelta(hours=6):
            for m in PRIORITY_ORDER:
                try:
                    cached_contracts[m] = await runtime.angel.fetch_option_contracts(m)
                except Exception:
                    logger.warning("Scrip master refresh failed for %s", m)
            last_contract_refresh = now

        for closed_bar in aggregator.flush_closed(now):
            market = _INDEX_TOKEN_TO_MARKET.get((closed_bar.exchange, closed_bar.token))
            if market:
                _enqueue_bar(market, closed_bar)

        # Flush any strictly completed 15m buckets past their closing boundary (DONCHIAN_10_15M)
        if runtime.engine.strategy_timeframe == "15m":
            for market, closed_15m in aggregator_15m.flush_closed(now).items():
                queue = pending_confirmed_bars.setdefault(market, [])
                if all(existing.time != closed_15m.time for existing in queue):
                    queue.append(closed_15m)
                    queue.sort(key=lambda b: b.time)

        await _recover_gaps()

        # P1-5: Drain bars in strict chronological order across all markets
        acct = runtime.broker.get_account("LIVE_PAPER")
        prev_open_pos = acct.open_position
        prev_txn_count = len(acct.transactions)
        prev_trade_count = len(acct.trades)

        all_timestamps = sorted({b.time for bars in pending_confirmed_bars.values() for b in bars})
        fresh_ltps = aggregator.fresh_ltp_map(now, settings.quote_stale_seconds)

        decisions: List[Dict[str, object]] = []
        if all_timestamps:
            for ts in all_timestamps:
                slice_map: Dict[str, OHLCVBar] = {}
                for m, q in list(pending_confirmed_bars.items()):
                    matching = [b for b in q if b.time == ts]
                    if matching:
                        slice_map[m] = matching[0]
                        pending_confirmed_bars[m] = [b for b in q if b.time != ts]
                        if not pending_confirmed_bars[m]:
                            pending_confirmed_bars.pop(m, None)
                decisions.extend(
                    runtime.engine.process_confirmed_candles(
                        confirmed_bars_by_market=slice_map,
                        option_contracts_by_market=cached_contracts,
                        option_ltp_map=fresh_ltps,
                        now_utc=now,
                    )
                )
        elif acct.open_position is not None:
            decisions.extend(
                runtime.engine.process_confirmed_candles(
                    confirmed_bars_by_market={},
                    option_contracts_by_market=cached_contracts,
                    option_ltp_map=fresh_ltps,
                    now_utc=now,
                )
            )

        if runtime.repo.enabled and (decisions or all_timestamps):
            for m, sig in runtime.engine.last_signals.items():
                await runtime.repo.persist_signal(sig, "LIVE_PAPER")
                await runtime.repo.persist_adapter_state(m, runtime.engine.adapters[m].dump_state_b64())
            for dec in decisions:
                await runtime.repo.persist_decision(dec, "LIVE_PAPER")

            # P0-3: If a position was closed this tick, update the ORIGINAL row to CLOSED!
            if prev_open_pos is not None and len(acct.trades) > prev_trade_count:
                new_trades = acct.trades[: len(acct.trades) - prev_trade_count]
                for tr in new_trades:
                    await runtime.repo.persist_closed_trade(
                        trade=tr,
                        exchange=prev_open_pos.exchange,
                        token=prev_open_pos.option_token,
                        idempotency_key=prev_open_pos.idempotency_key,
                        position_id=prev_open_pos.id,
                    )

            # Persist newly opened position (if any)
            if acct.open_position is not None:
                await runtime.repo.persist_position(acct.open_position)

            # P1-15: Persist EVERY transaction emitted during this tick (never just [-1])
            if len(acct.transactions) > prev_txn_count:
                await runtime.repo.persist_transactions(acct.transactions[prev_txn_count:])

            # P0-4: Only persists because hydrate_broker() set _hydrated = True
            await runtime.repo.persist_account(runtime.broker, "LIVE_PAPER")

    scheduler = SevenSecondScheduler(
        tick_fn=engine_tick,
        should_run_heavy_work=lambda: True,  # P1-6: Always advance strategy brain; orders gated inside engine
        heartbeat_fn=persist_heartbeat,
        interval_seconds=LOCKED_SCHEDULER_INTERVAL_SECONDS,
    )

    tasks = [asyncio.create_task(scheduler.run_forever(stop_event))]

    if settings.angel_configured:
        tokens_by_exch: dict[str, list[str]] = {}
        for m in PRIORITY_ORDER:
            exch = MARKET_EXCHANGE[m]
            tokens_by_exch.setdefault(exch, []).append(MARKET_INDEX_TOKENS[m])
        # P0-5: Also subscribe open position's option token if hydrated on restart
        open_pos = runtime.broker.get_account("LIVE_PAPER").open_position
        if open_pos is not None:
            tokens_by_exch.setdefault(open_pos.exchange, []).append(open_pos.option_token)

        async def on_ws_message(msg: bytes | str) -> None:
            tick = parse_angel_ws_binary_tick(msg)
            if tick is None:
                return
            confirmed = aggregator.ingest_tick(tick)
            if confirmed is not None:
                market = _INDEX_TOKEN_TO_MARKET.get((confirmed.exchange, confirmed.token))
                if market:
                    _enqueue_bar(market, confirmed)

        tasks.append(
            asyncio.create_task(
                runtime.angel.run_websocket_loop(tokens_by_exch, on_ws_message, stop_event)
            )
        )
    else:
        logger.warning("Angel One credentials not configured — worker running in heartbeat-only mode.")

    logger.info(
        "AI Trader V2 worker started (locked 7s scheduler, 15m strategy aggregation)",
        extra={"event": "worker_started"},
    )
    await asyncio.gather(*tasks)


if __name__ == "__main__":
    asyncio.run(main())
