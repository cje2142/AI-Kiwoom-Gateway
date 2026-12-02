"""Focused contract tests for Adapter Raw-first capture wiring."""

import asyncio
import hashlib
import json
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from ai_kiwoom_gateway.capture.adapter_realtime_raw_builder import (
    AdapterRealtimeRawCaptureBuilder,
)
from ai_kiwoom_gateway.consumer.openapi_stock_bridge import (
    OpenApiStockConsumerBridge,
)
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime
from ai_kiwoom_gateway.ingress.realtime_source_contract_v02 import (
    build_realtime_ingress_identity,
)
from ai_kiwoom_gateway.storage.models import StorageAck


SEOUL = ZoneInfo("Asia/Seoul")


def _event(endpoint: str, seq: int = 1) -> dict:
    now = datetime.now(timezone.utc)
    fields = (
        {"20": now.astimezone(SEOUL).strftime("%H%M%S"), "10": "-20800", "11": "-50",
         "12": "-0.24", "15": "+82", "13": "30379732", "14": "632640",
         "16": "-20700", "17": "-20900", "18": "-20500", "25": "5",
         "27": "-20900", "28": "-20700", "290": "장중", "9081": "KRX"}
        if endpoint == "0B"
        else {"21": now.astimezone(SEOUL).strftime("%H%M%S"),
              "41": "-20900", "61": "100", "81": "1", "51": "-20700",
              "71": "200", "91": "-1", "121": "12622527",
              "125": "14453430", "13": "30379650", "129": "50.1", "139": "49.9"}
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
        "AdapterSequence": seq,
        "ReceivedAt": now.isoformat(),
        "Fields": fields,
        "ExecutionEnabled": False,
    }


def test_adapter_builder_preserves_native_fids_and_source_lineage_for_0b_0d():
    builder = AdapterRealtimeRawCaptureBuilder()
    for endpoint, sequence, clock_fid in (("0B", 11, "20"), ("0D", 12, "21")):
        event = _event(endpoint, sequence)
        identity = build_realtime_ingress_identity(event)
        capture = builder.build_capture(
            event,
            identity=identity,
            session_id="synthetic-session",
            collector_id="adapter-stock-bridge",
            collector_sequence=sequence + 100,
        )
        decoded = json.loads(capture.payload_raw.decode("utf-8"))
        assert capture.source_channel == "KIWOOM_OPENAPI_PLUS"
        assert capture.transport == "OCX_REALTIME"
        assert capture.source_endpoint == endpoint
        assert capture.collector_sequence == sequence + 100
        assert capture.request_context["adapter_sequence"] == sequence
        assert capture.request_context["ingress"] == "WINDOWS_ADAPTER_LOCAL_HTTP"
        assert capture.request_context["upstream"] == "KIWOOM_OPENAPI_PLUS_OCX"
        assert capture.source_time_raw == event["Fields"][clock_fid]
        assert decoded["values"] == event["Fields"]
        assert capture.payload_sha256 == hashlib.sha256(capture.payload_raw).hexdigest()
        assert capture.payload_size_bytes == len(capture.payload_raw)
        assert capture.capture_type == "RAW_REALTIME_EVENT"
        assert capture.capture_fidelity == "STRUCTURED_NATIVE"


def test_adapter_builder_rejects_unvalidated_or_wrong_origin_identity():
    event = _event("0B", 1)
    identity = build_realtime_ingress_identity(event)
    bad_identity = type(identity)(
        contract_version=identity.contract_version,
        upstream="OTHER",
        ingress=identity.ingress,
        adapter_sequence=identity.adapter_sequence,
        source_endpoint=identity.source_endpoint,
        event_type=identity.event_type,
        symbol=identity.symbol,
        real_type=identity.real_type,
        received_at=identity.received_at,
        source_semantics_ref=identity.source_semantics_ref,
        continuity_scope=identity.continuity_scope,
    )
    with pytest.raises(ValueError, match="upstream"):
        AdapterRealtimeRawCaptureBuilder().build_capture(
            event, identity=bad_identity, session_id="s",
            collector_id="c", collector_sequence=1,
        )


def test_bridge_persists_raw_before_runtime_and_separates_sequences():
    async def scenario():
        runtime = ConsumerRuntime()
        order = []
        submitted = []

        async def submit(capture):
            order.append("raw")
            submitted.append(capture)
            return StorageAck(
                status="PERSISTED",
                capture_id=capture.capture_id,
                store_sequence=7001,
                storage_location="NDJSON:/synthetic/0B/20261202/005930-test.ndjson",
            )

        original = runtime.ingest_event

        async def ingest(event):
            order.append("runtime")
            return await original(event)

        runtime.ingest_event = ingest
        event = _event("0B", 1)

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
            raw_session_id="synthetic-session",
            require_raw_persistence=True,
        )
        await bridge.initialize_cursor()
        bridge.cursor = 0
        assert await bridge.poll_once() == 1
        assert order == ["raw", "runtime"]
        assert len(submitted) == 1
        assert submitted[0].request_context["adapter_sequence"] == 1
        assert bridge.last_raw_ack["store_sequence"] == 7001
        assert bridge.cursor == 1
        assert bridge.raw_persisted == 1
        assert bridge.raw_failed == 0
    asyncio.run(scenario())


def test_bridge_blocks_consumer_and_cursor_when_raw_persistence_fails():
    async def scenario():
        class MustNotIngest:
            async def ingest_event(self, event):
                raise AssertionError("runtime must not receive an unpersisted event")

        async def submit(capture):
            return StorageAck(
                status="COLLECTED_NOT_PERSISTED",
                capture_id=capture.capture_id,
                store_sequence=7001,
                storage_location=None,
                error_code="SYNTHETIC_IO_ERROR",
            )

        event = _event("0B", 1)

        def fetch(url, timeout):
            if url.endswith("after_sequence=0&limit=1"):
                return {"oldest_sequence": None, "latest_sequence": 0,
                        "events": [], "overflow_detected": False}
            return {"oldest_sequence": 1, "latest_sequence": 1,
                    "events": [event], "overflow_detected": False}

        bridge = OpenApiStockConsumerBridge(
            MustNotIngest(), fetch_json=fetch, raw_submitter=submit,
            raw_session_id="synthetic-session", require_raw_persistence=True,
        )
        await bridge.initialize_cursor()
        bridge.cursor = 0
        assert await bridge.poll_once() == 0
        assert bridge.cursor == 0
        assert bridge.blocked_event is True
        assert bridge.blocked_sequence == 1
        assert bridge.raw_failed == 1
        assert bridge.last_raw_ack["status"] == "COLLECTED_NOT_PERSISTED"
        assert "raw_persist:RuntimeError" == bridge.last_error
    asyncio.run(scenario())


def test_bridge_raw_persistence_can_remain_explicitly_disabled_for_legacy_mode():
    async def scenario():
        runtime = ConsumerRuntime()
        event = _event("0B", 1)

        def fetch(url, timeout):
            if url.endswith("after_sequence=0&limit=1"):
                return {"oldest_sequence": None, "latest_sequence": 0,
                        "events": [], "overflow_detected": False}
            return {"oldest_sequence": 1, "latest_sequence": 1,
                    "events": [event], "overflow_detected": False}

        bridge = OpenApiStockConsumerBridge(runtime, fetch_json=fetch)
        await bridge.initialize_cursor()
        bridge.cursor = 0
        assert await bridge.poll_once() == 1
        assert bridge.raw_persisted == 0
        assert bridge.diagnostics()["raw_persistence_configured"] is False
        assert runtime.stock_snapshot("005930") is not None
    asyncio.run(scenario())


def test_bridge_retry_reuses_same_raw_capture_id_until_persisted():
    async def scenario():
        runtime = ConsumerRuntime()
        event = _event("0B", 9)
        submitted = []
        calls = {"count": 0}

        async def submit(capture):
            calls["count"] += 1
            submitted.append(capture)
            if calls["count"] == 1:
                raise OSError("synthetic append/catalog uncertainty")
            return StorageAck(
                status="PERSISTED",
                capture_id=capture.capture_id,
                store_sequence=901,
                storage_location="NDJSON:/synthetic/retry.ndjson",
            )

        def fetch(url, timeout):
            if url.endswith("after_sequence=0&limit=1"):
                return {"oldest_sequence": None, "latest_sequence": 8,
                        "events": [], "overflow_detected": False}
            return {"oldest_sequence": 9, "latest_sequence": 9,
                    "events": [event], "overflow_detected": False}

        bridge = OpenApiStockConsumerBridge(
            runtime, fetch_json=fetch, raw_submitter=submit,
            raw_session_id="synthetic-session", require_raw_persistence=True,
        )
        await bridge.initialize_cursor()
        assert bridge.cursor == 8
        assert await bridge.poll_once() == 0
        assert bridge.cursor == 8
        assert bridge.blocked_event is True
        assert bridge.diagnostics()["pending_raw_count"] == 1
        first_id = submitted[0].capture_id

        assert bridge.retry_blocked_event() == 9
        assert await bridge.poll_once() == 1
        assert len(submitted) == 2
        assert submitted[1].capture_id == first_id
        assert submitted[1] is submitted[0]
        assert bridge.cursor == 9
        assert bridge.diagnostics()["pending_raw_count"] == 0
        assert bridge.raw_persisted == 1

    asyncio.run(scenario())


def test_bridge_rejects_changed_event_for_pending_adapter_sequence():
    async def scenario():
        runtime = ConsumerRuntime()
        event = _event("0B", 12)
        submitted = []

        async def submit(capture):
            submitted.append(capture)
            raise OSError("synthetic persistence failure")

        def fetch(url, timeout):
            if url.endswith("after_sequence=0&limit=1"):
                return {"oldest_sequence": None, "latest_sequence": 11,
                        "events": [], "overflow_detected": False}
            return {"oldest_sequence": 12, "latest_sequence": 12,
                    "events": [event], "overflow_detected": False}

        bridge = OpenApiStockConsumerBridge(
            runtime, fetch_json=fetch, raw_submitter=submit,
            raw_session_id="synthetic-session", require_raw_persistence=True,
        )
        await bridge.initialize_cursor()
        await bridge.poll_once()
        assert bridge.blocked_event is True
        changed = dict(event)
        changed["Fields"] = dict(event["Fields"])
        changed["Fields"]["15"] = "+999"
        from ai_kiwoom_gateway.ingress.realtime_source_contract_v02 import build_realtime_ingress_identity
        with pytest.raises(RuntimeError, match="PENDING_ADAPTER_SEQUENCE_EVENT_CONFLICT"):
            await bridge._persist_raw(
                changed,
                build_realtime_ingress_identity(changed),
            )
        assert len(submitted) == 1
        assert bridge.diagnostics()["pending_raw_count"] == 1

    asyncio.run(scenario())
