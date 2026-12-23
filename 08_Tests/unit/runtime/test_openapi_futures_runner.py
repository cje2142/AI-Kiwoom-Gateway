from __future__ import annotations

import asyncio

import pytest

from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.runtime.openapi_futures_runner import (
    OpenApiFuturesPollingConfig,
    OpenApiFuturesPollingRunner,
)


class FakeCollector:
    collector_id = "futures"
    session_id = "session"

    def __init__(self, results, start=0):
        self.results = list(results)
        self.after_sequence = start
        self.last_persisted_sequence = start
        self.calls = 0

    async def poll_once(self, *, limit):
        self.calls += 1
        if self.results:
            result = self.results.pop(0)
            self.after_sequence = result.latest_sequence
            if result.persisted_count:
                self.last_persisted_sequence = result.latest_sequence
            return result
        await asyncio.Event().wait()


def _result(*, events=0, persisted=0, latest=0, overflow=False, continuity="CONTIGUOUS"):
    from ai_kiwoom_gateway.collectors.openapi_futures import OpenApiPollResult
    return OpenApiPollResult(events, persisted, latest, overflow, continuity)


def test_config_rejects_invalid_poll_bounds():
    with pytest.raises(ValueError):
        OpenApiFuturesPollingConfig(interval_sec=0)
    with pytest.raises(ValueError):
        OpenApiFuturesPollingConfig(interval_sec=1, batch_limit=0)
    with pytest.raises(ValueError):
        OpenApiFuturesPollingConfig(interval_sec=1, batch_limit=1001)


@pytest.mark.asyncio
async def test_runner_does_not_write_checkpoint_after_ack():
    collector = FakeCollector([_result(events=2, persisted=2, latest=2)], start=2)
    collector.source_identity = "adapter-A"
    runner = OpenApiFuturesPollingRunner(
        collector, config=OpenApiFuturesPollingConfig(0.001, 10),
    )
    task = asyncio.create_task(runner.run())
    await asyncio.sleep(0.01)
    await runner.close()
    await task
    assert runner.state == "CLOSED"
    assert collector.last_persisted_sequence == 2


@pytest.mark.asyncio
async def test_runner_fails_closed_when_runtime_did_not_resolve_source_identity():
    collector = FakeCollector([])
    collector.source_identity = None
    runner = OpenApiFuturesPollingRunner(
        collector, config=OpenApiFuturesPollingConfig(1),
    )
    with pytest.raises(StorageError, match="source identity"):
        await runner.run()
    assert runner.state == "FAILED"


@pytest.mark.asyncio
async def test_runner_stops_without_cursor_advance_on_overflow_or_partial_persist():
    collector = FakeCollector([_result(events=1, persisted=1, latest=100, overflow=True, continuity="RESET_REQUIRED")])
    collector.source_identity = "adapter-A"
    runner = OpenApiFuturesPollingRunner(
        collector, config=OpenApiFuturesPollingConfig(1),
    )
    with pytest.raises(StorageError, match="RESET_REQUIRED"):
        await runner.run()
    assert runner.state == "FAILED"

    collector2 = FakeCollector([_result(events=2, persisted=1, latest=1)])
    collector2.source_identity = "adapter-A"
    runner2 = OpenApiFuturesPollingRunner(
        collector2, config=OpenApiFuturesPollingConfig(1),
    )
    with pytest.raises(StorageError, match="not fully persisted"):
        await runner2.run()
    assert runner2.state == "FAILED"


@pytest.mark.asyncio
async def test_runner_close_unblocks_poll_interval():
    collector = FakeCollector([_result()])
    collector.source_identity = "adapter-A"
    runner = OpenApiFuturesPollingRunner(
        collector, config=OpenApiFuturesPollingConfig(30),
    )
    task = asyncio.create_task(runner.run())
    await asyncio.sleep(0.01)
    await runner.close()
    await asyncio.wait_for(task, 1)
    assert runner.state == "CLOSED"


@pytest.mark.asyncio
async def test_runner_close_cancels_inflight_poll():
    collector = FakeCollector([])
    collector.source_identity = "adapter-A"
    runner = OpenApiFuturesPollingRunner(
        collector, config=OpenApiFuturesPollingConfig(30),
    )
    task = asyncio.create_task(runner.run())
    await asyncio.sleep(0.01)
    await runner.close()
    await asyncio.wait_for(task, 1)
    assert runner.state == "CLOSED"


@pytest.mark.asyncio
async def test_runner_immediately_polls_again_after_full_batch():
    collector = FakeCollector(
        [
            _result(events=2, persisted=2, latest=2),
            _result(events=0, persisted=0, latest=2),
        ],
        start=0,
    )
    collector.source_identity = "adapter-A"
    runner = OpenApiFuturesPollingRunner(
        collector, config=OpenApiFuturesPollingConfig(30, 2),
    )
    task = asyncio.create_task(runner.run())
    try:
        await asyncio.wait_for(_wait_for_calls(collector, 2), timeout=1)
        assert collector.calls == 2
    finally:
        await runner.close()
        await asyncio.wait_for(task, 1)
    assert runner.state == "CLOSED"


async def _wait_for_calls(collector, expected):
    while collector.calls < expected:
        await asyncio.sleep(0)
