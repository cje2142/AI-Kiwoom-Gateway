from __future__ import annotations

import asyncio

import pytest

from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.scheduling.rest_scheduler import (
    RestSchedule,
    RestScheduler,
)


@pytest.mark.asyncio
async def test_scheduler_uses_host_submitter_and_drains_before_close():
    entered = asyncio.Event()
    release = asyncio.Event()
    calls = []
    async def submit(request):
        calls.append(request)
        entered.set()
        await release.wait()
        return "persisted"

    schedule = RestSchedule(
        "quotes", "rest-quotes", submit,
        lambda: {"request_id": "q1"}, interval_sec=10,
    )
    scheduler = RestScheduler((schedule,), queue_maxsize=2)
    await scheduler.start()
    await scheduler.wait_for_first_submission("quotes", timeout=1)
    await asyncio.wait_for(entered.wait(), 1)
    stop = asyncio.create_task(scheduler.stop())
    await asyncio.sleep(0)
    assert scheduler.state == "STOPPING"
    assert not stop.done()
    release.set()
    await stop
    result = await scheduler.get_result()
    assert result.status == "COMPLETED"
    assert result.value == "persisted"
    assert calls == [{"request_id": "q1"}]
    assert scheduler.state == "CLOSED"
    assert scheduler.health_snapshot["in_flight"] == 0


@pytest.mark.asyncio
async def test_scheduler_serializes_same_collector_and_enforces_min_interval():
    first_entered = asyncio.Event()
    release_first = asyncio.Event()
    started = []
    async def submit(request):
        started.append(asyncio.get_running_loop().time())
        if request == 1:
            first_entered.set()
            await release_first.wait()
        return request

    first = RestSchedule("a", "same", submit, lambda: 1, 0.02, 0.05)
    second = RestSchedule("b", "same", submit, lambda: 2, 0.02, 0.05)
    scheduler = RestScheduler((first, second), queue_maxsize=4)
    await scheduler.start()
    await scheduler.wait_for_first_submission("a", timeout=1)
    await asyncio.wait_for(first_entered.wait(), 1)
    await asyncio.sleep(0.04)
    release_first.set()
    await asyncio.sleep(0.12)
    scheduler.begin_drain()
    await scheduler.stop()
    assert len(started) >= 2
    assert all(b - a >= 0.045 for a, b in zip(started, started[1:]))




def test_scheduler_rejects_conflicting_collector_min_intervals():
    async def submit(request):
        return request

    first = RestSchedule("a", "same", submit, lambda: 1, 0.02, 0.0)
    second = RestSchedule("b", "same", submit, lambda: 2, 0.02, 0.05)
    with pytest.raises(ValueError, match="same min_interval_sec"):
        RestScheduler((first, second))


@pytest.mark.asyncio
async def test_scheduler_queue_saturation_is_counted_without_unbounded_growth():
    entered = asyncio.Event()
    release = asyncio.Event()
    async def submit(request):
        entered.set()
        await release.wait()
        return request

    schedule = RestSchedule("fast", "c", submit, lambda: object(), 0.001)
    scheduler = RestScheduler((schedule,), queue_maxsize=1)
    await scheduler.start()
    await scheduler.wait_for_first_submission("fast", timeout=1)
    await asyncio.wait_for(entered.wait(), 1)
    await asyncio.sleep(0.02)
    snapshot = scheduler.health_snapshot
    assert snapshot["queue_depth"] <= 1
    assert snapshot["rejected"] > 0
    release.set()
    await scheduler.stop()
    assert scheduler.state == "CLOSED"


@pytest.mark.asyncio
async def test_scheduler_rejects_duplicate_schedule_ids_and_bad_capacity():
    noop = lambda request: asyncio.sleep(0)
    item = RestSchedule("dup", "collector", noop, lambda: None, 1)
    with pytest.raises(ValueError, match="unique"):
        RestScheduler((item, item))
    with pytest.raises(ValueError, match="queue_maxsize"):
        RestScheduler((item,), queue_maxsize=0)


@pytest.mark.asyncio
async def test_scheduler_stop_waiter_cancellation_does_not_cancel_shutdown():
    entered = asyncio.Event()
    release = asyncio.Event()
    async def submit(request):
        entered.set()
        await release.wait()
        return True

    item = RestSchedule("slow", "c", submit, lambda: None, 10)
    scheduler = RestScheduler((item,))
    await scheduler.start()
    await scheduler.wait_for_first_submission("slow", timeout=1)
    await asyncio.wait_for(entered.wait(), 1)
    first = asyncio.create_task(scheduler.stop())
    await asyncio.sleep(0)
    first.cancel()
    with pytest.raises(asyncio.CancelledError):
        await first
    second = asyncio.create_task(scheduler.stop())
    release.set()
    await second
    assert scheduler.state == "CLOSED"


@pytest.mark.asyncio
async def test_scheduler_build_failure_is_reported_and_does_not_kill_loop():
    count = 0
    async def submit(request):
        return request
    def build():
        nonlocal count
        count += 1
        if count == 1:
            raise ValueError("synthetic build error")
        return count

    item = RestSchedule("build", "c", submit, build, 0.05)
    scheduler = RestScheduler((item,))
    await scheduler.start()
    failed = await asyncio.wait_for(scheduler.get_result(), 1)
    assert failed.status == "REQUEST_BUILD_FAILED"
    assert failed.error_type == "ValueError"
    await scheduler.stop()
