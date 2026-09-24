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
