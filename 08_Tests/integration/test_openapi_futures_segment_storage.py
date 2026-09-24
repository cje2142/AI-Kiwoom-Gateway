import json
from datetime import datetime, timezone

import pytest

from ai_kiwoom_gateway.capture.openapi_futures_raw_builder import (
    OpenApiFuturesRawBuilder,
)
from ai_kiwoom_gateway.storage.realtime_catalog_writer import (
    RealtimeSegmentStorageWriter,
)
from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore


@pytest.mark.asyncio
async def test_openapi_futures_realtime_uses_shared_ndjson_segment_store(tmp_path) -> None:
    store = SQLiteStore.open(tmp_path / "gateway.sqlite3")
    store.initialize_schema("04_Core/storage/schema_v0.1.sql")
    store.create_session(
        session_id="s",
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
    event = {
        "SchemaVersion": "0.1",
        "EventType": "FUTURES_TRADE_RAW",
        "Symbol": "A016C000",
        "RealType": "선물시세",
        "AdapterSequence": 1,
        "ReceivedAt": "2026-09-24T01:00:01+00:00",
        "Fields": {"20": "100000", "10": "-1128.50", "15": "+1", "13": "10", "195": "20", "196": "+1"},
        "SourceVerification": "VERIFIED_DIRECT_FID_REGISTRY",
        "ExecutionEnabled": False,
    }
    capture = OpenApiFuturesRawBuilder().build(
        event,
        session_id="s",
        collector_id="openapi",
    )
    ack = await writer.submit(capture)
    writer.close_all()

    assert ack.status == "PERSISTED"
    rows = store.list_raw_segments("s")
    assert len(rows) == 1
    row = rows[0]
    assert row["source_channel"] == "KIWOOM_OPENAPI_PLUS"
    assert row["source_endpoint"] == "openapi_plus.futures.trades"
    assert row["event_count"] == 1
    line = open(row["file_path"], encoding="utf-8").readline()
    data = json.loads(line)
    assert data["source_channel"] == "KIWOOM_OPENAPI_PLUS"
    assert data["collector_sequence"] == 1
    store.close()
