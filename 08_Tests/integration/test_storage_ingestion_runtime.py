from __future__ import annotations

import asyncio
import sqlite3
from datetime import datetime, timezone

import pytest

from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.collectors.openapi_futures import OpenApiFuturesCollector
from ai_kiwoom_gateway.runtime.storage_ingestion import (
    StorageIngestionComponents,
    StorageIngestionConfig,
    StorageIngestionRuntime,
)


def _capture(session_id: str, capture_id: str) -> PendingRawCapture:
    now = datetime.now(timezone.utc)
    return PendingRawCapture(
        capture_id=capture_id,
        session_id=session_id,
        collector_id="composition-test",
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
        transport_status="SYNTHETIC",
        validation={},
        metadata={},
    )


def _config(tmp_path, *, session_id="composition-session"):
    return StorageIngestionConfig(
        database_path=tmp_path / "composition.sqlite3",
        schema_path="04_Core/storage/schema_v0.1.sql",
        realtime_root=tmp_path / "raw",
        session_id=session_id,
        gateway_version="0.1.0-test",
        config_hash="synthetic-config",
        host_instance_id="pytest",
        queue_maxsize=8,
        sequence_range_size=8,
    )


class _RestCollector:
    def __init__(self):
        self._storage_writer = object()


class _RealtimeCollector:
    def __init__(self):
        async def old_submit(_capture):
            raise AssertionError("old submitter must be replaced")
        self._storage_submitter = old_submit


@pytest.mark.asyncio
async def test_composition_root_injects_one_writer_and_persists_synthetic_raw(tmp_path):
    rest = _RestCollector()
    realtime = _RealtimeCollector()
    runtime = StorageIngestionRuntime(
        _config(tmp_path),
        components=StorageIngestionComponents(
            rest_collectors=(rest,),
            realtime_collectors=(realtime,),
        ),
    )

    assert runtime.state == "NEW"
    with pytest.raises(StorageError, match="not available"):
        _ = runtime.writer

    await runtime.start()
    try:
        assert runtime.state == "RUNNING"
        assert rest._storage_writer is runtime.writer
        assert realtime._storage_submitter == runtime.writer.submit
        assert runtime.writer._allocator._connection is runtime.store.connection

        ack = await runtime.submit(
            _capture("composition-session", "composition-raw-1")
        )
        assert ack.status == "PERSISTED"
        assert ack.store_sequence == 1

        rows = runtime.store.connection.execute(
            "SELECT capture_id, store_sequence FROM raw_capture"
        ).fetchall()
        assert [(row["capture_id"], row["store_sequence"]) for row in rows] == [
            ("composition-raw-1", 1)
        ]
    finally:
        await runtime.stop(notes="synthetic integration test")

    assert runtime.state == "CLOSED"


@pytest.mark.asyncio
async def test_composition_root_stop_is_idempotent_and_finalizes_session(tmp_path):
    runtime = StorageIngestionRuntime(_config(tmp_path))
    await runtime.start()
    await asyncio.gather(
        runtime.stop(notes="first caller"),
        runtime.stop(notes="concurrent caller"),
    )

    assert runtime.state == "CLOSED"
    with pytest.raises(StorageError, match="not available"):
        _ = runtime.store

    connection = sqlite3.connect(str(tmp_path / "composition.sqlite3"))
    try:
        row = connection.execute(
            "SELECT status, notes FROM capture_session WHERE session_id = ?",
            ("composition-session",),
        ).fetchone()
        assert row is not None
        assert row[0] == "CLOSED"
    finally:
        connection.close()


@pytest.mark.asyncio
async def test_invalid_collector_injection_point_fails_before_opening_database(tmp_path):
    class InvalidRealtimeCollector:
        pass

    opened = False

    def store_factory(path):
        nonlocal opened
        opened = True
        return None

    runtime = StorageIngestionRuntime(
        _config(tmp_path),
        components=StorageIngestionComponents(
            realtime_collectors=(InvalidRealtimeCollector(),)
        ),
        store_factory=store_factory,
    )

    with pytest.raises(TypeError, match="supported storage submitter binding"):
        await runtime.start()
    assert opened is False
    assert runtime.state == "FAILED"


@pytest.mark.asyncio
async def test_start_failure_finalizes_created_session_as_crashed(tmp_path):
    class FailingWriter:
        state = "NEW"

        async def start(self):
            raise RuntimeError("synthetic writer start failure")

        async def stop(self):
            self.state = "CLOSED"

    runtime = StorageIngestionRuntime(
        _config(tmp_path),
        writer_factory=lambda *args, **kwargs: FailingWriter(),
    )

    with pytest.raises(RuntimeError, match="synthetic writer start failure"):
        await runtime.start()

    assert runtime.state == "FAILED"
    # Startup cleanup closes the connection. Inspect with an independent,
    # isolated read-only connection to verify the recorded session status.
    connection = sqlite3.connect(str(tmp_path / "composition.sqlite3"))
    try:
        row = connection.execute(
            "SELECT status, notes FROM capture_session WHERE session_id = ?",
            ("composition-session",),
        ).fetchone()
        assert row is not None
        assert row[0] == "CRASHED"
        assert "RuntimeError" in row[1]
    finally:
        connection.close()


@pytest.mark.asyncio
async def test_openapi_futures_collector_receives_runtime_writer_and_rejecting_stop_binding(tmp_path):
    async def old_submit(_capture):
        raise AssertionError("constructor submitter must be replaced by Runtime")

    collector = OpenApiFuturesCollector(
        client=object(),
        storage_submitter=old_submit,
        session_id="openapi-runtime-binding",
    )
    runtime = StorageIngestionRuntime(
        _config(tmp_path, session_id="openapi-runtime-binding"),
        components=StorageIngestionComponents(realtime_collectors=(collector,)),
    )

    assert collector._submit is old_submit
    await runtime.start()
    assert runtime.state == "RUNNING"
    assert collector._submit == runtime.writer.submit
    assert collector._submit.__self__ is runtime.writer

    await runtime.stop(notes="OpenAPI submitter injection test")
    with pytest.raises(StorageError, match="stopping"):
        await collector._submit(_capture("openapi-runtime-binding", "after-stop"))
