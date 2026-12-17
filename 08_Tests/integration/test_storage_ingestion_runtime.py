from __future__ import annotations

import asyncio
import sqlite3
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import pytest

from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore
from ai_kiwoom_gateway.storage.models import SourceCursorMetadata
from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator
from ai_kiwoom_gateway.collectors.openapi_futures import OpenApiFuturesCollector
from ai_kiwoom_gateway.runtime.openapi_futures_config import (
    ExistingDatabaseOpenEvidence,
    OpenApiFuturesConfigSnapshot,
    StorageActivationEvidence,
    StorageEnvironment,
    authorize_existing_storage_open,
    authorize_storage_activation,
)
from ai_kiwoom_gateway.runtime.storage_path_policy import validate_storage_target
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


class _SyntheticStorageInspector:
    """Read-only path facts for an isolated pytest-owned disposable directory."""

    def is_directory(self, path: str) -> bool:
        return Path(path).is_dir()

    def exists(self, path: str) -> bool:
        return Path(path).exists()

    def is_reparse_point(self, path: str) -> bool:
        return False

    def volume_identity(self, path: str) -> str:
        return "pytest-disposable-volume"


def _authorized_openapi_store_factory(
    tmp_path, *, source_identity: str, collector_id: str, initial_sequence: int | None
):
    """Build the real policy/capability contract for this disposable DB only."""
    db_path = tmp_path / "storage_raw.sqlite3"
    target = validate_storage_target(
        environment="SYNTHETIC",
        approved_root=str(tmp_path),
        repository_root=str(Path(__file__).resolve().parents[2]),
        forbidden_database_paths=(),
        expected_volume_identity="pytest-disposable-volume",
        inspector=_SyntheticStorageInspector(),
    )
    schema_sha = "b3875222347ad71d43ffc62a5744a1719940655b"
    target_id = "pytest-disposable-target"
    capability_id = "pytest-disposable-store-factory"
    config = OpenApiFuturesConfigSnapshot(
        environment=StorageEnvironment.SYNTHETIC,
        storage_target=target,
        schema_path="04_Core/storage/schema_v0.2.sql",
        schema_version="0.2",
        schema_git_blob_sha=schema_sha,
        source_identity=source_identity,
        collector_id=collector_id,
        host_instance_id="pytest-disposable-host",
        release_evidence_id="pytest-disposable-release",
        storage_target_id=target_id,
        config_hash="pytest-disposable-config",
        execution_enabled=False,
        orders_authorized=False,
        market_capture_enabled=False,
        auto_start=False,
    )

    def store_factory(path):
        store = SQLiteStore.open(path)
        store.initialize_schema(config.schema_path, expected_version="0.2")
        if initial_sequence is not None and not target.database_exists:
            store.initialize_source_cursor_checkpoint(
                source_identity=source_identity,
                collector_id=collector_id,
                initial_sequence=initial_sequence,
            )
        return store

    if target.database_exists:
        evidence = ExistingDatabaseOpenEvidence(
            database_open_authorization_id="pytest-disposable-gate-a",
            storage_target_id=target_id,
            volume_identity=target.volume_identity,
            store_factory_capability_id=capability_id,
            database_sha256="0" * 64,
            schema_version="0.2",
            schema_git_blob_sha=schema_sha,
            integrity_evidence_id="pytest-disposable-integrity",
            backup_restore_evidence_id="pytest-disposable-backup-restore",
            acl_write_probe_evidence_id="pytest-disposable-acl-probe",
            service_identity=r"NT AUTHORITY\LOCAL SERVICE",
        )
        capability = authorize_existing_storage_open(
            config=config, evidence=evidence, store_factory=store_factory
        )
    else:
        evidence = StorageActivationEvidence(
            approval_id="pytest-disposable-activation",
            storage_target_id=target_id,
            volume_identity=target.volume_identity,
            db_creation_authorization_id="pytest-disposable-db-create",
            store_factory_capability_id=capability_id,
        )
        capability = authorize_storage_activation(
            config=config, evidence=evidence, store_factory=store_factory
        )
    return db_path, store_factory, capability, target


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
    async def old_submit(_capture, **_kwargs):
        raise AssertionError("constructor submitter must be replaced by Runtime")

    collector = OpenApiFuturesCollector(
        client=object(),
        storage_submitter=old_submit,
        session_id="openapi-runtime-binding",
    )
    source_identity = (
        "27ed88ff-089b-4a8a-bb0f-0d33c559bfcf/"
        "154686d6-8a46-4674-80ce-f670ee01cb85"
    )
    db_path, store_factory, capability, target = _authorized_openapi_store_factory(
        tmp_path, source_identity=source_identity,
        collector_id=collector.collector_id, initial_sequence=0,
    )
    runtime = StorageIngestionRuntime(
        StorageIngestionConfig(
            database_path=db_path,
            schema_path="04_Core/storage/schema_v0.2.sql",
            realtime_root=target.realtime_root,
            session_id="openapi-runtime-binding",
            gateway_version="0.2-test",
            config_hash="synthetic",
            host_instance_id="pytest",
            schema_version="0.2",
            openapi_source_identity=source_identity,
        ),
        components=StorageIngestionComponents(realtime_collectors=(collector,)),
        store_factory=store_factory,
    )
    runtime.bind_store_factory_capability(capability)

    assert collector._submit is old_submit
    await runtime.start()
    assert runtime.state == "RUNNING"
    assert collector._submit == runtime.writer.submit
    assert collector._submit.__self__ is runtime.writer
    assert collector.source_identity == source_identity
    assert collector.after_sequence == 0

    await runtime.stop(notes="OpenAPI submitter injection test")
    with pytest.raises(StorageError, match="stopping"):
        await collector._submit(_capture("openapi-runtime-binding", "after-stop"))



@pytest.mark.asyncio
async def test_runtime_v02_resolves_durable_cursor_before_runner_and_reuses_same_store(tmp_path):
    async def noop_submit(_capture, **_kwargs):
        raise AssertionError("polling is not expected in this composition test")

    collector = OpenApiFuturesCollector(
        client=object(), storage_submitter=noop_submit,
        session_id="new-capture-session",
    )
    source_identity = (
        "27ed88ff-089b-4a8a-bb0f-0d33c559bfcf/"
        "154686d6-8a46-4674-80ce-f670ee01cb85"
    )
    db_path, store_factory, capability, target = _authorized_openapi_store_factory(
        tmp_path, source_identity=source_identity,
        collector_id=collector.collector_id, initial_sequence=42,
    )
    runtime = StorageIngestionRuntime(
        StorageIngestionConfig(
            database_path=db_path,
            schema_path="04_Core/storage/schema_v0.2.sql",
            realtime_root=target.realtime_root,
            session_id="new-capture-session",
            gateway_version="0.2-test",
            config_hash="synthetic",
            host_instance_id="pytest",
            schema_version="0.2",
            openapi_source_identity=source_identity,
        ),
        components=StorageIngestionComponents(realtime_collectors=(collector,)),
        store_factory=store_factory,
    )
    runtime.bind_store_factory_capability(capability)

    await runtime.start()
    try:
        assert collector.source_identity == source_identity
        assert collector.after_sequence == 42
        assert collector.last_persisted_sequence == 42
        assert runtime.writer._store is runtime.store
        assert runtime.writer._allocator._connection is runtime.store.connection
    finally:
        await runtime.stop(notes="synthetic durable cursor injection test")

    # A new capture session reuses the source cursor. It is not keyed by session.
    collector2 = OpenApiFuturesCollector(
        client=object(), storage_submitter=noop_submit,
        session_id="next-capture-session",
    )
    _, store_factory2, capability2, target2 = _authorized_openapi_store_factory(
        tmp_path, source_identity=source_identity,
        collector_id=collector2.collector_id, initial_sequence=42,
    )
    runtime2 = StorageIngestionRuntime(
        StorageIngestionConfig(
            database_path=db_path,
            schema_path="04_Core/storage/schema_v0.2.sql",
            realtime_root=target2.realtime_root,
            session_id="next-capture-session",
            gateway_version="0.2-test",
            config_hash="synthetic",
            host_instance_id="pytest-2",
            schema_version="0.2",
            openapi_source_identity=source_identity,
        ),
        components=StorageIngestionComponents(realtime_collectors=(collector2,)),
        store_factory=store_factory2,
    )
    runtime2.bind_store_factory_capability(capability2)
    await runtime2.start()
    try:
        assert collector2.session_id == "next-capture-session"
        assert collector2.after_sequence == 42
    finally:
        await runtime2.stop(notes="synthetic new-session resume test")


@pytest.mark.asyncio
async def test_runtime_rejects_v01_for_openapi_and_missing_cursor(tmp_path):
    async def noop_submit(_capture, **_kwargs):
        return None
    collector = OpenApiFuturesCollector(
        client=object(), storage_submitter=noop_submit, session_id="blocked"
    )
    runtime = StorageIngestionRuntime(
        _config(tmp_path, session_id="blocked"),
        components=StorageIngestionComponents(realtime_collectors=(collector,)),
    )
    with pytest.raises(StorageError, match="requires Storage schema v0.2"):
        await runtime.start()

    collector2 = OpenApiFuturesCollector(
        client=object(), storage_submitter=noop_submit, session_id="missing"
    )
    source_identity = (
        "27ed88ff-089b-4a8a-bb0f-0d33c559bfcf/"
        "154686d6-8a46-4674-80ce-f670ee01cb85"
    )
    db_path, store_factory, capability, target = _authorized_openapi_store_factory(
        tmp_path, source_identity=source_identity,
        collector_id=collector2.collector_id, initial_sequence=None,
    )
    runtime2 = StorageIngestionRuntime(
        StorageIngestionConfig(
            database_path=db_path,
            schema_path="04_Core/storage/schema_v0.2.sql",
            realtime_root=target.realtime_root,
            session_id="missing",
            gateway_version="0.2-test",
            config_hash="synthetic",
            host_instance_id="pytest",
            schema_version="0.2",
            openapi_source_identity=source_identity,
        ),
        components=StorageIngestionComponents(realtime_collectors=(collector2,)),
        store_factory=store_factory,
    )
    runtime2.bind_store_factory_capability(capability)
    with pytest.raises(StorageError, match="checkpoint is missing"):
        await runtime2.start()



def test_schema_version_mismatch_fails_closed_without_mutating_v01(tmp_path):
    db_path = tmp_path / "schema-version.sqlite3"
    store = SQLiteStore.open(db_path)
    store.initialize_schema("04_Core/storage/schema_v0.1.sql", expected_version="0.1")
    store.close()
    reopened = SQLiteStore.open(db_path)
    with pytest.raises(StorageError, match="version mismatch"):
        reopened.initialize_schema("04_Core/storage/schema_v0.2.sql", expected_version="0.2")
    version = reopened.connection.execute(
        "SELECT value FROM schema_meta WHERE key='storage_schema_version'"
    ).fetchone()[0]
    checkpoint_table = reopened.connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='source_cursor_checkpoint'"
    ).fetchone()
    assert version == "0.1"
    assert checkpoint_table is None
    reopened.close()



@pytest.mark.asyncio
async def test_runtime_owns_injected_storage_resources_and_closes_owner_once(tmp_path):
    class ResourceOwner:
        def __init__(self, store, allocator):
            self.store = store
            self.allocator = allocator
            self.close_calls = 0

        def close(self):
            self.close_calls += 1
            self.store.close()

    db_path = tmp_path / "runtime-owned-apsw.sqlite3"
    store = SQLiteStore.open(db_path)
    store.initialize_schema("04_Core/storage/schema_v0.1.sql", expected_version="0.1")
    resources = ResourceOwner(
        store,
        StoreSequenceAllocator(store.connection, range_size=8),
    )
    factory_calls = 0

    def resources_factory():
        nonlocal factory_calls
        factory_calls += 1
        return resources

    runtime = StorageIngestionRuntime(
        _config(tmp_path, session_id="injected-resource-owner"),
        storage_resources_factory=resources_factory,
    )

    await runtime.start()
    try:
        assert factory_calls == 1
        assert runtime.store is resources.store
        assert runtime.writer._store is resources.store
        assert runtime.writer._allocator is resources.allocator
        assert runtime.writer._allocator._connection is runtime.store.connection
        ack = await runtime.submit(
            _capture("injected-resource-owner", "injected-resource-capture")
        )
        assert ack.status == "PERSISTED"
    finally:
        await runtime.stop(notes="injected resource owner test")

    assert resources.close_calls == 1
    assert runtime.state == "CLOSED"


@pytest.mark.asyncio
async def test_runtime_rejects_injected_resources_with_mismatched_allocator_connection(tmp_path):
    store = SQLiteStore.open(tmp_path / "runtime-resource-mismatch.sqlite3")
    other_store = SQLiteStore.open(tmp_path / "runtime-resource-other.sqlite3")
    store.initialize_schema("04_Core/storage/schema_v0.1.sql", expected_version="0.1")
    other_store.initialize_schema("04_Core/storage/schema_v0.1.sql", expected_version="0.1")

    class ResourceOwner:
        def __init__(self):
            self.store = store
            self.allocator = StoreSequenceAllocator(other_store.connection)
            self.close_calls = 0

        def close(self):
            self.close_calls += 1
            store.close()
            other_store.close()

    resources = ResourceOwner()
    runtime = StorageIngestionRuntime(
        _config(tmp_path, session_id="resource-mismatch"),
        storage_resources_factory=lambda: resources,
    )
    with pytest.raises(StorageError, match="must share one connection"):
        await runtime.start()

    assert resources.close_calls == 1
    assert runtime.state == "FAILED"


@pytest.mark.asyncio
async def test_runtime_writer_commits_openapi_raw_and_cursor_atomically(tmp_path):
    source_identity = (
        "27ed88ff-089b-4a8a-bb0f-0d33c559bfcf/"
        "154686d6-8a46-4674-80ce-f670ee01cb85"
    )
    session_id = "g4-runtime-writer-atomic-success"
    collector = OpenApiFuturesCollector(
        client=object(),
        storage_submitter=lambda *_args, **_kwargs: None,
        session_id=session_id,
    )
    db_path, store_factory, capability, target = _authorized_openapi_store_factory(
        tmp_path,
        source_identity=source_identity,
        collector_id=collector.collector_id,
        initial_sequence=0,
    )
    runtime = StorageIngestionRuntime(
        StorageIngestionConfig(
            database_path=db_path,
            schema_path="04_Core/storage/schema_v0.2.sql",
            realtime_root=target.realtime_root,
            session_id=session_id,
            gateway_version="0.2-test",
            config_hash="synthetic",
            host_instance_id="pytest",
            schema_version="0.2",
            openapi_source_identity=source_identity,
        ),
        components=StorageIngestionComponents(realtime_collectors=(collector,)),
        store_factory=store_factory,
    )
    runtime.bind_store_factory_capability(capability)

    await runtime.start()
    try:
        assert runtime.store.load_source_cursor_checkpoint(
            source_identity=source_identity, collector_id=collector.collector_id
        ) == 0
        capture = _capture(session_id, "g4-runtime-writer-success")
        capture = replace(
            capture,
            collector_id=collector.collector_id,
            source_channel="KIWOOM_OPENAPI_PLUS",
            source_endpoint="openapi_plus.futures.trades",
            transport="OCX_REALTIME",
            capture_type="RAW_REALTIME_EVENT",
            collector_sequence=1,
        )
        ack = await runtime.writer.submit(
            capture,
            source_cursor=SourceCursorMetadata(
                source_identity=source_identity,
                expected_previous_sequence=0,
                adapter_sequence=1,
            ),
        )
        assert ack.status == "PERSISTED"
        assert runtime.store.fetch_raw_capture(capture.capture_id) is not None
        assert runtime.store.load_source_cursor_checkpoint(
            source_identity=source_identity, collector_id=collector.collector_id
        ) == 1
    finally:
        await runtime.stop(notes="G4 Runtime Writer atomic success test")

    # Independent post-close read-back from this test's disposable DB.
    connection = sqlite3.connect(str(db_path))
    try:
        raw_count = connection.execute(
            "SELECT COUNT(*) FROM raw_capture WHERE capture_id=?",
            ("g4-runtime-writer-success",),
        ).fetchone()[0]
        cursor = connection.execute(
            """SELECT last_adapter_sequence FROM source_cursor_checkpoint
               WHERE source_identity=? AND collector_id=?""",
            (source_identity, collector.collector_id),
        ).fetchone()
        assert raw_count == 1
        assert cursor is not None and cursor[0] == 1
    finally:
        connection.close()


@pytest.mark.asyncio
async def test_runtime_writer_rolls_back_raw_when_cursor_transaction_fails_after_insert(
    tmp_path, monkeypatch
):
    source_identity = (
        "27ed88ff-089b-4a8a-bb0f-0d33c559bfcf/"
        "154686d6-8a46-4674-80ce-f670ee01cb85"
    )
    session_id = "g4-runtime-writer-atomic-rollback"
    collector = OpenApiFuturesCollector(
        client=object(),
        storage_submitter=lambda *_args, **_kwargs: None,
        session_id=session_id,
    )
    db_path, store_factory, capability, target = _authorized_openapi_store_factory(
        tmp_path,
        source_identity=source_identity,
        collector_id=collector.collector_id,
        initial_sequence=0,
    )
    runtime = StorageIngestionRuntime(
        StorageIngestionConfig(
            database_path=db_path,
            schema_path="04_Core/storage/schema_v0.2.sql",
            realtime_root=target.realtime_root,
            session_id=session_id,
            gateway_version="0.2-test",
            config_hash="synthetic",
            host_instance_id="pytest",
            schema_version="0.2",
            openapi_source_identity=source_identity,
        ),
        components=StorageIngestionComponents(realtime_collectors=(collector,)),
        store_factory=store_factory,
    )
    runtime.bind_store_factory_capability(capability)

    await runtime.start()
    try:
        assert runtime.store.load_source_cursor_checkpoint(
            source_identity=source_identity, collector_id=collector.collector_id
        ) == 0
        original_insert = runtime.store._insert_raw_capture_row

        def insert_then_inject_failure(capture, *, store_sequence):
            original_insert(capture, store_sequence=store_sequence)
            raise RuntimeError("injected failure after Raw insert before Cursor update")

        monkeypatch.setattr(
            runtime.store, "_insert_raw_capture_row", insert_then_inject_failure
        )
        capture = _capture(session_id, "g4-runtime-writer-rollback")
        capture = __import__("dataclasses").replace(
            capture,
            collector_id=collector.collector_id,
            source_channel="KIWOOM_OPENAPI_PLUS",
            source_endpoint="openapi_plus.futures.trades",
            transport="OCX_REALTIME",
            capture_type="RAW_REALTIME_EVENT",
            collector_sequence=1,
        )
        ack = await runtime.writer.submit(
            capture,
            source_cursor=SourceCursorMetadata(
                source_identity=source_identity,
                expected_previous_sequence=0,
                adapter_sequence=1,
            ),
        )
        assert ack.status == "COLLECTED_NOT_PERSISTED"
        assert ack.error_code == "StorageError"
        assert runtime.store.fetch_raw_capture(capture.capture_id) is None
        assert runtime.store.load_source_cursor_checkpoint(
            source_identity=source_identity, collector_id=collector.collector_id
        ) == 0
    finally:
        await runtime.stop(notes="G4 Runtime Writer injected rollback test")

    # Independent post-close read-back proves neither half became visible.
    connection = sqlite3.connect(str(db_path))
    try:
        raw_count = connection.execute(
            "SELECT COUNT(*) FROM raw_capture WHERE capture_id=?",
            ("g4-runtime-writer-rollback",),
        ).fetchone()[0]
        cursor = connection.execute(
            """SELECT last_adapter_sequence FROM source_cursor_checkpoint
               WHERE source_identity=? AND collector_id=?""",
            (source_identity, collector.collector_id),
        ).fetchone()
        assert raw_count == 0
        assert cursor is not None and cursor[0] == 0
    finally:
        connection.close()
