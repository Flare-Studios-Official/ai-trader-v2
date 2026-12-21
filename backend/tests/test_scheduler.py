from __future__ import annotations

import asyncio

import pytest

from app.scheduler.scheduler import SevenSecondScheduler


def test_scheduler_rejects_non_seven_second_interval():
    async def noop():
        pass

    with pytest.raises(ValueError):
        SevenSecondScheduler(tick_fn=noop, interval_seconds=5)


def test_scheduler_prevents_overlap_and_tracks_heartbeat():
    async def run():
        calls = 0
        heartbeats = 0

        async def slow_tick():
            nonlocal calls
            calls += 1
            await asyncio.sleep(0.05)

        async def hb(_metrics):
            nonlocal heartbeats
            heartbeats += 1

        sched = SevenSecondScheduler(tick_fn=slow_tick, heartbeat_fn=hb, interval_seconds=7)
        r1, r2 = await asyncio.gather(sched.run_single_tick(), sched.run_single_tick())
        assert {r1, r2} == {True, False} and calls == 1 and heartbeats == 1
        assert sched.metrics.skipped_overlaps == 1 and sched.metrics.interval_seconds == 7

    asyncio.run(run())
