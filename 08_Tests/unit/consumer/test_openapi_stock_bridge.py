import asyncio
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from ai_kiwoom_gateway.consumer.openapi_stock_bridge import (
    OpenApiStockConsumerBridge,
    normalize_stock_adapter_event,
)
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime


SEOUL = ZoneInfo("Asia/Seoul")


def _received_at_and_hhmmss() -> tuple[str, str]:
    now = datetime.now(timezone.utc)
    return now.isoformat(), now.astimezone(SEOUL).strftime("%H%M%S")


def stock_trade_event(seq: int = 1) -> dict:
    received_at, hhmmss = _received_at_and_hhmmss()
    return {
        "SchemaVersion": "0.1",
        "EventType": "STOCK_TRADE_RAW",
        "Symbol": "005930",
        "RealType": "주식체결",
        "AdapterSequence": seq,
        "ReceivedAt": received_at,
        "Fields": {
            "20": hhmmss,
            "10": "-20800",
            "11": "-50",
            "12": "-0.24",
            "15": "+82",
            "13": "30379732",
            "14": "632640",
            "16": "-20700",
            "17": "-20900",
            "18": "-20500",
            "25": "5",
            "27": "-20900",
            "28": "-20700",
            "290": "장중",
            "9081": "KRX",
        },
        "SourceVerification": "VERIFIED_DIRECT_FID_REGISTRY",
        "ExecutionEnabled": False,
    }


def stock_book_event(seq: int = 2) -> dict:
    received_at, hhmmss = _received_at_and_hhmmss()
    return {
        "SchemaVersion": "0.1",
        "EventType": "STOCK_ORDERBOOK_RAW",
        "Symbol": "005930",
        "RealType": "주식호가잔량",
        "AdapterSequence": seq,
        "ReceivedAt": received_at,
        "Fields": {
            "21": hhmmss,
            "41": "-20900",
            "61": "100",
            "81": "1",
            "51": "-20700",
            "71": "200",
            "91": "-1",
            "121": "12622527",
            "125": "14453430",
            "13": "30379650",
            "129": "50.1",
            "139": "49.9",
        },
        "SourceVerification": "VERIFIED_DIRECT_FID_REGISTRY",
        "ExecutionEnabled": False,
    }


def test_normalize_stock_adapter_events_preserves_pending_verification_gate():
    trade = normalize_stock_adapter_event(stock_trade_event())
    book = normalize_stock_adapter_event(stock_book_event())

    assert trade["event_type"] == "TRADE_PRINT"
    assert trade["source_endpoint"] == "0B"
    assert trade["payload"]["trade"]["current_price_krw"] == 20800
    assert trade["data_quality"] == "PARTIAL"
    assert trade["quality_report"]["gate_action"] == "DEGRADED"

    assert book["event_type"] == "ORDERBOOK_SNAPSHOT"
    assert book["source_endpoint"] == "0D"
    assert book["payload"]["levels"][0]["bid"]["price_krw"] == 20700
    assert book["payload"]["levels"][0]["ask"]["price_krw"] == 20900
    assert book["quality_report"]["gate_action"] == "DEGRADED"


def test_stock_bridge_polls_adapter_and_ingests_quality_enriched_events():
    async def scenario():
        runtime = ConsumerRuntime()
        calls = {"count": 0}
        events = [stock_trade_event(1), stock_book_event(2)]

        def fetch(url: str, timeout: float) -> dict:
            calls["count"] += 1
            if calls["count"] == 1:
                return {
                    "latest_sequence": 0,
                    "events": [],
                    "overflow_detected": False,
                }
            return {
                "latest_sequence": 2,
                "events": events,
                "overflow_detected": False,
            }

        bridge = OpenApiStockConsumerBridge(runtime, fetch_json=fetch)
        await bridge.initialize_cursor()
        accepted = await bridge.poll_once()

        snapshot = runtime.stock_snapshot("005930")
        assert accepted == 2
        assert bridge.cursor == 2
        assert bridge.ingested == 2
        assert bridge.errors == 0
        assert snapshot is not None
        assert snapshot["quote"]["last"] == 20800.0
        assert snapshot["quote"]["best_bid"] == 20700.0
        assert snapshot["quote"]["best_ask"] == 20900.0
        assert snapshot["quote"]["spread"] == 200.0

    asyncio.run(scenario())


def test_stock_bridge_marks_overflow_as_reset_required():
    async def scenario():
        runtime = ConsumerRuntime()
        event = stock_trade_event(12)
        calls = {"count": 0}

        def fetch(url: str, timeout: float) -> dict:
            calls["count"] += 1
            if calls["count"] == 1:
                return {"latest_sequence": 0, "events": [], "overflow_detected": False}
            return {"latest_sequence": 12, "events": [event], "overflow_detected": True}

        bridge = OpenApiStockConsumerBridge(runtime, fetch_json=fetch)
        await bridge.initialize_cursor()
        await bridge.poll_once()
        quality = runtime.quality_state(asset="stock", symbol="005930")
        assert quality["events"][0]["continuity_status"] == "RESET_REQUIRED"
        assert quality["events"][0]["gate_action"] == "DEGRADED"

    asyncio.run(scenario())
