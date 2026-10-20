from __future__ import annotations

import pytest

from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore


def _store(path):
    store = SQLiteStore.open(path)
    store.initialize_schema("04_Core/storage/schema_v0.1.sql")
    store.create_session(
        session_id="test-session",
        gateway_version="0.1.0",
        gateway_commit=None,
        config_hash="test",
        host_instance_id="test-host",
    )
    return store


def test_finish_session_marks_auth_failure_crashed(tmp_path) -> None:
    store = _store(tmp_path / "capture.sqlite3")
    try:
        store.finish_session(
            session_id="test-session",
            status="CRASHED",
            notes="AuthError: capture failed before successful completion",
        )
        row = store.connection.execute(
            "SELECT ended_at, status, notes FROM capture_session WHERE session_id = ?",
            ("test-session",),
        ).fetchone()
        assert row["ended_at"] is not None
        assert row["status"] == "CRASHED"
        assert "AuthError" in row["notes"]
    finally:
        store.close()


def test_finish_session_closes_successful_run(tmp_path) -> None:
    store = _store(tmp_path / "capture.sqlite3")
    try:
        store.finish_session(
            session_id="test-session",
            status="CLOSED",
            notes="capture completed successfully",
        )
        row = store.connection.execute(
            "SELECT ended_at, status, notes FROM capture_session WHERE session_id = ?",
            ("test-session",),
        ).fetchone()
        assert row["ended_at"] is not None
        assert row["status"] == "CLOSED"
        assert row["notes"] == "capture completed successfully"
    finally:
        store.close()


def test_finish_session_rejects_invalid_status(tmp_path) -> None:
    store = _store(tmp_path / "capture.sqlite3")
    try:
        with pytest.raises(ValueError, match="CLOSED or CRASHED"):
            store.finish_session(
                session_id="test-session",
                status="RUNNING",
            )
        row = store.connection.execute(
            "SELECT status, ended_at FROM capture_session WHERE session_id = ?",
            ("test-session",),
        ).fetchone()
        assert row["status"] == "RUNNING"
        assert row["ended_at"] is None
    finally:
        store.close()


def test_finish_session_cannot_finalize_twice(tmp_path) -> None:
    store = _store(tmp_path / "capture.sqlite3")
    try:
        store.finish_session(
            session_id="test-session",
            status="CRASHED",
            notes="test failure",
        )
        from ai_kiwoom_gateway.errors import StorageError

        with pytest.raises(StorageError, match="missing or already finalized"):
            store.finish_session(
                session_id="test-session",
                status="CLOSED",
                notes="should not overwrite failure",
            )
    finally:
        store.close()
