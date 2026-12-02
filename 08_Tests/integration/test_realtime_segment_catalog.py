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
        max_events=1,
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
    with pytest.raises(RuntimeError, match="catalog close failure"):
        await writer.submit(capture)

    # A failed catalog close must not discard the in-memory segment handle.
    assert len(writer._open) == 1
    key = next(iter(writer._open))
    segment_path = writer._open[key].writer.path
    assert len(segment_path.read_text(encoding="utf-8").splitlines()) == 1

    writer.close_all()
    assert len(writer._open) == 0
    row = store.fetch_raw_segment(writer._open.get(key, None).segment_id) if key in writer._open else None
    # Resolve through the catalog by its unique file path without relying on
    # the writer's private handle after a successful close.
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
