from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import pytest

from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.capture.realtime_raw_builder import RealtimeRawCaptureBuilder
from ai_kiwoom_gateway.collectors.realtime.endpoint_registry import get_realtime_endpoint
from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore
from ai_kiwoom_gateway.storage.writer import StorageWriter
from ai_kiwoom_gateway.storage.realtime_catalog_writer import RealtimeSegmentStorageWriter


def _capture(capture_id: str) -> PendingRawCapture:
    now = datetime.now(timezone.utc)
    return PendingRawCapture(
        capture_id=capture_id,
        session_id="writer-session",
        collector_id="writer-test",
        collector_sequence=1,
        source="KIWOOM",
        source_channel="KIWOOM_REST",
        source_endpoint="synthetic",
        transport="REST",
        capture_type="RAW_REST_RESPONSE",
        asset_class=None,
        market=None,
        symbol=None,
        request_id=capture_id,
        subscription_id=None,
        source_time_raw=None,
        source_time=None,
        source_time_quality="MISSING",
        received_at=now,
        capture_completed_at=now,
        capture_fidelity="WIRE_EXACT",
        request_context={},
        payload_encoding="UTF8_TEXT",
        payload_raw=b"{}",
        payload_sha256="0" * 64,
        payload_size_bytes=2,
        transport_status="HTTP_200",
        validation={},
        metadata={},
    )


def _store(tmp_path):
    store = SQLiteStore.open(tmp_path / "writer.sqlite3")
    store.initialize_schema("04_Core/storage/schema_v0.1.sql")
    store.create_session(
        session_id="writer-session",
        gateway_version="0.1.0",
        config_hash="test",
        host_instance_id="test-host",
    )
    return store


def _writer(store, *, queue_maxsize=4, allocator=None):
    return StorageWriter(
        store,
        allocator or StoreSequenceAllocator(store.connection, range_size=8),
        queue_maxsize=queue_maxsize,
    )


@pytest.mark.asyncio
async def test_writer_start_stop_diagnostics_only(tmp_path, capsys):
    """One-test probe: report worker/task/event state around start and stop."""
    store = _store(tmp_path)
    writer = _writer(store)
    try:
        print("DIAG phase=before_start state=", writer.state,
              "worker_done=", writer._worker_done.is_set(),
              "queue_size=", writer.queue_size, flush=True)

        await writer.start()
        worker = writer._task
        print("DIAG phase=after_start state=", writer.state,
              "worker_exists=", worker is not None,
              "worker_done=", writer._worker_done.is_set(),
              "worker_task_done=", worker.done() if worker else None,
              "worker_task_cancelled=", worker.cancelled() if worker else None,
              "worker_task_name=", worker.get_name() if worker else None,
              "queue_size=", writer.queue_size, flush=True)

        await asyncio.sleep(0)
        print("DIAG phase=after_worker_yield state=", writer.state,
              "worker_done=", writer._worker_done.is_set(),
              "worker_task_done=", worker.done() if worker else None,
              "worker_task_cancelled=", worker.cancelled() if worker else None,
              "queue_size=", writer.queue_size, flush=True)

        stop_task = asyncio.create_task(writer.stop(), name="diagnostic-stop")
        await asyncio.sleep(0)
        print("DIAG phase=stop_entered state=", writer.state,
              "worker_done=", writer._worker_done.is_set(),
              "worker_task_done=", worker.done() if worker else None,
              "stop_task_done=", stop_task.done(),
              "stop_task_name=", stop_task.get_name(),
              "queue_size=", writer.queue_size, flush=True)
        print("DIAG phase=close_event_wakeup_wait state=", writer.state,
              "closing_event=", writer._closing_event.is_set(),
              "queue_size=", writer.queue_size,
              "worker_task_stack=",
              [f"{frame.f_code.co_name}:{frame.f_lineno}"
               for frame in worker.get_stack()] if worker else None,
              "stop_task_stack=",
              [f"{frame.f_code.co_name}:{frame.f_lineno}"
               for frame in stop_task.get_stack()], flush=True)

        try:
            await asyncio.wait_for(asyncio.shield(stop_task), timeout=3)
        except asyncio.TimeoutError:
            print("DIAG phase=stop_timeout state=", writer.state,
                  "worker_done=", writer._worker_done.is_set(),
                  "worker_task_done=", worker.done() if worker else None,
                  "worker_task_stack=",
                  [f"{frame.f_code.co_name}:{frame.f_lineno}"
                   for frame in worker.get_stack()] if worker else None,
                  "stop_task_done=", stop_task.done(),
                  "stop_task_stack=",
                  [f"{frame.f_code.co_name}:{frame.f_lineno}"
                   for frame in stop_task.get_stack()],
                  "queue_size=", writer.queue_size, flush=True)
            stop_task.cancel()
            await asyncio.gather(stop_task, return_exceptions=True)
            if worker is not None and not worker.done():
                worker.cancel()
                await asyncio.gather(worker, return_exceptions=True)
            print("DIAG phase=after_diagnostic_cleanup state=", writer.state,
                  "worker_done=", writer._worker_done.is_set(),
                  "worker_task_done=", worker.done() if worker else None,
                  "queue_size=", writer.queue_size, flush=True)
            pytest.fail("diagnostic stop timed out after 3 seconds")
        print("DIAG phase=stop_complete state=", writer.state,
              "worker_done=", writer._worker_done.is_set(),
              "worker_task_done=", worker.done() if worker else None,
              "stop_task_done=", stop_task.done(),
              "queue_size=", writer.queue_size, flush=True)
    finally:
        if writer._task is not None and not writer._task.done():
            writer._task.cancel()
            await asyncio.gather(writer._task, return_exceptions=True)
        store.close()


@pytest.mark.asyncio
async def test_writer_start_stop_is_idempotent_and_terminal(tmp_path):
    store = _store(tmp_path)
    writer = _writer(store)
    try:
        await writer.start()
        await writer.start()
        assert writer.state == "RUNNING"
        await asyncio.gather(writer.stop(), writer.stop())
        assert writer.state == "CLOSED"
        assert writer.queue_size == 0
        await asyncio.wait_for(writer._queue.join(), timeout=1)
        await writer.stop()
        with pytest.raises(StorageError, match="cannot start from CLOSED"):
            await writer.start()
        with pytest.raises(StorageError, match="CLOSED"):
            await writer.submit(_capture("closed-submit"))
    finally:
        store.close()


@pytest.mark.asyncio
async def test_queue_full_rejects_without_allocating_sequence(tmp_path):
    store = _store(tmp_path)

    class BlockingAllocator:
        def __init__(self):
            self.calls = 0
            self.entered = asyncio.Event()
            self.release = asyncio.Event()
            self.real = StoreSequenceAllocator(store.connection, range_size=8)

        async def next_sequence(self):
            self.calls += 1
            self.entered.set()
            await self.release.wait()
            return await self.real.next_sequence()

    allocator = BlockingAllocator()
    writer = _writer(store, queue_maxsize=1, allocator=allocator)
    try:
        await writer.start()
        first = asyncio.create_task(writer.submit(_capture("first")))
        await allocator.entered.wait()
        second = asyncio.create_task(writer.submit(_capture("second")))
        for _ in range(20):
            if writer.queue_size == 1:
                break
            await asyncio.sleep(0)
        assert writer.queue_size == 1
        rejected = await writer.submit(_capture("third"))
        assert rejected.status == "COLLECTED_NOT_PERSISTED"
        assert rejected.error_code == "StorageQueueFull"
        assert rejected.store_sequence is None
        assert allocator.calls == 1
        allocator.release.set()
        a1, a2 = await asyncio.gather(first, second)
        assert [a1.store_sequence, a2.store_sequence] == [1, 2]
        await writer.stop()
    finally:
        allocator.release.set()
        if writer.state == "RUNNING":
            await writer.stop()
        store.close()


@pytest.mark.asyncio
async def test_cancelled_submitter_does_not_cancel_accepted_write(tmp_path):
    store = _store(tmp_path)
    writer = _writer(store)
    try:
        await writer.start()
        task = asyncio.create_task(writer.submit(_capture("cancel-caller")))
        await asyncio.sleep(0)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        await writer.stop()
        row = store.connection.execute(
            "SELECT capture_id, store_sequence FROM raw_capture"
        ).fetchone()
        assert row["capture_id"] == "cancel-caller"
        assert row["store_sequence"] == 1
    finally:
        if writer.state == "RUNNING":
            await writer.stop()
        store.close()


@pytest.mark.asyncio
async def test_worker_fatal_error_settles_current_and_queued_requests(tmp_path):
    store = _store(tmp_path)

    allocator = StoreSequenceAllocator(store.connection, range_size=8)
    writer = _writer(store, queue_maxsize=4, allocator=allocator)
    entered = asyncio.Event()
    release = asyncio.Event()

    async def fatal_persist(_request):
        entered.set()
        await release.wait()
        raise RuntimeError("synthetic worker-fatal")

    writer._persist_request = fatal_persist
    try:
        await writer.start()
        first = asyncio.create_task(writer.submit(_capture("fatal-current")))
        await entered.wait()
        second = asyncio.create_task(writer.submit(_capture("fatal-queued")))
        for _ in range(20):
            if writer.queue_size == 1:
                break
            await asyncio.sleep(0)
        assert writer.queue_size == 1
        release.set()
        a1, a2 = await asyncio.wait_for(
            asyncio.gather(first, second),
            timeout=2,
        )
        assert a1.status == "COLLECTED_NOT_PERSISTED"
        assert a1.error_code == "StorageWriterWorkerFailed"
        assert a2.status == "COLLECTED_NOT_PERSISTED"
        assert a2.error_code == "StorageWriterWorkerFailed"
        assert writer.state == "FAILED"
        with pytest.raises(StorageError, match="FAILED"):
            await writer.submit(_capture("after-failure"))
        with pytest.raises(StorageError, match="worker failed"):
            await writer.stop()
        assert writer.state == "FAILED"
    finally:
        release.set()
        task = getattr(writer, "_task", None)
        if task is not None and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        store.close()


@pytest.mark.asyncio
async def test_submit_racing_stop_is_either_accepted_or_rejected(tmp_path):
    store = _store(tmp_path)
    writer = _writer(store)
    try:
        await writer.start()
        submissions = [
            asyncio.create_task(writer.submit(_capture(f"race-{i}")))
            for i in range(20)
        ]
        stopper = asyncio.create_task(writer.stop())
        results = await asyncio.gather(*submissions, return_exceptions=True)
        await stopper
        accepted = [item for item in results if not isinstance(item, BaseException)]
        rejected = [item for item in results if isinstance(item, StorageError)]
        assert len(accepted) + len(rejected) == len(submissions)
        assert all(
            item.status in {"PERSISTED", "COLLECTED_NOT_PERSISTED"}
            for item in accepted
        )
        assert writer.state == "CLOSED"
        assert writer.queue_size == 0
        await asyncio.wait_for(writer._queue.join(), timeout=1)
        rows = store.connection.execute(
            "SELECT capture_id, store_sequence FROM raw_capture"
        ).fetchall()
        persisted_ids = {row["capture_id"] for row in rows}
        acknowledged_persisted_ids = {
            item.capture_id for item in accepted if item.status == "PERSISTED"
        }
        assert persisted_ids == acknowledged_persisted_ids
        assert len(rows) == sum(item.status == "PERSISTED" for item in accepted)
    finally:
        if writer.state == "RUNNING":
            await writer.stop()
        store.close()



@pytest.mark.asyncio
async def test_submit_before_start_is_rejected(tmp_path):
    store = _store(tmp_path)
    writer = _writer(store)
    try:
        with pytest.raises(StorageError, match="NEW"):
            await writer.submit(_capture("before-start"))
        assert writer.queue_size == 0
        assert store.connection.execute(
            "SELECT COUNT(*) FROM raw_capture"
        ).fetchone()[0] == 0
    finally:
        await writer.stop()
        store.close()


@pytest.mark.asyncio
async def test_invalid_queue_capacity_is_rejected(tmp_path):
    store = _store(tmp_path)
    try:
        allocator = StoreSequenceAllocator(store.connection, range_size=8)
        with pytest.raises(ValueError, match="queue_maxsize must be > 0"):
            StorageWriter(store, allocator, queue_maxsize=0)
    finally:
        store.close()



@pytest.mark.asyncio
async def test_stop_drains_full_queue_before_close(tmp_path):
    store = _store(tmp_path)

    class BlockingAllocator:
        def __init__(self):
            self.calls = 0
            self.entered = asyncio.Event()
            self.release = asyncio.Event()
            self.real = StoreSequenceAllocator(store.connection, range_size=8)

        async def next_sequence(self):
            self.calls += 1
            self.entered.set()
            await self.release.wait()
            return await self.real.next_sequence()

    allocator = BlockingAllocator()
    writer = _writer(store, queue_maxsize=1, allocator=allocator)
    try:
        await writer.start()
        first = asyncio.create_task(writer.submit(_capture("stop-first")))
        await allocator.entered.wait()
        second = asyncio.create_task(writer.submit(_capture("stop-second")))
        for _ in range(20):
            if writer.queue_size == 1:
                break
            await asyncio.sleep(0)
        assert writer.queue_size == 1
        stopper = asyncio.create_task(writer.stop())
        await asyncio.sleep(0)
        assert writer.state == "CLOSING"
        allocator.release.set()
        a1, a2 = await asyncio.wait_for(
            asyncio.gather(first, second),
            timeout=2,
        )
        await asyncio.wait_for(stopper, timeout=2)
        assert [a1.store_sequence, a2.store_sequence] == [1, 2]
        assert writer.state == "CLOSED"
        assert writer.queue_size == 0
        await asyncio.wait_for(writer._queue.join(), timeout=1)
    finally:
        allocator.release.set()
        if writer.state == "RUNNING":
            await writer.stop()
        store.close()


@pytest.mark.asyncio
async def test_worker_cancellation_settles_current_and_queued_requests(tmp_path):
    store = _store(tmp_path)

    class BlockingAllocator:
        def __init__(self):
            self.entered = asyncio.Event()
            self.block = asyncio.Event()

        async def next_sequence(self):
            self.entered.set()
            await self.block.wait()
            return 1

    allocator = BlockingAllocator()
    writer = _writer(store, queue_maxsize=2, allocator=allocator)
    try:
        await writer.start()
        first = asyncio.create_task(writer.submit(_capture("cancel-current")))
        await allocator.entered.wait()
        second = asyncio.create_task(writer.submit(_capture("cancel-queued")))
        for _ in range(20):
            if writer.queue_size == 1:
                break
            await asyncio.sleep(0)
        assert writer.queue_size == 1
        writer._task.cancel()
        a1, a2 = await asyncio.wait_for(
            asyncio.gather(first, second),
            timeout=2,
        )
        assert a1.error_code == "StorageWriterWorkerFailed"
        assert a2.error_code == "StorageWriterWorkerFailed"
        assert writer.state == "FAILED"
        assert writer.queue_size == 0
        await asyncio.wait_for(writer._queue.join(), timeout=1)
        with pytest.raises(StorageError, match="worker failed"):
            await writer.stop()
    finally:
        task = getattr(writer, "_task", None)
        if task is not None and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        store.close()


@pytest.mark.asyncio
async def test_stop_and_worker_failure_race_completes_without_hanging(tmp_path):
    store = _store(tmp_path)

    allocator = StoreSequenceAllocator(store.connection, range_size=8)
    writer = _writer(store, queue_maxsize=1, allocator=allocator)
    entered = asyncio.Event()
    release = asyncio.Event()

    async def fatal_persist(_request):
        entered.set()
        await release.wait()
        raise RuntimeError("stop-race-worker-failure")

    writer._persist_request = fatal_persist
    try:
        await writer.start()
        first = asyncio.create_task(writer.submit(_capture("stop-race-current")))
        await entered.wait()
        second = asyncio.create_task(writer.submit(_capture("stop-race-queued")))
        for _ in range(20):
            if writer.queue_size == 1:
                break
            await asyncio.sleep(0)
        assert writer.queue_size == 1

        stopper = asyncio.create_task(writer.stop())
        for _ in range(20):
            if writer.state == "CLOSING":
                break
            await asyncio.sleep(0)
        assert writer.state == "CLOSING"
        release.set()

        a1, a2 = await asyncio.wait_for(
            asyncio.gather(first, second),
            timeout=2,
        )
        with pytest.raises(StorageError, match="worker failed"):
            await asyncio.wait_for(stopper, timeout=2)
        assert a1.error_code == "StorageWriterWorkerFailed"
        assert a2.error_code == "StorageWriterWorkerFailed"
        assert writer.state == "FAILED"
        assert writer.queue_size == 0
        await asyncio.wait_for(writer._queue.join(), timeout=1)
    finally:
        release.set()
        task = getattr(writer, "_task", None)
        if task is not None and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        store.close()

@pytest.mark.asyncio
async def test_central_writer_routes_mixed_sqlite_and_realtime_with_one_sequence(
    tmp_path,
) -> None:
    store = _store(tmp_path)
    backend = RealtimeSegmentStorageWriter(store=store, root=tmp_path / "raw")
    allocator = StoreSequenceAllocator(store.connection, range_size=8)
    writer = StorageWriter(
        store,
        allocator,
        queue_maxsize=8,
        realtime_backend=backend,
    )
    realtime = RealtimeRawCaptureBuilder().build_real_entry_capture(
        session_id="writer-session",
        collector_id="rt",
        collector_sequence=2,
        subscription_id="sub",
        endpoint=get_realtime_endpoint("0B"),
        entry={
            "type": "0B",
            "item": "005930",
            "values": {"20": "10000", "15": "+1"},
        },
        received_at=datetime(2026, 9, 24, 1, 0, 2, tzinfo=timezone.utc),
    )
    try:
        await writer.start()
        a1 = await writer.submit(_capture("mixed-sqlite-1"))
        a2 = await writer.submit(realtime)
        a3 = await writer.submit(_capture("mixed-sqlite-3"))
        await writer.stop()
        assert [a1.store_sequence, a2.store_sequence, a3.store_sequence] == [1, 2, 3]
        assert a1.storage_location == "SQLITE:raw_capture"
        assert a2.storage_location is not None and a2.storage_location.startswith("NDJSON:")
        assert a3.storage_location == "SQLITE:raw_capture"
        raw_rows = store.connection.execute(
            "SELECT capture_id, store_sequence FROM raw_capture ORDER BY store_sequence"
        ).fetchall()
        assert [(row["capture_id"], row["store_sequence"]) for row in raw_rows] == [
            ("mixed-sqlite-1", 1),
            ("mixed-sqlite-3", 3),
        ]
        segment_rows = store.connection.execute(
            "SELECT first_store_sequence, last_store_sequence, event_count, status "
            "FROM raw_segment"
        ).fetchall()
        assert len(segment_rows) == 1
        assert segment_rows[0]["first_store_sequence"] == 2
        assert segment_rows[0]["last_store_sequence"] == 2
        assert segment_rows[0]["event_count"] == 1
        assert segment_rows[0]["status"] == "OPEN"
        assert backend._open
        backend.close_all()
        closed_rows = store.connection.execute(
            "SELECT status FROM raw_segment"
        ).fetchall()
        assert [row["status"] for row in closed_rows] == ["CLOSED"]
    finally:
        if writer.state == "RUNNING":
            await writer.stop()
        store.close()

