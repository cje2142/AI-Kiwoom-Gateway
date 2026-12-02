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
        with pytest.raises(StorageError, match="missing or not OPEN"):
            _progress(store, "absent")
        snapshot = metrics.snapshot()
        assert snapshot["sqlite"]["write_failure_count"] == 1
        assert snapshot["sqlite"]["last_error_code"] == "RawSegmentStateConflict"
    finally:
        store.close()
