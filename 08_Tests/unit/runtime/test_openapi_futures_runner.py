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


class FakeCheckpointStore:
    def __init__(self, value=0):
        self.value = value
        self.saved = []

    async def load(self, *, collector_id, session_id):
        return self.value

    async def save(self, *, collector_id, session_id, sequence):
        if sequence < self.value:
            raise AssertionError("cursor must be monotonic")
        self.value = sequence
        self.saved.append(sequence)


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
async def test_runner_polls_repeatedly_and_persists_monotonic_cursor():
    collector = FakeCollector([_result(events=2, persisted=2, latest=2)])
    checkpoint = FakeCheckpointStore(0)
    runner = OpenApiFuturesPollingRunner(
        collector, config=OpenApiFuturesPollingConfig(0.001, 10),
        checkpoint_store=checkpoint,
    )
    task = asyncio.create_task(runner.run())
    for _ in range(100):
        if checkpoint.saved:
            break
        await asyncio.sleep(0.001)
    await runner.close()
    await task
    assert checkpoint.saved == [2]
    assert runner.state == "CLOSED"


@pytest.mark.asyncio
async def test_runner_fails_closed_on_missing_or_mismatched_checkpoint():
    missing = OpenApiFuturesPollingRunner(
        FakeCollector([]), config=OpenApiFuturesPollingConfig(1),
        checkpoint_store=type("Missing", (), {"load": staticmethod(_none), "save": None})(),
    )
    with pytest.raises(StorageError, match="checkpoint is missing"):
        await missing.run()
    assert missing.state == "FAILED"

    mismatch = OpenApiFuturesPollingRunner(
        FakeCollector([], start=3), config=OpenApiFuturesPollingConfig(1),
        checkpoint_store=FakeCheckpointStore(2),
    )
    with pytest.raises(StorageError, match="does not match"):
        await mismatch.run()
    assert mismatch.state == "FAILED"


async def _none(*, collector_id: str, session_id: str):
    return None


@pytest.mark.asyncio
async def test_runner_stops_without_cursor_advance_on_overflow_or_partial_persist():
    collector = FakeCollector([_result(events=1, persisted=1, latest=100, overflow=True, continuity="RESET_REQUIRED")])
    checkpoint = FakeCheckpointStore(0)
    runner = OpenApiFuturesPollingRunner(
        collector, config=OpenApiFuturesPollingConfig(1),
        checkpoint_store=checkpoint,
    )
    with pytest.raises(StorageError, match="RESET_REQUIRED"):
        await runner.run()
    assert checkpoint.saved == []
    assert runner.state == "FAILED"

    collector2 = FakeCollector([_result(events=2, persisted=1, latest=1)])
    checkpoint2 = FakeCheckpointStore(0)
    runner2 = OpenApiFuturesPollingRunner(
        collector2, config=OpenApiFuturesPollingConfig(1),
        checkpoint_store=checkpoint2,
    )
    with pytest.raises(StorageError, match="not fully persisted"):
        await runner2.run()
    assert checkpoint2.saved == []
    assert runner2.state == "FAILED"


@pytest.mark.asyncio
async def test_runner_close_unblocks_poll_interval():
    collector = FakeCollector([_result()])
    runner = OpenApiFuturesPollingRunner(
        collector, config=OpenApiFuturesPollingConfig(30),
        checkpoint_store=FakeCheckpointStore(0),
    )
    task = asyncio.create_task(runner.run())
    await asyncio.sleep(0.01)
    await runner.close()
    await asyncio.wait_for(task, 1)
    assert runner.state == "CLOSED"
