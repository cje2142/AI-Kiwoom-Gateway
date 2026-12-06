import httpx
import pytest

from ai_kiwoom_gateway.openapi_windows.client import OpenApiWindowsClient


@pytest.mark.asyncio
async def test_events_after_accepts_read_only_adapter_events() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["after_sequence"] == "10"
        return httpx.Response(
            200,
            json={
                "source_identity": "install-a/epoch-a",
                "after_sequence": 10,
                "oldest_sequence": 8,
                "latest_sequence": 12,
                "overflow_detected": False,
                "event_count": 2,
                "events": [
                    {
                        "SchemaVersion": "0.1",
                        "SourceIdentity": "install-a/epoch-a",
                        "EventType": "FUTURES_TRADE_RAW",
                        "Symbol": "A016C000",
                        "RealType": "선물시세",
                        "AdapterSequence": 11,
                        "ReceivedAt": "2026-09-24T10:00:00+00:00",
                        "Fields": {"20": "190000", "15": "+3"},
                        "SourceVerification": "VERIFIED_DIRECT_FID_REGISTRY",
                        "ExecutionEnabled": False,
                    },
                    {
                        "SchemaVersion": "0.1",
                        "SourceIdentity": "install-a/epoch-a",
                        "EventType": "FUTURES_ORDERBOOK_RAW",
                        "Symbol": "A016C000",
                        "RealType": "선물호가잔량",
                        "AdapterSequence": 12,
                        "ReceivedAt": "2026-09-24T10:00:00+00:00",
                        "Fields": {"21": "190000", "41": "1128.50"},
                        "SourceVerification": "VERIFIED_DIRECT_FID_REGISTRY",
                        "ExecutionEnabled": False,
                    },
                ],
            },
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as http:
        client = OpenApiWindowsClient(client=http)
        batch = await client.events_after(10)
        assert len(batch.events) == 2
        assert batch.latest_sequence == 12
        assert batch.source_identity == "install-a/epoch-a"
        assert batch.overflow_detected is False


def test_client_rejects_remote_base_url() -> None:
    with pytest.raises(ValueError, match="localhost"):
        OpenApiWindowsClient(base_url="http://192.168.0.10:18765")



@pytest.mark.asyncio
async def test_events_after_rejects_missing_source_identity() -> None:
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json={
                    "after_sequence": 0,
                    "oldest_sequence": None,
                    "latest_sequence": None,
                    "overflow_detected": False,
                    "event_count": 0,
                    "events": [],
                },
            )
        )
    ) as http:
        client = OpenApiWindowsClient(client=http)
        with pytest.raises(ValueError, match="source_identity"):
            await client.events_after(0)



@pytest.mark.asyncio
async def test_events_after_rejects_event_identity_not_matching_batch() -> None:
    payload = {
        "source_identity": "install-a/epoch-a",
        "after_sequence": 0,
        "oldest_sequence": 1,
        "latest_sequence": 1,
        "overflow_detected": False,
        "event_count": 1,
        "events": [{
            "SchemaVersion": "0.1",
            "SourceIdentity": "install-a/epoch-b",
            "EventType": "FUTURES_TRADE_RAW",
            "Symbol": "A016C000",
            "RealType": "선물시세",
            "AdapterSequence": 1,
            "ReceivedAt": "2026-09-24T10:00:00+00:00",
            "Fields": {"20": "190000"},
            "SourceVerification": "VERIFIED_DIRECT_FID_REGISTRY",
            "ExecutionEnabled": False,
        }],
    }
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload))
    ) as http:
        client = OpenApiWindowsClient(client=http)
        with pytest.raises(ValueError, match="does not match"):
            await client.events_after(0)
