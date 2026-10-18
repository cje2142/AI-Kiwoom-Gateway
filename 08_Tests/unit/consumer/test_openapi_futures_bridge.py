import asyncio

from ai_kiwoom_gateway.consumer.openapi_futures_bridge import (
    OpenApiFuturesConsumerBridge,
    normalize_adapter_event,
)
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime


def trade_event(seq=1):
    return {
        "SchemaVersion": "0.1",
        "EventType": "FUTURES_TRADE_RAW",
        "Symbol": "A016C000",
        "RealType": "선물시세",
        "AdapterSequence": seq,
        "ReceivedAt": "2026-10-01T00:03:22.9060019+00:00",
        "Fields": {
            "20": "090322", "10": "-1077.70", "15": "+1", "13": "6055",
            "195": "131340", "196": "0", "27": "-1077.75", "28": "-1077.60",
            "197": "-1071.68", "246": "129238", "247": "131340", "248": "129238",
        },
        "SourceVerification": "VERIFIED_DIRECT_FID_REGISTRY",
        "ExecutionEnabled": False,
    }


def orderbook_event(seq=2):
    return {
        "SchemaVersion": "0.1",
        "EventType": "FUTURES_ORDERBOOK_RAW",
        "Symbol": "A016C000",
        "RealType": "선물호가잔량",
        "AdapterSequence": seq,
        "ReceivedAt": "2026-10-01T00:03:22.9957938+00:00",
        "Fields": {
            "21": "090323", "27": "-1077.65", "28": "-1077.50",
            "41": "-1077.65", "61": "2", "51": "-1077.50", "71": "1",
            "121": "948", "125": "715", "13": "6055",
        },
        "SourceVerification": "VERIFIED_DIRECT_FID_REGISTRY",
        "ExecutionEnabled": False,
    }


def test_normalize_adapter_trade_event():
    event = normalize_adapter_event(trade_event())
    assert event["event_type"] == "FUTURES_TRADE_PRINT"
    assert event["symbol"] == "A016C000"
    assert event["quality_report"]["gate_action"] in {"ACCEPT", "DEGRADE"}


def test_bridge_ingests_events_into_consumer():
    async def scenario():
        runtime = ConsumerRuntime()
        calls = {"n": 0}
        urls = []

        def fetch(url, timeout):
            urls.append(url)
            calls["n"] += 1
            if calls["n"] == 1:
                return {"latest_sequence": 0, "events": [], "overflow_detected": False}
            return {
                "latest_sequence": 2,
                "overflow_detected": False,
                "events": [trade_event(1), orderbook_event(2)],
            }

        bridge = OpenApiFuturesConsumerBridge(runtime, fetch_json=fetch)
        await bridge.initialize_cursor()
        assert urls[0] == "http://127.0.0.1:18765/futures/realtime/events?after_sequence=0&limit=1"
        accepted = await bridge.poll_once()
        assert accepted >= 1
        assert runtime.futures_context("A016C000") is not None
        assert runtime.bundle(asset="futures", symbol="A016C000") is not None

    asyncio.run(scenario())
