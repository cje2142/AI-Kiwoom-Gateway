from __future__ import annotations

import asyncio
import hashlib
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import apsw
import pytest

from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.errors import DatabaseOperationError, StorageError
from ai_kiwoom_gateway.storage.apsw_adapter import APSWConnectionAdapter, DatabaseError
from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore


SCHEMA_V02 = Path("04_Core/storage/schema_v0.2.sql")


def _capture(capture_id: str, *, collector_sequence: int = 1) -> PendingRawCapture:
    payload = b"\x00\x01\xffintegration-store-payload"
    now = datetime.now(timezone.utc)
    return PendingRawCapture(
        capture_id=capture_id,
        session_id="apsw-session",
        collector_id="apsw-collector",
        collector_sequence=collector_sequence,
        source="SYNTHETIC",
        source_channel="KIWOOM_OPENAPI_PLUS",
        source_endpoint="synthetic://apsw-store-integration",
        transport="SYNTHETIC",
        capture_type="RAW_REALTIME_EVENT",
        asset_class="EQUITY",
        market="KOSPI",
        symbol="005930",
        request_id=None,
        subscription_id="apsw-subscription",
        source_time_raw=None,
        source_time=None,
        source_time_quality="UNAVAILABLE",
        received_at=now,
        capture_completed_at=now,
        capture_fidelity="STRUCTURED_NATIVE",
        request_context={"integration": True},
        payload_encoding="JSON",
        payload_raw=payload,
        payload_sha256=hashlib.sha256(payload).hexdigest(),
        payload_size_bytes=len(payload),
        transport_status="SYNTHETIC_OK",
        validation={"synthetic": True},
        metadata={"test_only": True},
    )


def _adapter_store(tmp_path):
    adapter = APSWConnectionAdapter.open_synthetic(str(tmp_path / "store-allocator-integration.db"))
    store = SQLiteStore(adapter)  # type: ignore[arg-type]
    return adapter, store


def test_actual_store_schema_session_raw_blob_and_allocator_share_one_apsw_connection(tmp_path):
    adapter, store = _adapter_store(tmp_path)
    allocator = StoreSequenceAllocator(adapter, range_size=2)
    try:
        assert store.connection is adapter
        assert allocator._connection is adapter
        assert store.connection is allocator._connection

        store.initialize_schema(SCHEMA_V02, expected_version="0.2")
        version = adapter.execute(
            "SELECT value FROM schema_meta WHERE key='storage_schema_version'"
        ).fetchone()
        assert version is not None and version[0] == "0.2"

        store.create_session(
            session_id="apsw-session",
            gateway_version="integration-test",
            gateway_commit="synthetic",
            config_hash="synthetic",
            host_instance_id="synthetic-host",
        )

        capture = _capture("apsw-raw-1")
        sequence = asyncio.run(allocator.next_sequence())
        assert sequence == 1
        store.insert_raw_capture(capture, store_sequence=sequence)

        stored = store.fetch_raw_capture("apsw-raw-1")
        assert stored is not None
        assert stored["capture_id"] == "apsw-raw-1"
        assert bytes(stored["payload_raw"]) == capture.payload_raw
        assert hashlib.sha256(bytes(stored["payload_raw"])).hexdigest() == capture.payload_sha256

        # A second range request must continue through the same injected adapter.
        assert asyncio.run(allocator.next_sequence()) == 2
        assert adapter.raw_connection_identity == id(adapter._raw)
        assert not adapter.in_transaction
    finally:
        store.close()


def test_actual_store_source_cursor_cas_success_conflict_and_post_insert_rollback(tmp_path):
    adapter, store = _adapter_store(tmp_path)
    try:
        store.initialize_schema(SCHEMA_V02, expected_version="0.2")
        store.create_session(
            session_id="apsw-session",
            gateway_version="integration-test",
            gateway_commit="synthetic",
            config_hash="synthetic",
            host_instance_id="synthetic-host",
        )
        store.initialize_source_cursor_checkpoint(
            source_identity="synthetic-provider",
            collector_id="apsw-collector",
            initial_sequence=0,
        )

        capture = _capture("apsw-cursor-success", collector_sequence=1)
        store.persist_raw_capture_with_source_cursor(
            capture,
            store_sequence=1,
            source_identity="synthetic-provider",
            expected_previous_sequence=0,
            adapter_sequence=1,
        )
        assert store.load_source_cursor_checkpoint(
            source_identity="synthetic-provider",
            collector_id="apsw-collector",
        ) == 1
        assert store.fetch_raw_capture("apsw-cursor-success") is not None

        stale = _capture("apsw-cursor-stale", collector_sequence=1)
        with pytest.raises(StorageError, match="compare-and-set conflict"):
            store.persist_raw_capture_with_source_cursor(
                stale,
                store_sequence=2,
                source_identity="synthetic-provider",
                expected_previous_sequence=0,
                adapter_sequence=1,
            )
        assert store.fetch_raw_capture("apsw-cursor-stale") is None
        assert store.load_source_cursor_checkpoint(
            source_identity="synthetic-provider",
            collector_id="apsw-collector",
        ) == 1

        # A real duplicate Raw key forces an APSW constraint error after BEGIN.
        # Production Store must translate it into StorageError and roll back.
        duplicate = _capture("apsw-cursor-success", collector_sequence=2)
        with pytest.raises(StorageError, match="failed to atomically persist"):
            store.persist_raw_capture_with_source_cursor(
                duplicate,
                store_sequence=3,
                source_identity="synthetic-provider",
                expected_previous_sequence=1,
                adapter_sequence=2,
            )
        assert store.load_source_cursor_checkpoint(
            source_identity="synthetic-provider",
            collector_id="apsw-collector",
        ) == 1
        assert not adapter.in_transaction
    finally:
        store.close()


def test_allocator_catches_project_database_error_and_rolls_back(tmp_path):
    adapter = APSWConnectionAdapter.open_synthetic(str(tmp_path / "allocator-failure.db"))
    try:
        adapter.execute(
            "CREATE TABLE sequence_allocator(name TEXT PRIMARY KEY, next_value INTEGER NOT NULL)"
        )
        adapter.execute(
            "INSERT INTO sequence_allocator(name,next_value) VALUES (?,?)",
            ("store_sequence", 7),
        )

        class FailingAdapter:
            def __init__(self, inner):
                self.inner = inner
                self._failed = False

            def cursor(self):
                cursor = self.inner.cursor()
                original_execute = cursor.execute

                class OnceFailingCursor:
                    def execute(self, sql, bindings=()):
                        if not self_failed[0] and sql.startswith("UPDATE sequence_allocator"):
                            self_failed[0] = True
                            raise DatabaseError("synthetic allocator write failure")
                        return original_execute(sql, bindings)

                return OnceFailingCursor()

            def rollback(self):
                return self.inner.rollback()

            def commit(self):
                return self.inner.commit()

        self_failed = [False]
        allocator = StoreSequenceAllocator(FailingAdapter(adapter), range_size=2)  # type: ignore[arg-type]
        with pytest.raises(StorageError, match="failed to reserve store_sequence range") as caught:
            asyncio.run(allocator.next_sequence())
        assert isinstance(caught.value.__cause__, DatabaseError)
        assert not adapter.in_transaction
        assert adapter.execute(
            "SELECT next_value FROM sequence_allocator WHERE name=?",
            ("store_sequence",),
        ).fetchone()[0] == 7
    finally:
        adapter.close()
