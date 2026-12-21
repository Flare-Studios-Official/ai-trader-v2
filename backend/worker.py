from __future__ import annotations

import asyncio
import logging
import signal
from datetime import datetime, timedelta, timezone

from app.api.routes import AppRuntime
from app.calendar.exchange_calendar import MARKET_EXCHANGE, MARKET_INDEX_TOKENS
from app.config import LOCKED_SCHEDULER_INTERVAL_SECONDS, PRIORITY_ORDER, Settings
from app.logging_setup import configure_logging
from app.scheduler.scheduler import SchedulerMetrics, SevenSecondScheduler

logger = logging.getLogger(__name__)


async def main() -> None:
    configure_logging()
    settings = Settings()
    runtime = AppRuntime(settings)
    stop_event = asyncio.Event()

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
                    "last_quote_at": runtime.angel.ws_last_tick_at.isoformat() if runtime.angel.ws_last_tick_at else None,
                    "last_error": metrics.last_error,
                    "lease_expires_at": (now + timedelta(seconds=21)).isoformat(),
                    "updated_at": now.isoformat(),
                },
                on_conflict="worker_id",
            )

    def should_run_heavy_work() -> bool:
        has_open = runtime.broker.get_account("LIVE_PAPER").open_position is not None
        return runtime.auto_trade.state.enabled or has_open

    async def engine_tick() -> None:
        if not settings.angel_configured:
            return
        logger.info("Engine tick executed (7s interval)", extra={"event": "engine_tick"})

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

        async def on_ws_message(_msg: bytes | str) -> None:
            return

        tasks.append(asyncio.create_task(runtime.angel.run_websocket_loop(tokens_by_exch, on_ws_message, stop_event)))
    else:
        logger.warning("Angel One credentials not configured — worker running in heartbeat-only mode.")

    logger.info("AI Trader V2 worker started (locked 7s scheduler)", extra={"event": "worker_started"})
    await asyncio.gather(*tasks)


if __name__ == "__main__":
    asyncio.run(main())
