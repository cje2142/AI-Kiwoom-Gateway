from __future__ import annotations

import asyncio
import sqlite3
from datetime import datetime, timezone

import pytest

from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.capture.realtime_raw_builder import RealtimeRawCaptureBuilder
from ai_kiwoom_gateway.collectors.realtime.endpoint_registry import get_realtime_endpoint
from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.runtime.storage_ingestion import (
    StorageIngestionConfig,
    StorageIngestionRuntime,
)


def _config(tmp_path, *, session_id: str, queue_maxsize: int = 4):
    return StorageIngestionConfig(
        database_path=tmp_path / "p5.sqlite3",
        schema_path="04_Core/storage/schema_v0.1.sql",
        realtime_root=tmp_path / "raw",
        session_id=session_id,
        gateway_version="0.1.0-p5",
        config_hash="synthetic-p5",
        host_instance_id="pytest-p5",
        queue_maxsize=queue_maxsize,
        sequence_range_size=4,
    )


def _rest_capture(session_id: str, capture_id: str) -> PendingRawCapture:
    now = datetime.now(timezone.utc)
    return PendingRawCapture(
        capture_id=capture_id,
        session_id=session_id,
        collector_id="p5-rest",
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
        payload_raw=b'{"kind":"rest"}',
        payload_sha256="1" * 64,
        payload_size_bytes=len(b'{"kind":"rest"}'),
        transport_status="SYNTHETIC",
        validation={},
        metadata={},
    )


def _realtime_capture(session_id: str, seq: int):
    return RealtimeRawCaptureBuilder().build_real_entry_capture(
        session_id=session_id,
        collector_id="p5-realtime",
        collector_sequence=seq,
        subscription_id="p5-sub",
        endpoint=get_realtime_endpoint("0B"),
        entry={
            "type": "0B",
            "name": "주식체결",
            "item": "005930",
            "values": {"20": f"1000{seq}", "15": "+1"},
        },
        received_at=datetime(2026, 12, 3, 1, 0, seq, tzinfo=timezone.utc),
    )


@pytest.mark.asyncio
async def test_p5_mixed_rest_realtime_uses_one_global_sequence_and_correct_backends(tmp_path):
    runtime = StorageIngestionRuntime(_config(tmp_path, session_id="p5-mixed"))
    await runtime.start()
    try:
        a1 = await runtime.submit(_rest_capture("p5-mixed", "p5-rest-1"))
        a2 = await runtime.submit(_realtime_capture("p5-mixed", 1))
        a3 = await runtime.submit(_rest_capture("p5-mixed", "p5-rest-2"))
        assert [a1.store_sequence, a2.store_sequence, a3.store_sequence] == [1, 2, 3]
        assert [a1.status, a2.status, a3.status] == [
            "PERSISTED", "PERSISTED", "PERSISTED"
        ]
        assert a1.storage_location == "SQLITE:raw_capture"
        assert a2.storage_location.startswith("NDJSON:")
        assert a3.storage_location == "SQLITE:raw_capture"

        rows = runtime.store.connection.execute(
            "SELECT capture_id, store_sequence FROM raw_capture ORDER BY store_sequence"
        ).fetchall()
        assert [(r["capture_id"], r["store_sequence"]) for r in rows] == [
            ("p5-rest-1", 1),
            ("p5-rest-2", 3),
        ]
        segments = runtime.store.list_raw_segments("p5-mixed")
        assert len(segments) == 1
        assert segments[0]["first_store_sequence"] == 2
        assert segments[0]["last_store_sequence"] == 2
    finally:
        await runtime.stop(notes="P5 mixed synthetic acceptance")


@pytest.mark.asyncio
async def test_p5_queue_saturation_rejects_without_sequence_allocation(tmp_path):
    runtime = StorageIngestionRuntime(
        _config(tmp_path, session_id="p5-queue-full", queue_maxsize=1)
    )
    await runtime.start()
    writer = runtime.writer
    allocator = writer._allocator
    original_next = allocator.next_sequence
    entered = asyncio.Event()
    release = asyncio.Event()
    calls = 0

    async def blocked_next():
        nonlocal calls
        calls += 1
        entered.set()
        await release.wait()
        return await original_next()

    allocator.next_sequence = blocked_next
    try:
        first = asyncio.create_task(
            runtime.submit(_rest_capture("p5-queue-full", "p5-q-1"))
        )
        await asyncio.wait_for(entered.wait(), timeout=1)
        second = asyncio.create_task(
            runtime.submit(_rest_capture("p5-queue-full", "p5-q-2"))
        )
        for _ in range(100):
            if writer.queue_size == 1:
                break
            await asyncio.sleep(0)
        assert writer.queue_size == 1

        third = await runtime.submit(
            _rest_capture("p5-queue-full", "p5-q-rejected")
        )
        assert third.status == "COLLECTED_NOT_PERSISTED"
        assert third.error_code == "StorageQueueFull"
        assert third.store_sequence is None
        assert calls == 1

        release.set()
        first_ack, second_ack = await asyncio.gather(first, second)
        assert first_ack.store_sequence == 1
        assert second_ack.store_sequence == 2
        assert calls == 2
    finally:
        release.set()
        allocator.next_sequence = original_next
        await runtime.stop(notes="P5 queue saturation acceptance")


@pytest.mark.asyncio
async def test_p5_sequence_reservation_gap_is_never_reused_after_restart(tmp_path):
    cfg1 = _config(tmp_path, session_id="p5-restart-1")
    first = StorageIngestionRuntime(cfg1)
    await first.start()
    ack1 = await first.submit(_rest_capture("p5-restart-1", "p5-before-restart"))
    assert ack1.store_sequence == 1
    await first.stop(notes="first synthetic session")

    second = StorageIngestionRuntime(
        _config(tmp_path, session_id="p5-restart-2")
    )
    await second.start()
    try:
        ack2 = await second.submit(_rest_capture("p5-restart-2", "p5-after-restart"))
        # A reserved range of four was persisted before the first runtime closed.
        # Unused values 2..4 are intentionally skipped after process restart.
        assert ack2.store_sequence == 5
        assert ack2.store_sequence > ack1.store_sequence
    finally:
        await second.stop(notes="second synthetic session")


@pytest.mark.asyncio
async def test_p5_worker_fatal_failure_settles_current_and_queued_requests(tmp_path):
    runtime = StorageIngestionRuntime(_config(tmp_path, session_id="p5-fatal"))
    await runtime.start()
    writer = runtime.writer
    entered = asyncio.Event()
    release = asyncio.Event()
    original_persist = writer._persist_request
    calls = 0

    async def fatal_after_gate(request):
        nonlocal calls
        calls += 1
        entered.set()
        await release.wait()
        raise RuntimeError("synthetic fatal writer failure")

    writer._persist_request = fatal_after_gate
    first = asyncio.create_task(
        runtime.submit(_rest_capture("p5-fatal", "p5-fatal-current"))
    )
    await asyncio.wait_for(entered.wait(), timeout=1)
    second = asyncio.create_task(
        runtime.submit(_rest_capture("p5-fatal", "p5-fatal-queued"))
    )
    for _ in range(100):
        if writer.queue_size == 1:
            break
        await asyncio.sleep(0)
    assert writer.queue_size == 1

    release.set()
    first_ack, second_ack = await asyncio.gather(first, second)
    assert first_ack.status == "COLLECTED_NOT_PERSISTED"
    assert second_ack.status == "COLLECTED_NOT_PERSISTED"
    assert first_ack.error_code == "StorageWriterWorkerFailed"
    assert second_ack.error_code == "StorageWriterWorkerFailed"
    assert writer.state == "FAILED"
    assert writer.queue_size == 0
    await asyncio.wait_for(writer._queue.join(), timeout=1)

    writer._persist_request = original_persist
    # Runtime shutdown must report the failed worker; no realtime segment was
    # created in this REST-only test, and the session is finalized as CRASHED.
    with pytest.raises(StorageError, match="shutdown failed"):
        await runtime.stop(notes="synthetic fatal writer acceptance")
    assert runtime.state == "FAILED"
    connection = sqlite3.connect(str(tmp_path / "p5.sqlite3"))
    try:
        row = connection.execute(
            "SELECT status FROM capture_session WHERE session_id = ?",
            ("p5-fatal",),
        ).fetchone()
        assert row == ("CRASHED",)
    finally:
        connection.close()


@pytest.mark.asyncio
async def test_p5_realtime_catalog_close_failure_propagates_and_session_is_crashed(
    tmp_path, monkeypatch
):
    runtime = StorageIngestionRuntime(_config(tmp_path, session_id="p5-close-failure"))
    await runtime.start()
    ack = await runtime.submit(_realtime_capture("p5-close-failure", 1))
    assert ack.status == "PERSISTED"

    backend = runtime._realtime_backend
    assert backend is not None

    def fail_close_all():
        raise RuntimeError("synthetic realtime close failure")

    monkeypatch.setattr(backend, "close_all", fail_close_all)
    with pytest.raises(StorageError, match="shutdown failed"):
        await runtime.stop(notes="synthetic close failure")
    assert runtime.state == "FAILED"

    connection = sqlite3.connect(str(tmp_path / "p5.sqlite3"))
    try:
        row = connection.execute(
            "SELECT status FROM capture_session WHERE session_id = ?",
            ("p5-close-failure",),
        ).fetchone()
        assert row == ("CRASHED",)
        segment = connection.execute(
            "SELECT status FROM raw_segment WHERE session_id = ?",
            ("p5-close-failure",),
        ).fetchone()
        assert segment == ("OPEN",)
    finally:
        connection.close()
