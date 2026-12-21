from __future__ import annotations

import logging
import time
import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Awaitable, Callable, Optional

from app.config import LOCKED_SCHEDULER_INTERVAL_SECONDS

logger = logging.getLogger(__name__)


@dataclass
class SchedulerMetrics:
    interval_seconds: int = LOCKED_SCHEDULER_INTERVAL_SECONDS
    running: bool = False
    tick_count: int = 0
    skipped_overlaps: int = 0
    missed_ticks: int = 0
    error_count: int = 0
    last_tick_started_at: Optional[str] = None
    last_tick_completed_at: Optional[str] = None
    last_duration_ms: Optional[float] = None
    last_error: Optional[str] = None


class SevenSecondScheduler:
    def __init__(
        self,
        tick_fn: Callable[[], Awaitable[None]],
        should_run_heavy_work: Optional[Callable[[], bool]] = None,
        heartbeat_fn: Optional[Callable[[SchedulerMetrics], Awaitable[None]]] = None,
        interval_seconds: int = LOCKED_SCHEDULER_INTERVAL_SECONDS,
    ) -> None:
        if interval_seconds != LOCKED_SCHEDULER_INTERVAL_SECONDS:
            raise ValueError(
                f"Scheduler interval is locked to {LOCKED_SCHEDULER_INTERVAL_SECONDS}s in V2 "
                f"(got {interval_seconds}s)."
            )
        self.interval_seconds = LOCKED_SCHEDULER_INTERVAL_SECONDS
        self._tick_fn = tick_fn
        self._should_run_heavy_work = should_run_heavy_work
        self._heartbeat_fn = heartbeat_fn
        self._tick_lock = asyncio.Lock()
        self.metrics = SchedulerMetrics(interval_seconds=LOCKED_SCHEDULER_INTERVAL_SECONDS)

    async def run_single_tick(self) -> bool:
        if self._tick_lock.locked():
            self.metrics.skipped_overlaps += 1
            return False
        async with self._tick_lock:
            start_mono = time.monotonic()
            self.metrics.last_tick_started_at = datetime.now(timezone.utc).isoformat()
            try:
                heavy_needed = self._should_run_heavy_work() if self._should_run_heavy_work else True
                if heavy_needed:
                    await self._tick_fn()
                self.metrics.tick_count += 1
                self.metrics.last_error = None
            except Exception as exc:
                self.metrics.error_count += 1
                self.metrics.last_error = str(exc)
                logger.exception("Scheduler tick error", extra={"event": "scheduler_tick_error"})
            finally:
                elapsed_ms = (time.monotonic() - start_mono) * 1000.0
                self.metrics.last_duration_ms = round(elapsed_ms, 2)
                self.metrics.last_tick_completed_at = datetime.now(timezone.utc).isoformat()
                if self._heartbeat_fn is not None:
                    try:
                        await self._heartbeat_fn(self.metrics)
                    except Exception:
                        logger.warning("Failed to persist scheduler heartbeat")
            return True

    async def run_forever(self, stop_event: asyncio.Event) -> None:
        self.metrics.running = True
        next_deadline = time.monotonic()
        try:
            while not stop_event.is_set():
                await self.run_single_tick()
                next_deadline += self.interval_seconds
                now_mono = time.monotonic()
                if next_deadline < now_mono:
                    missed = int((now_mono - next_deadline) // self.interval_seconds) + 1
                    self.metrics.missed_ticks += missed
                    next_deadline = now_mono + self.interval_seconds
                sleep_for = max(0.05, next_deadline - now_mono)
                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=sleep_for)
                except asyncio.TimeoutError:
                    pass
        finally:
            self.metrics.running = False
