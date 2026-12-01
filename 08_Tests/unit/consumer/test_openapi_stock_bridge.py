import asyncio
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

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
            "20": hhmmss, "10": "-20800", "11": "-50", "12": "-0.24",
            "15": "+82", "13": "30379732", "14": "632640",
            "16": "-20700", "17": "-20900", "18": "-20500",
            "25": "5", "27": "-20900", "28": "-20700",
            "290": "장중", "9081": "KRX",
        },
        "SourceVerification": "PENDING_DIRECT_RUNTIME",
        "ExecutionEnabled": False,
    }


def stock_book_event(seq: int = 2) -> dict:
    received_at, hhmmss = _received_at_and_hhmmss()
    fields = {"21": hhmmss, "41": "-20900", "61": "100", "81": "1",
              "51": "-20700", "71": "200", "91": "-1",
              "121": "12622527", "125": "14453430", "13": "30379650",
              "129": "50.1", "139": "49.9"}
    return {
        "SchemaVersion": "0.1", "EventType": "STOCK_ORDERBOOK_RAW",
        "Symbol": "005930", "RealType": "주식호가잔량",
        "AdapterSequence": seq, "ReceivedAt": received_at, "Fields": fields,
        "SourceVerification": "PENDING_DIRECT_RUNTIME", "ExecutionEnabled": False,
    }


def test_normalize_stock_adapter_events_preserves_pending_verification_gate():
    trade = normalize_stock_adapter_event(stock_trade_event())
    book = normalize_stock_adapter_event(stock_book_event())

    assert trade["event_type"] == "TRADE_PRINT"
    assert trade["source_endpoint"] == "0B"
    assert trade["payload"]["trade"]["current_price_krw"] == 20800
    assert trade["data_quality"] == "PARTIAL"
    assert trade["quality_report"]["gate_action"] == "DEGRADED"
    assert trade["lineage"]["collector_id"] == "consumer-openapi-stock-bridge"

    assert book["event_type"] == "ORDERBOOK_SNAPSHOT"
    assert book["source_endpoint"] == "0D"
    assert book["payload"]["levels"][0]["bid"]["price_krw"] == 20700
    assert book["payload"]["levels"][0]["ask"]["price_krw"] == 20900
    assert book["quality_report"]["gate_action"] == "DEGRADED"


def test_normalize_stock_adapter_event_rejects_unsupported_or_mismatched_types():
    unsupported_event_type = stock_trade_event()
    unsupported_event_type["EventType"] = "UNSUPPORTED_STOCK_RAW"
    with pytest.raises(ValueError, match="unsupported stock Adapter event type"):
        normalize_stock_adapter_event(unsupported_event_type)

    mismatched_trade_real_type = stock_trade_event()
    mismatched_trade_real_type["RealType"] = "주식호가잔량"
    with pytest.raises(ValueError, match="unsupported stock Adapter event type"):
        normalize_stock_adapter_event(mismatched_trade_real_type)

    mismatched_book_event_type = stock_book_event()
    mismatched_book_event_type["EventType"] = "STOCK_TRADE_RAW"
    with pytest.raises(ValueError, match="unsupported stock Adapter event type"):
        normalize_stock_adapter_event(mismatched_book_event_type)


def test_stock_bridge_polls_adapter_and_ingests_quality_enriched_events():
    async def scenario():
        runtime = ConsumerRuntime()
        calls = {"count": 0}
        events = [stock_trade_event(1), stock_book_event(2)]

        def fetch(url: str, timeout: float) -> dict:
            calls["count"] += 1
            if calls["count"] == 1:
                return {"latest_sequence": 0, "oldest_sequence": None,
                        "events": [], "overflow_detected": False}
            return {"latest_sequence": 2, "oldest_sequence": 1,
                    "events": events, "overflow_detected": False}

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


def test_stock_bridge_overflow_with_empty_events_latches_discontinuity():
    async def scenario():
        runtime = ConsumerRuntime()
        calls = {"count": 0}

        def fetch(url: str, timeout: float) -> dict:
            calls["count"] += 1
            if calls["count"] == 1:
                return {"latest_sequence": 10, "oldest_sequence": 11,
                        "events": [], "overflow_detected": False}
            if calls["count"] == 2:
                return {"latest_sequence": 10, "oldest_sequence": 11,
                        "events": [], "overflow_detected": False}
            if calls["count"] == 3:
                return {"latest_sequence": 20, "oldest_sequence": 19,
                        "events": [], "overflow_detected": True}
            return {"latest_sequence": 21, "oldest_sequence": 21,
                    "events": [stock_trade_event(21)], "overflow_detected": False}

        bridge = OpenApiStockConsumerBridge(runtime, fetch_json=fetch)
        await bridge.initialize_cursor()
        assert await bridge.poll_once() == 0
        assert bridge.diagnostics()["continuity_status"] == "CONTIGUOUS"

        assert await bridge.poll_once() == 0
        assert bridge.diagnostics()["continuity_status"] == "RESET_REQUIRED"
        assert bridge.diagnostics()["overflow_detected"] is True

        await bridge.poll_once()
        assert bridge.diagnostics()["continuity_status"] == "RESET_REQUIRED"
        quality = runtime.quality_state(asset="stock", symbol="005930")
        assert quality["events"][0]["continuity_status"] == "RESET_REQUIRED"
        assert quality["events"][0]["gate_action"] == "DEGRADED"

    asyncio.run(scenario())


def test_stock_bridge_initialization_replay_policy_starts_at_oldest_minus_one():
    async def scenario():
        def fetch(url: str, timeout: float) -> dict:
            return {"oldest_sequence": 5, "latest_sequence": 10,
                    "events": [{"AdapterSequence": 5}], "overflow_detected": False}
        bridge = OpenApiStockConsumerBridge(
            ConsumerRuntime(), fetch_json=fetch, replay_retained_events=True
        )
        await bridge.initialize_cursor()
        assert bridge.cursor == 4
        assert bridge.diagnostics()["ingress"] == "WINDOWS_ADAPTER_LOCAL_HTTP"
        assert bridge.diagnostics()["upstream"] == "KIWOOM_OPENAPI_PLUS_OCX"
        assert bridge.continuity_status == "CONTIGUOUS"
        assert bridge.diagnostics()["replay_retained_events"] is True

    asyncio.run(scenario())


def test_stock_bridge_initialization_default_intentionally_starts_at_latest():
    async def scenario():
        def fetch(url: str, timeout: float) -> dict:
            return {"oldest_sequence": 5, "latest_sequence": 10,
                    "events": [], "overflow_detected": False}
        bridge = OpenApiStockConsumerBridge(ConsumerRuntime(), fetch_json=fetch)
        await bridge.initialize_cursor()
        assert bridge.cursor == 10
        assert bridge.diagnostics()["replay_retained_events"] is False

    asyncio.run(scenario())


def test_stock_bridge_does_not_advance_cursor_when_normalization_fails():
    async def scenario():
        bad = stock_trade_event(1)
        bad["Fields"] = {}
        calls = {"count": 0}

        def fetch(url: str, timeout: float) -> dict:
            calls["count"] += 1
            if calls["count"] == 1:
                return {"oldest_sequence": None, "latest_sequence": 0,
                        "events": [], "overflow_detected": False}
            return {"oldest_sequence": 1, "latest_sequence": 1,
                    "events": [bad], "overflow_detected": False}

        bridge = OpenApiStockConsumerBridge(ConsumerRuntime(), fetch_json=fetch)
        await bridge.initialize_cursor()
        assert await bridge.poll_once() == 0
        assert bridge.cursor == 0
        assert bridge.malformed == 1
        assert bridge.errors == 1
        assert bridge.blocked_event is True
        assert bridge.blocked_sequence == 1
        assert bridge.diagnostics()["last_error"] == "event_normalization:RealtimeNormalizationError"
        assert await bridge.poll_once() == 0  # no hot retry loop
        assert bridge.errors == 1
        assert bridge.retry_blocked_event() == 1

    asyncio.run(scenario())


def test_stock_bridge_does_not_advance_cursor_when_runtime_ingest_raises():
    async def scenario():
        class RaisingRuntime:
            async def ingest_event(self, event):
                raise RuntimeError("synthetic failure")

        calls = {"count": 0}
        event = stock_trade_event(7)

        def fetch(url: str, timeout: float) -> dict:
            calls["count"] += 1
            if calls["count"] == 1:
                return {"oldest_sequence": None, "latest_sequence": 0,
                        "events": [], "overflow_detected": False}
            return {"oldest_sequence": 7, "latest_sequence": 7,
                    "events": [event], "overflow_detected": False}

        bridge = OpenApiStockConsumerBridge(RaisingRuntime(), fetch_json=fetch)  # type: ignore[arg-type]
        await bridge.initialize_cursor()
        assert await bridge.poll_once() == 0
        assert bridge.cursor == 0
        assert bridge.errors == 1
        assert bridge.blocked_event is True
        assert bridge.blocked_sequence == 7
        assert bridge.diagnostics()["last_error"] == "runtime_ingest:RuntimeError"
        assert await bridge.poll_once() == 0
        assert bridge.errors == 1
        assert bridge.retry_blocked_event() == 7

    asyncio.run(scenario())


def test_stock_bridge_tracks_runtime_rejections_and_moves_cursor_past_them():
    async def scenario():
        class RejectingRuntime:
            async def ingest_event(self, event):
                return False

        event = stock_trade_event(9)
        calls = {"count": 0}

        def fetch(url: str, timeout: float) -> dict:
            calls["count"] += 1
            if calls["count"] == 1:
                return {"oldest_sequence": None, "latest_sequence": 0,
                        "events": [], "overflow_detected": False}
            return {"oldest_sequence": 9, "latest_sequence": 9,
                    "events": [event], "overflow_detected": False}

        bridge = OpenApiStockConsumerBridge(RejectingRuntime(), fetch_json=fetch)  # type: ignore[arg-type]
        await bridge.initialize_cursor()
        assert await bridge.poll_once() == 0
        assert bridge.cursor == 9
        assert bridge.rejected == 1

    asyncio.run(scenario())


def test_stock_bridge_duplicate_sequence_is_rejected_without_reingestion():
    async def scenario():
        calls = {"count": 0}
        event = stock_trade_event(3)

        def fetch(url: str, timeout: float) -> dict:
            calls["count"] += 1
            if calls["count"] == 1:
                return {"oldest_sequence": None, "latest_sequence": 0,
                        "events": [], "overflow_detected": False}
            return {"oldest_sequence": 3, "latest_sequence": 3,
                    "events": [event], "overflow_detected": False}

        runtime = ConsumerRuntime()
        bridge = OpenApiStockConsumerBridge(runtime, fetch_json=fetch)
        await bridge.initialize_cursor()
        await bridge.poll_once()
        cursor_after_first = bridge.cursor
        # Same response is deliberately repeated by the fake adapter.
        await bridge.poll_once()
        assert bridge.cursor == cursor_after_first
        assert bridge.rejected >= 1

    asyncio.run(scenario())


def test_stock_bridge_rejects_out_of_order_event_without_cursor_regression():
    async def scenario():
        calls = {"count": 0}
        batches = [
            [stock_trade_event(1), stock_trade_event(2), stock_trade_event(3)],
            [stock_trade_event(2), stock_trade_event(4)],
        ]

        class CountingRuntime:
            def __init__(self):
                self.sequences = []

            async def ingest_event(self, event):
                self.sequences.append(event["lineage"]["store_sequence"])
                return True

        def fetch(url: str, timeout: float) -> dict:
            calls["count"] += 1
            if calls["count"] == 1:
                return {
                    "oldest_sequence": None,
                    "latest_sequence": 0,
                    "events": [],
                    "overflow_detected": False,
                }
            batch = batches[min(calls["count"] - 2, len(batches) - 1)]
            return {
                "oldest_sequence": 1,
                "latest_sequence": 4,
                "events": batch,
                "overflow_detected": False,
            }

        runtime = CountingRuntime()
        bridge = OpenApiStockConsumerBridge(runtime, fetch_json=fetch)
        await bridge.initialize_cursor()

        assert await bridge.poll_once() == 3
        assert bridge.cursor == 3
        assert runtime.sequences == [1, 2, 3]

        # Sequence 2 is strictly older than cursor 3 (not an exact duplicate).
        # It must be rejected without re-ingestion or cursor regression; sequence 4
        # in the same batch must still be processed under the existing policy.
        assert await bridge.poll_once() == 1
        assert bridge.cursor == 4
        assert runtime.sequences == [1, 2, 3, 4]
        assert bridge.rejected == 1
        assert bridge.sequence_gap_detected is False
        assert bridge.continuity_status == "CONTIGUOUS"

    asyncio.run(scenario())


def test_stock_bridge_records_fetch_error_and_retains_cursor():
    async def scenario():
        calls = {"count": 0}

        def fetch(url: str, timeout: float) -> dict:
            calls["count"] += 1
            if calls["count"] == 1:
                return {"oldest_sequence": None, "latest_sequence": 0,
                        "events": [], "overflow_detected": False}
            raise OSError("synthetic adapter unavailable")

        bridge = OpenApiStockConsumerBridge(ConsumerRuntime(), fetch_json=fetch)
        await bridge.initialize_cursor()
        with pytest.raises(OSError, match="synthetic adapter unavailable"):
            await bridge.poll_once()
        assert bridge.cursor == 0
        assert bridge.errors == 1
        assert bridge.last_error == "poll:OSError"

    asyncio.run(scenario())


def test_stock_bridge_cursor_initialization_preserves_overflow_warning():
    async def scenario():
        def fetch(url: str, timeout: float) -> dict:
            return {"oldest_sequence": 100, "latest_sequence": 200,
                    "events": [], "overflow_detected": True}
        bridge = OpenApiStockConsumerBridge(
            ConsumerRuntime(), fetch_json=fetch, replay_retained_events=True
        )
        await bridge.initialize_cursor()
        assert bridge.cursor == 99
        assert bridge.continuity_status == "RESET_REQUIRED"

    asyncio.run(scenario())



def test_stock_bridge_detects_sequence_gap_even_without_overflow_flag():
    async def scenario():
        event = stock_trade_event(2)

        def fetch(url: str, timeout: float) -> dict:
            if url.endswith("after_sequence=0&limit=1"):
                return {"oldest_sequence": 2, "latest_sequence": 2,
                        "events": [], "overflow_detected": False}
            return {"oldest_sequence": 2, "latest_sequence": 2,
                    "events": [event], "overflow_detected": False}

        runtime = ConsumerRuntime()
        bridge = OpenApiStockConsumerBridge(runtime, fetch_json=fetch)
        await bridge.initialize_cursor()
        bridge.cursor = 0
        # Assert the continuity diagnostics, not the DQ acceptance decision:
        # the runtime may accept the event while retaining RESET_REQUIRED.
        await bridge.poll_once()
        assert bridge.diagnostics()["sequence_gap_detected"] is True
        assert bridge.diagnostics()["continuity_status"] == "RESET_REQUIRED"
        quality = runtime.quality_state(asset="stock", symbol="005930")
        assert quality["events"][0]["continuity_status"] == "RESET_REQUIRED"

    asyncio.run(scenario())
