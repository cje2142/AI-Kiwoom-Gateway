from __future__ import annotations

from datetime import datetime, timezone

import pytest

from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore


def _store(path):
    store = SQLiteStore.open(path)
    store.initialize_schema("04_Core/storage/schema_v0.1.sql")
    store.create_session(
        session_id="segment-session",
        gateway_version="0.1.0",
        config_hash="test",
        host_instance_id="test-host",
    )
    store.create_raw_segment(
        segment_id="segment-1",
        session_id="segment-session",
        source="KIWOOM",
        source_channel="WEBSOCKET",
        source_endpoint="0B",
        symbol="005930",
        file_path="raw/segment-1.ndjson",
        first_store_sequence=1,
        first_received_at=datetime(2026, 12, 2, tzinfo=timezone.utc),
    )
    return store


def _progress(store, segment_id="segment-1"):
    store.update_raw_segment_progress(
        segment_id=segment_id,
        last_store_sequence=1,
        last_received_at=datetime(2026, 12, 2, tzinfo=timezone.utc),
        event_count=1,
        file_size_bytes=128,
    )


def _close(store, segment_id="segment-1"):
    store.close_raw_segment(
        segment_id=segment_id,
        last_store_sequence=1,
        last_received_at=datetime(2026, 12, 2, tzinfo=timezone.utc),
        event_count=1,
        file_size_bytes=128,
        segment_sha256="a" * 64,
    )


def test_update_progress_rejects_missing_segment(tmp_path):
    store = _store(tmp_path / "missing.sqlite3")
    try:
        with pytest.raises(StorageError, match="missing or not OPEN"):
            _progress(store, "missing-segment")
        assert store.connection.execute(
            "SELECT COUNT(*) FROM raw_segment"
        ).fetchone()[0] == 1
    finally:
        store.close()


def test_update_progress_rejects_closed_segment(tmp_path):
    store = _store(tmp_path / "closed-progress.sqlite3")
    try:
        _close(store)
        with pytest.raises(StorageError, match="missing or not OPEN"):
            _progress(store)
        row = store.fetch_raw_segment("segment-1")
        assert row["status"] == "CLOSED"
        assert row["event_count"] == 1
    finally:
        store.close()


def test_close_segment_rejects_missing_segment(tmp_path):
    store = _store(tmp_path / "missing-close.sqlite3")
    try:
        with pytest.raises(StorageError, match="missing or not OPEN"):
            _close(store, "missing-segment")
        assert store.connection.execute(
            "SELECT COUNT(*) FROM raw_segment"
        ).fetchone()[0] == 1
    finally:
        store.close()


def test_close_segment_rejects_duplicate_close(tmp_path):
    store = _store(tmp_path / "duplicate-close.sqlite3")
    try:
        _close(store)
        with pytest.raises(StorageError, match="missing or not OPEN"):
            _close(store)
        row = store.fetch_raw_segment("segment-1")
        assert row["status"] == "CLOSED"
        assert row["segment_sha256"] == "a" * 64
    finally:
        store.close()


def test_segment_state_conflict_is_counted_as_storage_failure(tmp_path):
    from ai_kiwoom_gateway.observability.runtime_metrics import (
        RuntimeMetricsRecorder,
    )

    metrics = RuntimeMetricsRecorder()
    store = SQLiteStore.open(tmp_path / "metrics.sqlite3", metrics=metrics)
    try:
        store.initialize_schema("04_Core/storage/schema_v0.1.sql")
        store.create_session(
            session_id="segment-session",
            gateway_version="0.1.0",
            config_hash="test",
            host_instance_id="test-host",
        )
        with pytest.raises(StorageError, match="missing or not OPEN"):
            _progress(store, "absent")
        snapshot = metrics.snapshot()
        assert snapshot["sqlite"]["write_failure_count"] == 1
        assert snapshot["sqlite"]["last_error_code"] == "RawSegmentStateConflict"
    finally:
        store.close()



def test_progress_audit_is_committed_with_catalog_update(tmp_path):
    store = _store(tmp_path / "progress-audit.sqlite3")
    try:
        _progress_with_audit(store)
        row = store.connection.execute(
            "SELECT action, segment_id, capture_id, details_json FROM storage_audit"
        ).fetchone()
        assert row["action"] == "RAW_SEGMENT_PROGRESS"
        assert row["segment_id"] == "segment-1"
        assert row["capture_id"] == "capture-1"
        assert '"store_sequence": 1' in row["details_json"]
    finally:
        store.close()


def _progress_with_audit(store):
    store.update_raw_segment_progress(
        segment_id="segment-1",
        last_store_sequence=1,
        last_received_at=datetime(2026, 12, 2, tzinfo=timezone.utc),
        event_count=1,
        file_size_bytes=128,
        audit_details={
            "capture_id": "capture-1",
            "store_sequence": 1,
            "event_sha256": "b" * 64,
        },
    )


def test_close_audit_is_committed_with_catalog_transition(tmp_path):
    store = _store(tmp_path / "close-audit.sqlite3")
    try:
        store.close_raw_segment(
            segment_id="segment-1",
            last_store_sequence=1,
            last_received_at=datetime(2026, 12, 2, tzinfo=timezone.utc),
            event_count=1,
            file_size_bytes=128,
            segment_sha256="c" * 64,
            audit_details={
                "store_sequence": 1,
                "event_count": 1,
                "segment_sha256": "c" * 64,
            },
        )
        row = store.connection.execute(
            "SELECT action, segment_id, details_json FROM storage_audit"
        ).fetchone()
        assert row["action"] == "RAW_SEGMENT_CLOSED"
        assert row["segment_id"] == "segment-1"
        assert '"segment_sha256"' in row["details_json"]
        assert store.fetch_raw_segment("segment-1")["status"] == "CLOSED"
    finally:
        store.close()


def test_audit_insert_failure_rolls_back_catalog_transition(tmp_path, monkeypatch):
    store = _store(tmp_path / "audit-rollback.sqlite3")
    try:
        store.connection.execute(
            """CREATE TRIGGER reject_segment_audit
            BEFORE INSERT ON storage_audit
            BEGIN
                SELECT RAISE(ABORT, 'synthetic audit failure');
            END"""
        )
        store.connection.commit()
        with pytest.raises(StorageError, match="failed to update raw segment catalog"):
            _progress_with_audit(store)
        row = store.fetch_raw_segment("segment-1")
        assert row["event_count"] == 0
        assert row["last_store_sequence"] is None
        assert store.connection.execute(
            "SELECT COUNT(*) FROM storage_audit"
        ).fetchone()[0] == 0
    finally:
        store.close()
