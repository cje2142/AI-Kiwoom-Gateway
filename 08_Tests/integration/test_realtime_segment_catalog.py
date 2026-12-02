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
async def test_close_failure_preserves_open_segment_tracking(tmp_path, monkeypatch) -> None:
    store = SQLiteStore.open(tmp_path / "close-failure.sqlite3")
    store.initialize_schema("04_Core/storage/schema_v0.1.sql")
    store.create_session(
        session_id="close-failure-session",
        gateway_version="0.1.0",
        config_hash="cfg",
        host_instance_id="test",
    )
    writer = RealtimeSegmentStorageWriter(
        store=store,
        allocator=StoreSequenceAllocator(store.connection, range_size=10),
        root=tmp_path / "raw",
    )
    await writer.submit(_capture("close-failure-session", 1))
    key = next(iter(writer._open))
    original_close = store.close_raw_segment

    def fail_close(**kwargs):
        raise RuntimeError("synthetic catalog close failure")

    monkeypatch.setattr(store, "close_raw_segment", fail_close)
    with pytest.raises(RuntimeError, match="synthetic catalog close failure"):
        writer._close_key(key)
    assert key in writer._open

    monkeypatch.setattr(store, "close_raw_segment", original_close)
    writer.close_all()
    assert writer._open == {}
    assert store.fetch_raw_segment(writer._store.list_raw_segments("close-failure-session")[0]["segment_id"])["status"] == "CLOSED"
    store.close()
