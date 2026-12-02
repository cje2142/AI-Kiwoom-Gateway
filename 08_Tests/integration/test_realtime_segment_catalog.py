from datetime import datetime, timezone

import pytest

from ai_kiwoom_gateway.capture.realtime_raw_builder import RealtimeRawCaptureBuilder
from ai_kiwoom_gateway.collectors.realtime.endpoint_registry import get_realtime_endpoint
from ai_kiwoom_gateway.storage.realtime_catalog_writer import RealtimeSegmentStorageWriter
from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore


def _capture(session_id: str, seq: int):
    return RealtimeRawCaptureBuilder().build_real_entry_capture(
        session_id=session_id,
        collector_id="rt",
        collector_sequence=seq,
        subscription_id="sub",
        endpoint=get_realtime_endpoint("0B"),
        entry={
            "type": "0B",
            "name": "주식체결",
            "item": "005930",
            "values": {"20": f"10000{seq}", "15": f"+{seq}"},
        },
        received_at=datetime(2026, 9, 24, 1, 0, seq, tzinfo=timezone.utc),
    )


@pytest.mark.asyncio
async def test_catalog_writer_rotates_and_closes_segments(tmp_path) -> None:
    store = SQLiteStore.open(tmp_path / "gateway.sqlite3")
    store.initialize_schema("04_Core/storage/schema_v0.1.sql")
    store.create_session(
        session_id="s",
        gateway_version="0.1.0",
        config_hash="cfg",
        host_instance_id="test",
    )
    allocator = StoreSequenceAllocator(store.connection, range_size=10)
    writer = RealtimeSegmentStorageWriter(
        store=store,
        allocator=allocator,
        root=tmp_path / "raw",
        max_events=2,
    )

    a1 = await writer.submit(_capture("s", 1))
    a2 = await writer.submit(_capture("s", 2))
    a3 = await writer.submit(_capture("s", 3))
    writer.close_all()

    assert [a1.store_sequence, a2.store_sequence, a3.store_sequence] == [1, 2, 3]

    rows = store.connection.execute(
        "SELECT * FROM raw_segment ORDER BY first_store_sequence"
    ).fetchall()
    assert len(rows) == 2
    assert rows[0]["event_count"] == 2
    assert rows[0]["status"] == "CLOSED"
    assert rows[0]["segment_sha256"]
    assert rows[1]["event_count"] == 1
    assert rows[1]["status"] == "CLOSED"
    store.close()


@pytest.mark.asyncio
async def test_segment_partition_uses_explicit_seoul_trading_date(tmp_path) -> None:
    store = SQLiteStore.open(tmp_path / "gateway.sqlite3")
    store.initialize_schema("04_Core/storage/schema_v0.1.sql")
    store.create_session(
        session_id="s2",
        gateway_version="0.1.0",
        config_hash="cfg",
        host_instance_id="test",
    )
    writer = RealtimeSegmentStorageWriter(
        store=store,
        allocator=StoreSequenceAllocator(store.connection, range_size=10),
        root=tmp_path / "raw",
        max_events=1,
    )
    capture = RealtimeRawCaptureBuilder().build_real_entry_capture(
        session_id="s2",
        collector_id="rt",
        collector_sequence=1,
        subscription_id="sub",
        endpoint=get_realtime_endpoint("0B"),
        entry={
            "type": "0B",
            "item": "005930",
            "values": {"20": "003001", "15": "+1"},
        },
        received_at=datetime(2026, 9, 23, 15, 30, 1, tzinfo=timezone.utc),
    )
    await writer.submit(capture)
    writer.close_all()
    row = store.list_raw_segments("s2")[0]
    assert "20260924" in row["file_path"].replace("\\", "/")
    store.close()

@pytest.mark.asyncio
async def test_catalog_writer_retry_after_catalog_progress_failure_does_not_duplicate_ndjson(tmp_path, monkeypatch) -> None:
    store = SQLiteStore.open(tmp_path / "retry.sqlite3")
    store.initialize_schema("04_Core/storage/schema_v0.1.sql")
    store.create_session(
        session_id="retry-session",
        gateway_version="0.1.0",
        config_hash="cfg",
        host_instance_id="test",
    )
    writer = RealtimeSegmentStorageWriter(
        store=store,
        allocator=StoreSequenceAllocator(store.connection, range_size=10),
        root=tmp_path / "retry-raw",
    )
    original_update = store.update_raw_segment_progress
    calls = {"count": 0}

    def fail_once(**kwargs):
        calls["count"] += 1
        if calls["count"] == 1:
            raise RuntimeError("synthetic catalog progress failure")
        return original_update(**kwargs)

    monkeypatch.setattr(store, "update_raw_segment_progress", fail_once)
    capture = _capture("retry-session", 1)
    with pytest.raises(RuntimeError, match="synthetic catalog"):
        await writer.submit(capture)

    # The first append is present, but catalog progress has not advanced.
    open_row = store.find_open_raw_segment(
        source_endpoint="0B", trading_date="20260924", symbol="005930"
    )
    assert open_row is not None
    segment_path = __import__("pathlib").Path(open_row["file_path"])
    assert len(segment_path.read_text(encoding="utf-8").splitlines()) == 1

    ack = await writer.submit(capture)
    assert ack.status == "PERSISTED"
    assert ack.store_sequence == 1
    assert len(segment_path.read_text(encoding="utf-8").splitlines()) == 1
    refreshed = store.find_open_raw_segment(
        source_endpoint="0B", trading_date="20260924", symbol="005930"
    )
    assert refreshed["event_count"] == 1
    assert refreshed["last_store_sequence"] == 1
    writer.close_all()
    store.close()


@pytest.mark.asyncio
async def test_catalog_writer_rejects_same_capture_id_with_different_payload(tmp_path) -> None:
    store = SQLiteStore.open(tmp_path / "conflict.sqlite3")
    store.initialize_schema("04_Core/storage/schema_v0.1.sql")
    store.create_session(
        session_id="conflict-session",
        gateway_version="0.1.0",
        config_hash="cfg",
        host_instance_id="test",
    )
    writer = RealtimeSegmentStorageWriter(
        store=store,
        allocator=StoreSequenceAllocator(store.connection, range_size=10),
        root=tmp_path / "conflict-raw",
    )
    first = _capture("conflict-session", 1)
    await writer.submit(first)
    changed = _capture("conflict-session", 2)
    changed = __import__("dataclasses").replace(
        changed,
        capture_id=first.capture_id,
    )
    with pytest.raises(Exception, match="CAPTURE_ID_PAYLOAD_CONFLICT"):
        await writer.submit(changed)
    writer.close_all()
    store.close()



def test_catalog_finds_open_segment_with_windows_backslash_path(tmp_path) -> None:
    store = SQLiteStore.open(tmp_path / "windows-path.sqlite3")
    store.initialize_schema("04_Core/storage/schema_v0.1.sql")
    store.create_session(session_id="windows-path-session", gateway_version="0.1.0", config_hash="cfg", host_instance_id="test")
    capture = _capture("windows-path-session", 1)
    store.create_raw_segment(segment_id="windows-segment", session_id="windows-path-session", source=capture.source, source_channel=capture.source_channel, source_endpoint="0B", symbol="005930", file_path=r"C:\gateway\runtime_data\raw\0B\20260924\005930_windows-segment.ndjson", first_store_sequence=1, first_received_at=capture.received_at)
    row = store.find_open_raw_segment(source_endpoint="0B", trading_date="20260924", symbol="005930")
    assert row is not None
    assert row["segment_id"] == "windows-segment"
    store.close()


def test_catalog_progress_update_requires_one_open_row(tmp_path) -> None:
    from ai_kiwoom_gateway.errors import StorageError
    store = SQLiteStore.open(tmp_path / "missing-open-row.sqlite3")
    store.initialize_schema("04_Core/storage/schema_v0.1.sql")
    with pytest.raises(StorageError, match="missing or not OPEN"):
        store.update_raw_segment_progress(segment_id="missing", last_store_sequence=1, last_received_at=datetime(2026, 9, 24, tzinfo=timezone.utc), event_count=1, file_size_bytes=100)
    store.close()


@pytest.mark.asyncio
async def test_catalog_close_failure_retains_open_handle_for_retry(tmp_path, monkeypatch) -> None:
    store = SQLiteStore.open(tmp_path / "close-retry.sqlite3")
    store.initialize_schema("04_Core/storage/schema_v0.1.sql")
    store.create_session(
        session_id="close-retry-session",
        gateway_version="0.1.0",
        config_hash="cfg",
        host_instance_id="test",
    )
    writer = RealtimeSegmentStorageWriter(
        store=store,
        allocator=StoreSequenceAllocator(store.connection, range_size=10),
        root=tmp_path / "close-retry-raw",
        max_events=10,
    )
    original_close = store.close_raw_segment
    calls = {"count": 0}

    def fail_close_once(**kwargs):
        calls["count"] += 1
        if calls["count"] == 1:
            raise RuntimeError("synthetic catalog close failure")
        return original_close(**kwargs)

    monkeypatch.setattr(store, "close_raw_segment", fail_close_once)
    capture = _capture("close-retry-session", 1)
    await writer.submit(capture)

    key = ("0B", "20260924", "005930")
    segment_path = writer._open[key].writer.path
    with pytest.raises(RuntimeError, match="catalog close failure"):
        writer._close_key(key)

    # A failed catalog close must not discard the in-memory segment handle.
    assert key in writer._open
    assert len(segment_path.read_text(encoding="utf-8").splitlines()) == 1

    writer._close_key(key)
    assert key not in writer._open
    catalog_row = store.connection.execute(
        "SELECT * FROM raw_segment WHERE file_path = ?", (str(segment_path),)
    ).fetchone()
    assert catalog_row is not None
    assert catalog_row["status"] == "CLOSED"
    assert catalog_row["event_count"] == 1
    store.close()


def test_segment_reconcile_fails_closed_on_trailing_partial_line(tmp_path) -> None:
    from ai_kiwoom_gateway.errors import StorageError
    from ai_kiwoom_gateway.storage.realtime_segment import RealtimeNdjsonSegmentWriter

    segment = RealtimeNdjsonSegmentWriter(
        root=tmp_path / "partial-raw",
        source_endpoint="0B",
        trading_date="20260924",
        symbol="005930",
        segment_id="partial-segment",
    )
    segment.path.write_bytes(b'{"capture_id":"partial","store_sequence":1}')
    with pytest.raises(StorageError, match="TRAILING_PARTIAL_LINE"):
        segment.reconcile_summary()


@pytest.mark.asyncio
async def test_catalog_writer_ack_sequence_matches_existing_capture_after_reconcile(tmp_path, monkeypatch) -> None:
    store = SQLiteStore.open(tmp_path / "ack-sequence.sqlite3")
    store.initialize_schema("04_Core/storage/schema_v0.1.sql")
    store.create_session(
        session_id="ack-sequence-session",
        gateway_version="0.1.0",
        config_hash="cfg",
        host_instance_id="test",
    )
    writer = RealtimeSegmentStorageWriter(
        store=store,
        allocator=StoreSequenceAllocator(store.connection, range_size=10),
        root=tmp_path / "ack-sequence-raw",
    )
    capture = _capture("ack-sequence-session", 1)
    original_update = store.update_raw_segment_progress
    calls = {"count": 0}

    def fail_once(**kwargs):
        calls["count"] += 1
        if calls["count"] == 1:
            raise RuntimeError("synthetic catalog progress failure")
        return original_update(**kwargs)

    monkeypatch.setattr(store, "update_raw_segment_progress", fail_once)
    with pytest.raises(RuntimeError, match="catalog progress"):
        await writer.submit(capture)
    ack = await writer.submit(capture)
    assert ack.status == "PERSISTED"
    assert ack.store_sequence == 1
    assert writer._open[("0B", "20260924", "005930")].last_store_sequence == 1
    writer.close_all()
    store.close()





@pytest.mark.asyncio
async def test_subprocess_crash_after_ndjson_fsync_before_catalog_progress_recovers(
    tmp_path,
) -> None:
    """A fresh process must reconcile a durable NDJSON append after an abrupt exit."""
    import os
    import subprocess
    import sys
    from pathlib import Path

    db_path = tmp_path / "crash-after-append.sqlite3"
    raw_root = tmp_path / "crash-after-append-raw"
    store = SQLiteStore.open(db_path)
    store.initialize_schema("04_Core/storage/schema_v0.1.sql")
    store.create_session(
        session_id="crash-after-append",
        gateway_version="0.1.0",
        config_hash="cfg",
        host_instance_id="test",
    )
    store.close()

    capture = _capture("crash-after-append", 1)
    import pickle
    capture_path = tmp_path / "capture.pkl"
    capture_path.write_bytes(pickle.dumps(capture))

    code = r'''
import asyncio
import os
import pickle
import sys
from pathlib import Path
from ai_kiwoom_gateway.storage.realtime_catalog_writer import RealtimeSegmentStorageWriter
from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore

db_path, raw_root, capture_path = sys.argv[1:4]
capture = pickle.loads(Path(capture_path).read_bytes())
store = SQLiteStore.open(db_path)
writer = RealtimeSegmentStorageWriter(
    store=store,
    allocator=StoreSequenceAllocator(store.connection, range_size=10),
    root=raw_root,
)
original_update = store.update_raw_segment_progress
def crash_before_catalog_commit(**kwargs):
    os._exit(73)
store.update_raw_segment_progress = crash_before_catalog_commit
asyncio.run(writer.submit(capture))
os._exit(74)
'''
    env = os.environ.copy()
    src_root = str(Path(__file__).resolve().parents[2] / "04_Core" / "src")
    env["PYTHONPATH"] = src_root + os.pathsep + env.get("PYTHONPATH", "")
    child = subprocess.run(
        [sys.executable, "-c", code, str(db_path), str(raw_root), str(capture_path)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert child.returncode == 73, child.stdout + child.stderr

    # Crash point is after NDJSON fsync, before catalog progress transaction.
    reopened_store = SQLiteStore.open(db_path)
    row = reopened_store.find_open_raw_segment(
        source_endpoint="0B",
        trading_date="20260924",
        symbol="005930",
    )
    assert row is not None
    segment_path = Path(row["file_path"])
    raw_before = segment_path.read_bytes()
    assert raw_before.endswith(b"\n")
    assert raw_before.count(b"\n") == 1
    assert row["event_count"] == 0
    reopened_store.close()

    # New process state: retry the same capture through a newly constructed Writer.
    reopened_store = SQLiteStore.open(db_path)
    recovered_writer = RealtimeSegmentStorageWriter(
        store=reopened_store,
        allocator=StoreSequenceAllocator(reopened_store.connection, range_size=10),
        root=raw_root,
    )
    ack = await recovered_writer.submit(capture)
    assert ack.status == "PERSISTED"
    assert ack.store_sequence == 1
    raw_after = segment_path.read_bytes()
    assert raw_after == raw_before
    assert raw_after.count(b"\n") == 1
    row = reopened_store.find_open_raw_segment(
        source_endpoint="0B",
        trading_date="20260924",
        symbol="005930",
    )
    assert row is not None
    assert row["event_count"] == 1
    assert row["last_store_sequence"] == 1

    # A following capture must not reuse a sequence already present in the recovered file.
    next_ack = await recovered_writer.submit(_capture("crash-after-append", 2))
    assert next_ack.status == "PERSISTED"
    assert next_ack.store_sequence > ack.store_sequence
    raw_after_next = segment_path.read_bytes()
    assert raw_after_next.count(b"\n") == 2
    parsed_sequences = [
        __import__("json").loads(line)["store_sequence"]
        for line in raw_after_next.splitlines()
    ]
    assert parsed_sequences == sorted(set(parsed_sequences))
    assert parsed_sequences[-1] == next_ack.store_sequence
    recovered_writer.close_all()
    reopened_store.close()


@pytest.mark.asyncio
async def test_subprocess_exit_after_catalog_commit_recovers_without_duplicate(
    tmp_path,
) -> None:
    """A committed catalog row plus fsynced segment survives a process boundary."""
    import os
    import pickle
    import subprocess
    import sys
    from pathlib import Path

    db_path = tmp_path / "crash-after-catalog.sqlite3"
    raw_root = tmp_path / "crash-after-catalog-raw"
    store = SQLiteStore.open(db_path)
    store.initialize_schema("04_Core/storage/schema_v0.1.sql")
    store.create_session(
        session_id="crash-after-catalog",
        gateway_version="0.1.0",
        config_hash="cfg",
        host_instance_id="test",
    )
    store.close()

    capture = _capture("crash-after-catalog", 1)
    capture_path = tmp_path / "capture-after-catalog.pkl"
    capture_path.write_bytes(pickle.dumps(capture))

    code = r'''
import asyncio
import os
import pickle
import sys
from pathlib import Path
from ai_kiwoom_gateway.storage.realtime_catalog_writer import RealtimeSegmentStorageWriter
from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore

db_path, raw_root, capture_path = sys.argv[1:4]
capture = pickle.loads(Path(capture_path).read_bytes())
store = SQLiteStore.open(db_path)
writer = RealtimeSegmentStorageWriter(
    store=store,
    allocator=StoreSequenceAllocator(store.connection, range_size=10),
    root=raw_root,
)
asyncio.run(writer.submit(capture))
os._exit(75)
'''
    env = os.environ.copy()
    src_root = str(Path(__file__).resolve().parents[2] / "04_Core" / "src")
    env["PYTHONPATH"] = src_root + os.pathsep + env.get("PYTHONPATH", "")
    child = subprocess.run(
        [sys.executable, "-c", code, str(db_path), str(raw_root), str(capture_path)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert child.returncode == 75, child.stdout + child.stderr

    reopened_store = SQLiteStore.open(db_path)
    row = reopened_store.find_open_raw_segment(
        source_endpoint="0B",
        trading_date="20260924",
        symbol="005930",
    )
    assert row is not None
    segment_path = Path(row["file_path"])
    raw_before = segment_path.read_bytes()
    assert raw_before.endswith(b"\n")
    assert raw_before.count(b"\n") == 1
    assert row["event_count"] == 1
    assert row["last_store_sequence"] == 1
    reopened_store.close()

    reopened_store = SQLiteStore.open(db_path)
    recovered_writer = RealtimeSegmentStorageWriter(
        store=reopened_store,
        allocator=StoreSequenceAllocator(reopened_store.connection, range_size=10),
        root=raw_root,
    )
    ack = await recovered_writer.submit(capture)
    assert ack.status == "PERSISTED"
    assert ack.store_sequence == 1
    assert segment_path.read_bytes() == raw_before
    assert raw_before.count(b"\n") == 1
    recovered_writer.close_all()
    reopened_store.close()


def test_reconcile_preserves_trailing_partial_line_bytes_on_failure(tmp_path) -> None:
    from ai_kiwoom_gateway.errors import StorageError
    from ai_kiwoom_gateway.storage.realtime_segment import RealtimeNdjsonSegmentWriter

    segment = RealtimeNdjsonSegmentWriter(
        root=tmp_path / "crash-partial-raw",
        source_endpoint="0B",
        trading_date="20260924",
        symbol="005930",
        segment_id="crash-partial-segment",
    )
    original = b'{"capture_id":"incomplete","store_sequence":1'
    segment.path.write_bytes(original)
    with pytest.raises(StorageError, match="TRAILING_PARTIAL_LINE"):
        segment.reconcile_summary()
    assert segment.path.read_bytes() == original

def test_ndjson_append_calls_fsync_after_flush(tmp_path, monkeypatch) -> None:
    from ai_kiwoom_gateway.storage import realtime_segment

    capture = _capture("fsync-session", 1)
    writer = realtime_segment.RealtimeNdjsonSegmentWriter(
        root=tmp_path / "fsync-raw",
        source_endpoint="0B",
        trading_date="20260924",
        symbol="005930",
        segment_id="fsync-segment",
    )
    calls = []
    real_fsync = realtime_segment.os.fsync

    def record_fsync(fd: int) -> None:
        calls.append(fd)
        real_fsync(fd)

    monkeypatch.setattr(realtime_segment.os, "fsync", record_fsync)
    result = writer.append(capture, store_sequence=1)

    assert result.store_sequence == 1
    assert len(calls) == 1
    assert writer.reconcile_summary()["event_count"] == 1


def test_ndjson_append_fails_when_fsync_fails(tmp_path, monkeypatch) -> None:
    from ai_kiwoom_gateway.errors import StorageError
    from ai_kiwoom_gateway.storage import realtime_segment

    writer = realtime_segment.RealtimeNdjsonSegmentWriter(
        root=tmp_path / "fsync-failure-raw",
        source_endpoint="0B",
        trading_date="20260924",
        symbol="005930",
        segment_id="fsync-failure-segment",
    )
    real_fsync = realtime_segment.os.fsync
    calls = {"count": 0}

    def fail_once(fd: int) -> None:
        calls["count"] += 1
        if calls["count"] == 1:
            raise OSError("synthetic fsync failure")
        real_fsync(fd)

    monkeypatch.setattr(realtime_segment.os, "fsync", fail_once)
    capture = _capture("fsync-failure-session", 1)
    with pytest.raises(StorageError, match="durably append"):
        writer.append(capture, store_sequence=1)

    # A retry must re-sync bytes written before the first fsync failure.
    retry = writer.append(capture, store_sequence=1)
    assert retry.already_present is True
    assert retry.store_sequence == 1
    assert calls["count"] == 2


def test_sqlite_store_enforces_full_synchronous_mode(tmp_path) -> None:
    store = SQLiteStore.open(tmp_path / "synchronous-full.sqlite3")
    try:
        value = store.connection.execute("PRAGMA synchronous").fetchone()[0]
        assert value == 2
    finally:
        store.close()


@pytest.mark.asyncio
async def test_writer_recovers_open_segment_after_store_and_writer_reopen(tmp_path) -> None:
    db_path = tmp_path / "restart.sqlite3"
    raw_root = tmp_path / "restart-raw"
    store = SQLiteStore.open(db_path)
    store.initialize_schema("04_Core/storage/schema_v0.1.sql")
    store.create_session(
        session_id="restart-session",
        gateway_version="0.1.0",
        config_hash="cfg",
        host_instance_id="test",
    )
    first_capture = _capture("restart-session", 1)
    writer = RealtimeSegmentStorageWriter(
        store=store,
        allocator=StoreSequenceAllocator(store.connection, range_size=10),
        root=raw_root,
    )
    first_ack = await writer.submit(first_capture)
    assert first_ack.status == "PERSISTED"
    store.close()

    # Simulate a new process by discarding all writer and SQLite connection state.
    reopened_store = SQLiteStore.open(db_path)
    recovered_writer = RealtimeSegmentStorageWriter(
        store=reopened_store,
        allocator=StoreSequenceAllocator(reopened_store.connection, range_size=10),
        root=raw_root,
    )
    retry_ack = await recovered_writer.submit(first_capture)
    assert retry_ack.status == "PERSISTED"
    assert retry_ack.store_sequence == first_ack.store_sequence

    row = reopened_store.find_open_raw_segment(
        source_endpoint="0B",
        trading_date="20260924",
        symbol="005930",
    )
    assert row is not None
    from pathlib import Path
    segment_path = Path(row["file_path"])
    assert len(segment_path.read_text(encoding="utf-8").splitlines()) == 1
    recovered_writer.close_all()
    reopened_store.close()
