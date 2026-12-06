import httpx
import pytest

from ai_kiwoom_gateway.collectors.openapi_futures import OpenApiFuturesCollector
from ai_kiwoom_gateway.openapi_windows.client import OpenApiWindowsClient
from ai_kiwoom_gateway.storage.models import StorageAck


@pytest.mark.asyncio
async def test_collector_persists_in_adapter_sequence_order() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "source_identity": "adapter-A",
                "after_sequence": 0,
                "oldest_sequence": 1,
                "latest_sequence": 2,
                "overflow_detected": False,
                "event_count": 2,
                "events": [
                    {
                        "SchemaVersion": "0.1",
                        "SourceIdentity": "adapter-A",
                        "EventType": "FUTURES_TRADE_RAW",
                        "Symbol": "A016C000",
                        "RealType": "선물시세",
                        "AdapterSequence": 1,
                        "ReceivedAt": "2026-09-24T10:00:00+00:00",
                        "Fields": {"20": "190000", "15": "+1"},
                        "SourceVerification": "VERIFIED_DIRECT_FID_REGISTRY",
                        "ExecutionEnabled": False,
                    },
                    {
                        "SchemaVersion": "0.1",
                        "SourceIdentity": "adapter-A",
                        "EventType": "FUTURES_ORDERBOOK_RAW",
                        "Symbol": "A016C000",
                        "RealType": "선물호가잔량",
                        "AdapterSequence": 2,
                        "ReceivedAt": "2026-09-24T10:00:00+00:00",
                        "Fields": {"21": "190000", "41": "1128.50"},
                        "SourceVerification": "VERIFIED_DIRECT_FID_REGISTRY",
                        "ExecutionEnabled": False,
                    },
                ],
            },
        )

    captures = []
    async def submit(capture, *, source_cursor):
        captures.append((capture, source_cursor))
        return StorageAck("PERSISTED", capture.capture_id, len(captures), "TEST")

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as http:
        collector = OpenApiFuturesCollector(
            client=OpenApiWindowsClient(client=http),
            storage_submitter=submit,
            session_id="s",
            source_identity="adapter-A",
        )
        result = await collector.poll_once()
        assert result.persisted_count == 2
        assert result.latest_sequence == 2
        assert result.continuity_status == "CONTIGUOUS"
        assert [item[0].collector_sequence for item in captures] == [1, 2]
        assert [
            (item[1].source_identity, item[1].expected_previous_sequence, item[1].adapter_sequence)
            for item in captures
        ] == [("adapter-A", 0, 1), ("adapter-A", 1, 2)]
        assert collector.last_persisted_sequence == 2


@pytest.mark.asyncio
async def test_collector_marks_reset_required_on_adapter_buffer_overflow() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "source_identity": "adapter-A",
                "after_sequence": 1,
                "oldest_sequence": 100,
                "latest_sequence": 100,
                "overflow_detected": True,
                "event_count": 1,
                "events": [{
                    "SchemaVersion": "0.1",
                    "SourceIdentity": "adapter-A",
                    "EventType": "FUTURES_TRADE_RAW",
                    "Symbol": "A016C000",
                    "RealType": "선물시세",
                    "AdapterSequence": 100,
                    "ReceivedAt": "2026-09-24T10:00:00+00:00",
                    "Fields": {"20": "190000", "15": "+1"},
                    "SourceVerification": "VERIFIED_DIRECT_FID_REGISTRY",
                    "ExecutionEnabled": False,
                }],
            },
        )

    async def submit(capture):
        return StorageAck("PERSISTED", capture.capture_id, 1, "TEST")

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as http:
        collector = OpenApiFuturesCollector(
            client=OpenApiWindowsClient(client=http),
            storage_submitter=submit,
            session_id="s",
            start_after_sequence=1,
            source_identity="adapter-A",
        )
        result = await collector.poll_once()
        assert result.overflow_detected is True
        assert result.continuity_status == "RESET_REQUIRED"
        assert collector.last_persisted_sequence == 1


@pytest.mark.asyncio
async def test_collector_rejects_non_contiguous_sequence_and_event_count_mismatch() -> None:
    payload = {
        "source_identity": "adapter-A",
        "after_sequence": 0,
        "oldest_sequence": 1,
        "latest_sequence": 3,
        "overflow_detected": False,
        "event_count": 2,
        "events": [
            {
                "SchemaVersion": "0.1",
                "SourceIdentity": "adapter-A",
                "EventType": "FUTURES_TRADE_RAW",
                "Symbol": "A016C000",
                "RealType": "선물시세",
                "AdapterSequence": 1,
                "ReceivedAt": "2026-09-24T10:00:00+00:00",
                "Fields": {"20": "190000"},
                "SourceVerification": "VERIFIED_DIRECT_FID_REGISTRY",
                "ExecutionEnabled": False,
            },
            {
                "SchemaVersion": "0.1",
                "SourceIdentity": "adapter-A",
                "EventType": "FUTURES_TRADE_RAW",
                "Symbol": "A016C000",
                "RealType": "선물시세",
                "AdapterSequence": 3,
                "ReceivedAt": "2026-09-24T10:00:00+00:00",
                "Fields": {"20": "190000"},
                "SourceVerification": "VERIFIED_DIRECT_FID_REGISTRY",
                "ExecutionEnabled": False,
            },
        ],
    }
    async def submit(capture):
        return StorageAck("PERSISTED", capture.capture_id, 1, "TEST")

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload))
    ) as http:
        collector = OpenApiFuturesCollector(
            client=OpenApiWindowsClient(client=http),
            storage_submitter=submit,
            session_id="s",
            source_identity="adapter-A",
        )
        result = await collector.poll_once()
        assert result.continuity_status == "RESET_REQUIRED"
        assert result.persisted_count == 0
        assert collector.last_persisted_sequence == 0

    payload["events"] = payload["events"][:1]
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload))
    ) as http:
        collector = OpenApiFuturesCollector(
            client=OpenApiWindowsClient(client=http),
            storage_submitter=submit,
            session_id="s",
            source_identity="adapter-A",
        )
        result = await collector.poll_once()
        assert result.continuity_status == "RESET_REQUIRED"
        assert result.persisted_count == 0
        assert collector.last_persisted_sequence == 0



@pytest.mark.asyncio
async def test_collector_rejects_adapter_epoch_mismatch_before_persisting() -> None:
    payload = {
        "source_identity": "adapter-B",
        "after_sequence": 0,
        "oldest_sequence": 1,
        "latest_sequence": 1,
        "overflow_detected": False,
        "event_count": 1,
        "events": [{
            "SchemaVersion": "0.1",
            "SourceIdentity": "adapter-B",
            "EventType": "FUTURES_TRADE_RAW",
            "Symbol": "A016C000",
            "RealType": "선물시세",
            "AdapterSequence": 1,
            "ReceivedAt": "2026-09-24T10:00:00+00:00",
            "Fields": {"20": "190000", "15": "+1"},
            "SourceVerification": "VERIFIED_DIRECT_FID_REGISTRY",
            "ExecutionEnabled": False,
        }],
    }
    submitted = []

    async def submit(capture, *, source_cursor):
        submitted.append(capture)
        return StorageAck("PERSISTED", capture.capture_id, 1, "TEST")

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload))
    ) as http:
        collector = OpenApiFuturesCollector(
            client=OpenApiWindowsClient(client=http),
            storage_submitter=submit,
            session_id="s",
            source_identity="adapter-A",
        )
        result = await collector.poll_once()

    assert result.continuity_status == "RESET_REQUIRED"
    assert result.persisted_count == 0
    assert collector.last_persisted_sequence == 0
    assert submitted == []
