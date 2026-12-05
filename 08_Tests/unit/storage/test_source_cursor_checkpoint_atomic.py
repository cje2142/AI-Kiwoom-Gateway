from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

import pytest

from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore


def _capture(sequence: int = 1) -> PendingRawCapture:
    payload = b"{}"
    return PendingRawCapture(
        capture_id=f"capture-{sequence}",
        session_id="session-a",
        collector_id="futures",
        collector_sequence=sequence,
        source="KIWOOM",
        source_channel="KIWOOM_OPENAPI_PLUS",
        source_endpoint="openapi_plus.futures.trades",
        transport="OCX_REALTIME",
        capture_type="RAW_REALTIME_EVENT",
        asset_class="KOSPI200_FUTURES",
        market="KRX",
        symbol="A016C000",
        request_id=None,
        subscription_id="sub",
        source_time_raw=None,
        source_time=None,
        source_time_quality="MISSING",
        received_at=datetime.now(timezone.utc),
        capture_completed_at=None,
        capture_fidelity="STRUCTURED_NATIVE",
        request_context={},
        payload_encoding="JSON",
        payload_raw=payload,
        payload_sha256="44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a",
        payload_size_bytes=len(payload),
        transport_status="LOCALHOST_BRIDGE",
    )


def _store(tmp_path):
    conn = sqlite3.connect(tmp_path / "cursor.sqlite3")
    conn.row_factory = sqlite3.Row
    store = SQLiteStore(conn)
    store.initialize_schema(
        "04_Core/storage/schema_v0.2.sql", expected_version="0.2"
    )
    store.create_session(session_id="session-a", gateway_version="test",
                         config_hash="test", host_instance_id="test")
    store.initialize_source_cursor_checkpoint(
        source_identity="adapter-A", collector_id="futures", initial_sequence=0
    )
    return store


def test_raw_and_cursor_commit_together(tmp_path):
    store = _store(tmp_path)
    capture = _capture()
    store.persist_raw_capture_with_source_cursor(
        capture, store_sequence=1, source_identity="adapter-A",
        expected_previous_sequence=0, adapter_sequence=1,
    )
    assert store.fetch_raw_capture(capture.capture_id) is not None
    assert store.load_source_cursor_checkpoint(
        source_identity="adapter-A", collector_id="futures"
    ) == 1
    store.close()


def test_cas_conflict_rolls_back_raw_insert(tmp_path):
    store = _store(tmp_path)
    capture = _capture(sequence=2)
    with pytest.raises(StorageError, match="compare-and-set"):
        store.persist_raw_capture_with_source_cursor(
            capture, store_sequence=1, source_identity="adapter-A",
            expected_previous_sequence=1, adapter_sequence=2,
        )
    assert store.fetch_raw_capture(capture.capture_id) is None
    assert store.load_source_cursor_checkpoint(
        source_identity="adapter-A", collector_id="futures"
    ) == 0
    store.close()


def test_checkpoint_identity_partitions_by_source_and_collector(tmp_path):
    store = _store(tmp_path)
    store.initialize_source_cursor_checkpoint(
        source_identity="adapter-B", collector_id="futures", initial_sequence=5
    )
    store.initialize_source_cursor_checkpoint(
        source_identity="adapter-A", collector_id="another", initial_sequence=9
    )
    assert store.load_source_cursor_checkpoint(
        source_identity="adapter-B", collector_id="futures"
    ) == 5
    assert store.load_source_cursor_checkpoint(
        source_identity="adapter-A", collector_id="another"
    ) == 9
    store.close()


def test_missing_checkpoint_fails_closed(tmp_path):
    store = _store(tmp_path)
    with pytest.raises(StorageError, match="missing"):
        store.persist_raw_capture_with_source_cursor(
            _capture(), store_sequence=1, source_identity="unregistered",
            expected_previous_sequence=0, adapter_sequence=1,
        )
    assert store.fetch_raw_capture("capture-1") is None
    store.close()

def test_bootstrap_is_idempotent_only_for_the_same_initial_sequence(tmp_path):
    store = _store(tmp_path)
    store.initialize_source_cursor_checkpoint(
        source_identity="adapter-A", collector_id="futures", initial_sequence=0
    )
    assert store.load_source_cursor_checkpoint(
        source_identity="adapter-A", collector_id="futures"
    ) == 0

    with pytest.raises(StorageError, match="bootstrap conflict"):
        store.initialize_source_cursor_checkpoint(
            source_identity="adapter-A", collector_id="futures", initial_sequence=7
        )
    assert store.load_source_cursor_checkpoint(
        source_identity="adapter-A", collector_id="futures"
    ) == 0
    store.close()


def test_bootstrap_rejects_empty_collector_identity(tmp_path):
    store = _store(tmp_path)
    with pytest.raises(ValueError, match="collector_id"):
        store.initialize_source_cursor_checkpoint(
            source_identity="adapter-A", collector_id=" ", initial_sequence=0
        )
    store.close()
