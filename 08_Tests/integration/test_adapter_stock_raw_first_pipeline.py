"""Synthetic end-to-end Adapter -> Raw segment -> Consumer bridge test."""

import json
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import hashlib
import pytest

from ai_kiwoom_gateway.capture.adapter_realtime_raw_builder import (
    AdapterRealtimeRawCaptureBuilder,
)
from ai_kiwoom_gateway.consumer.openapi_stock_bridge import OpenApiStockConsumerBridge
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime
from ai_kiwoom_gateway.ingress.realtime_source_contract_v02 import build_realtime_ingress_identity
from ai_kiwoom_gateway.storage.realtime_catalog_writer import RealtimeSegmentStorageWriter
from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore

SEOUL = ZoneInfo("Asia/Seoul")


def _event(endpoint: str, sequence: int) -> dict:
    now = datetime.now(timezone.utc)
    fields = (
        {"20": now.astimezone(SEOUL).strftime("%H%M%S"), "10": "-20800", "11": "-50",
         "12": "-0.24", "15": "+82", "13": "30379732", "14": "632640",
         "16": "-20700", "17": "-20900", "18": "-20500", "25": "5",
         "27": "-20900", "28": "-20700", "290": "장중", "9081": "KRX"}
        if endpoint == "0B"
        else {"21": now.astimezone(SEOUL).strftime("%H%M%S"), "41": "-20900",
              "61": "100", "81": "1", "51": "-20700", "71": "200",
              "91": "-1", "121": "12622527", "125": "14453430",
              "13": "30379650", "129": "50.1", "139": "49.9"}
    )
    if endpoint == "0D":
        for level in range(2, 11):
            fields[str(40 + level)] = str(20900 + level)
            fields[str(60 + level)] = "100"
            fields[str(50 + level)] = str(20700 - level)
            fields[str(70 + level)] = "120"
    return {
        "SchemaVersion": "0.1",
        "EventType": "STOCK_TRADE_RAW" if endpoint == "0B" else "STOCK_ORDERBOOK_RAW",
        "Symbol": "005930",
        "RealType": "주식체결" if endpoint == "0B" else "주식호가잔량",
        "AdapterSequence": sequence,
        "ReceivedAt": now.isoformat(),
        "Fields": fields,
        "ExecutionEnabled": False,
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("endpoint", ["0B", "0D"])
async def test_adapter_raw_first_pipeline_writes_ndjson_and_catalog_before_snapshot(tmp_path, endpoint):
    store_path = tmp_path / "synthetic.sqlite3"
    store = SQLiteStore.open(store_path)
    store.initialize_schema("04_Core/storage/schema_v0.1.sql")
    store.create_session(
        session_id="synthetic-session",
        gateway_version="0.1.0",
        config_hash="synthetic",
        host_instance_id="pytest",
    )
    writer = RealtimeSegmentStorageWriter(
        store=store,
        allocator=StoreSequenceAllocator(store.connection, range_size=10),
        root=tmp_path / "raw",
    )
    raw_builder = AdapterRealtimeRawCaptureBuilder()
    runtime = ConsumerRuntime()
    event = _event(endpoint, 1)

    async def submit(capture):
        return await writer.submit(capture)

    def fetch(url, timeout):
        if url.endswith("after_sequence=0&limit=1"):
            return {"oldest_sequence": None, "latest_sequence": 0,
                    "events": [], "overflow_detected": False}
        return {"oldest_sequence": 1, "latest_sequence": 1,
                "events": [event], "overflow_detected": False}

    bridge = OpenApiStockConsumerBridge(
        runtime,
        fetch_json=fetch,
        raw_submitter=submit,
        raw_capture_builder=raw_builder,
        raw_session_id="synthetic-session",
        require_raw_persistence=True,
    )
    await bridge.initialize_cursor()
    bridge.cursor = 0
    assert await bridge.poll_once() == 1
    assert bridge.cursor == 1
    assert bridge.raw_persisted == 1
    assert bridge.last_raw_ack["status"] == "PERSISTED"
    assert bridge.last_raw_ack["store_sequence"] == 1
    assert runtime.stock_snapshot("005930") is not None

    writer.close_all()
    rows = store.list_raw_segments("synthetic-session")
    assert len(rows) == 1
    row = rows[0]
    assert row["source_endpoint"] == endpoint
    assert row["source_channel"] == "KIWOOM_OPENAPI_PLUS"
    assert row["event_count"] == 1
    assert row["last_store_sequence"] == 1
    assert row["status"] == "CLOSED"
    assert row["segment_sha256"]

    segment_path = tmp_path / "raw" / endpoint / datetime.fromisoformat(event["ReceivedAt"]).astimezone(SEOUL).strftime("%Y%m%d") / f"005930_{row['segment_id']}.ndjson"
    record = json.loads(segment_path.read_text(encoding="utf-8").splitlines()[0])
    assert record["store_sequence"] == 1
    assert record["collector_sequence"] == 1
    assert record["metadata"]["adapter_sequence"] == 1
    assert record["payload_sha256"] == hashlib.sha256(record["payload_raw_utf8"].encode("utf-8")).hexdigest()
    native = json.loads(record["payload_raw_utf8"])
    assert native["values"] == event["Fields"]
    assert record["source_channel"] == "KIWOOM_OPENAPI_PLUS"
    assert record["transport"] == "OCX_REALTIME"
    assert record["request_context"]["ingress"] == "WINDOWS_ADAPTER_LOCAL_HTTP"
    assert record["request_context"]["upstream"] == "KIWOOM_OPENAPI_PLUS_OCX"
    store.close()
