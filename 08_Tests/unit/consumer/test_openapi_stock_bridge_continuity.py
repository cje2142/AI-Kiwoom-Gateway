import asyncio
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from ai_kiwoom_gateway.consumer.openapi_stock_bridge import (
    OpenApiStockConsumerBridge,
)
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime


SEOUL = ZoneInfo("Asia/Seoul")


def _event(sequence: int = 1) -> dict:
    now = datetime.now(timezone.utc)
    hhmmss = now.astimezone(SEOUL).strftime("%H%M%S")
    return {
        "SchemaVersion": "0.1",
        "EventType": "STOCK_TRADE_RAW",
        "Symbol": "005930",
        "RealType": "주식체결",
        "AdapterSequence": sequence,
        "ReceivedAt": now.isoformat(),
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


def test_empty_stock_store_initializes_zero_then_ingests_first_sequence():
    async def scenario():
        calls = {"count": 0}

        def fetch(url: str, timeout: float) -> dict:
            calls["count"] += 1
            if calls["count"] == 1:
                return {
                    "oldest_sequence": None,
                    "latest_sequence": None,
                    "events": [],
                    "overflow_detected": False,
                }
            return {
                "oldest_sequence": 1,
                "latest_sequence": 1,
                "events": [_event(1)],
                "overflow_detected": False,
            }

        runtime = ConsumerRuntime()
        bridge = OpenApiStockConsumerBridge(runtime, fetch_json=fetch)
        await bridge.initialize_cursor()
        assert bridge.cursor == 0
        assert bridge.continuity_status == "CONTIGUOUS"
        assert await bridge.poll_once() == 1
        assert bridge.cursor == 1
        assert runtime.stock_snapshot("005930") is not None

    asyncio.run(scenario())


def test_default_startup_skips_retained_events_and_starts_at_tip():
    async def scenario():
        def fetch(url: str, timeout: float) -> dict:
            return {
                "oldest_sequence": 17,
                "latest_sequence": 28,
                "events": [_event(17)],
                "overflow_detected": False,
            }

        bridge = OpenApiStockConsumerBridge(ConsumerRuntime(), fetch_json=fetch)
        await bridge.initialize_cursor()
        assert bridge.cursor == 28
        assert bridge.diagnostics()["replay_retained_events"] is False
        assert bridge.diagnostics()["continuity_status"] == "CONTIGUOUS"

    asyncio.run(scenario())


def test_replay_from_oldest_preserves_overflow_marker_until_reset_policy():
    async def scenario():
        calls = {"count": 0}

        def fetch(url: str, timeout: float) -> dict:
            calls["count"] += 1
            if calls["count"] == 1:
                return {
                    "oldest_sequence": 100,
                    "latest_sequence": 120,
                    "events": [_event(100)],
                    "overflow_detected": True,
                }
            return {
                "oldest_sequence": 100,
                "latest_sequence": 120,
                "events": [_event(100)],
                "overflow_detected": True,
            }

        runtime = ConsumerRuntime()
        bridge = OpenApiStockConsumerBridge(
            runtime,
            fetch_json=fetch,
            replay_retained_events=True,
        )
        await bridge.initialize_cursor()
        assert bridge.cursor == 99
        assert bridge.continuity_status == "RESET_REQUIRED"
        # Since the fetch returns a retained sequence at 100, no gap is fabricated.
        assert await bridge.poll_once() == 1
        assert bridge.cursor == 100
        assert bridge.continuity_status == "RESET_REQUIRED"
        assert bridge.diagnostics()["overflow_detected"] is True
        q = runtime.quality_state(asset="stock", symbol="005930")
        assert q["events"][0]["continuity_status"] == "RESET_REQUIRED"
        assert q["events"][0]["gate_action"] == "DEGRADED"

    asyncio.run(scenario())


def test_gap_event_can_advance_snapshot_under_current_degraded_policy():
    async def scenario():
        calls = {"count": 0}

        def fetch(url: str, timeout: float) -> dict:
            calls["count"] += 1
            if calls["count"] == 1:
                return {
                    "oldest_sequence": None,
                    "latest_sequence": None,
                    "events": [],
                    "overflow_detected": False,
                }
            # Synthetic gap: the first visible event is sequence 4.
            return {
                "oldest_sequence": 4,
                "latest_sequence": 4,
                "events": [_event(4)],
                "overflow_detected": False,
            }

        runtime = ConsumerRuntime()
        bridge = OpenApiStockConsumerBridge(runtime, fetch_json=fetch)
        await bridge.initialize_cursor()
        assert await bridge.poll_once() == 1
        assert bridge.cursor == 4
        assert bridge.sequence_gap_detected is True
        assert bridge.continuity_status == "RESET_REQUIRED"
        assert runtime.stock_snapshot("005930") is not None
        quality = runtime.quality_state(asset="stock", symbol="005930")
        assert quality["events"][0]["gate_action"] == "DEGRADED"
        assert quality["events"][0]["continuity_status"] == "RESET_REQUIRED"

    asyncio.run(scenario())

def test_overflow_with_empty_poll_latches_reset_without_fabricating_event():
    async def scenario():
        calls = {"count": 0}

        def fetch(url: str, timeout: float) -> dict:
            calls["count"] += 1
            if calls["count"] == 1:
                return {
                    "oldest_sequence": None,
                    "latest_sequence": None,
                    "events": [],
                    "overflow_detected": False,
                }
            return {
                "oldest_sequence": None,
                "latest_sequence": 5,
                "events": [],
                "overflow_detected": True,
            }

        runtime = ConsumerRuntime()
        bridge = OpenApiStockConsumerBridge(runtime, fetch_json=fetch)
        await bridge.initialize_cursor()
        assert await bridge.poll_once() == 0
        assert bridge.cursor == 0
        assert bridge.continuity_status == "RESET_REQUIRED"
        assert bridge.diagnostics()["overflow_detected"] is True
        assert bridge.last_error is None
        assert runtime.stock_snapshot("005930") is None
        assert runtime.quality_state(asset="stock", symbol="005930")["events"] == []

    asyncio.run(scenario())


def test_poison_event_blocks_cursor_and_later_events_until_explicit_retry():
    async def scenario():
        calls = {"count": 0}

        def fetch(url: str, timeout: float) -> dict:
            calls["count"] += 1
            if calls["count"] == 1:
                return {
                    "oldest_sequence": None,
                    "latest_sequence": None,
                    "events": [],
                    "overflow_detected": False,
                }
            if calls["count"] == 2:
                poison = _event(1)
                poison["RealType"] = "unexpected-real-type"
                return {
                    "oldest_sequence": 1,
                    "latest_sequence": 2,
                    "events": [poison, _event(2)],
                    "overflow_detected": False,
                }
            return {
                "oldest_sequence": 1,
                "latest_sequence": 2,
                "events": [_event(1), _event(2)],
                "overflow_detected": False,
            }

        runtime = ConsumerRuntime()
        bridge = OpenApiStockConsumerBridge(runtime, fetch_json=fetch)
        await bridge.initialize_cursor()

        assert await bridge.poll_once() == 0
        assert bridge.cursor == 0
        assert bridge.blocked_event is True
        assert bridge.blocked_sequence == 1
        assert runtime.stock_snapshot("005930") is None

        # A later valid response cannot silently skip the poison sequence.
        assert await bridge.poll_once() == 0
        assert bridge.cursor == 0
        assert bridge.blocked_event is True
        assert runtime.stock_snapshot("005930") is None

        assert bridge.retry_blocked_event() == 1
        assert bridge.blocked_event is False
        assert await bridge.poll_once() == 2
        assert bridge.cursor == 2
        assert bridge.ingested == 2
        assert runtime.stock_snapshot("005930") is not None

    asyncio.run(scenario())

