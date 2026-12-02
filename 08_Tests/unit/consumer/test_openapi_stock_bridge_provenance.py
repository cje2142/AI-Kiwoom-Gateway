import asyncio
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from ai_kiwoom_gateway.consumer.openapi_stock_bridge import OpenApiStockConsumerBridge
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime


SEOUL = ZoneInfo("Asia/Seoul")


def _event(sequence: int = 1) -> dict:
    now = datetime.now(timezone.utc)
    return {
        "SchemaVersion": "0.1",
        "EventType": "STOCK_TRADE_RAW",
        "Symbol": "005930",
        "RealType": "주식체결",
        "AdapterSequence": sequence,
        "ReceivedAt": now.isoformat(),
        "Fields": {
            "20": now.astimezone(SEOUL).strftime("%H%M%S"),
            "10": "-20800", "11": "-50", "12": "-0.24",
            "15": "+82", "13": "30379732", "14": "632640",
            "16": "-20700", "17": "-20900", "18": "-20500",
            "25": "5", "27": "-20900", "28": "-20700",
            "290": "장중", "9081": "KRX",
        },
        "SourceVerification": "PENDING_DIRECT_RUNTIME",
        "ExecutionEnabled": False,
    }


def _payload(*, oldest=None, latest=None, events=None, overflow=False):
    return {
        "oldest_sequence": oldest,
        "latest_sequence": latest,
        "events": list(events or []),
        "overflow_detected": overflow,
    }


def test_initialization_overflow_records_first_reset_once():
    async def scenario():
        bridge = OpenApiStockConsumerBridge(
            ConsumerRuntime(),
            fetch_json=lambda *_: _payload(oldest=50, latest=100, overflow=True),
        )
        bridge.cursor = 7
        await bridge._initialize_cursor_impl()
        diag = bridge.diagnostics()["provenance"]
        assert diag["transition_count"] == 1
        assert diag["first_reset_required"]["reason"] == "INITIALIZATION_OVERFLOW"
        assert diag["first_reset_required"]["cursor_before"] == 7
        assert diag["transitions"][0]["cursor_before"] == 7
        assert bridge.cursor == 100
        assert diag["transitions"][0]["new_status"] == "RESET_REQUIRED"

    asyncio.run(scenario())


def test_reinitialization_without_overflow_does_not_clear_reset_required():
    async def scenario():
        calls = {"n": 0}

        def fetch(*_):
            calls["n"] += 1
            if calls["n"] == 1:
                return _payload(oldest=10, latest=20, overflow=True)
            return _payload(oldest=21, latest=30, overflow=False)

        bridge = OpenApiStockConsumerBridge(
            ConsumerRuntime(),
            fetch_json=fetch,
        )

        await bridge.initialize_cursor()
        first = bridge.diagnostics()["provenance"]["first_reset_required"]
        assert bridge.continuity_status == "RESET_REQUIRED"
        assert bridge.cursor == 20

        await bridge.initialize_cursor()
        provenance = bridge.diagnostics()["provenance"]

        assert bridge.continuity_status == "RESET_REQUIRED"
        assert provenance["first_reset_required"] == first
        assert provenance["transition_count"] == 1
        assert provenance["transitions"][0]["reason"] == "INITIALIZATION_OVERFLOW"
        assert provenance["transitions"][0]["new_status"] == "RESET_REQUIRED"
        assert bridge.cursor == 30

    asyncio.run(scenario())


def test_poll_overflow_records_first_reset_and_later_flags_do_not_replace_it():
    async def scenario():
        calls = {"n": 0}

        def fetch(*_):
            calls["n"] += 1
            if calls["n"] == 1:
                return _payload(latest=0)
            return _payload(oldest=10, latest=20, overflow=True)

        bridge = OpenApiStockConsumerBridge(ConsumerRuntime(), fetch_json=fetch)
        await bridge._initialize_cursor_impl()
        await bridge.poll_once()
        diag = bridge.diagnostics()["provenance"]
        assert diag["first_reset_required"]["reason"] == "POLL_OVERFLOW"
        first_time = diag["first_reset_required"]["observed_at_utc"]
        await bridge.poll_once()
        assert bridge.diagnostics()["provenance"]["first_reset_required"]["observed_at_utc"] == first_time

    asyncio.run(scenario())


def test_sequence_gap_records_cursor_and_received_sequence():
    async def scenario():
        calls = {"n": 0}

        def fetch(*_):
            calls["n"] += 1
            if calls["n"] == 1:
                return _payload(latest=0)
            return _payload(oldest=5, latest=5, events=[_event(5)])

        bridge = OpenApiStockConsumerBridge(ConsumerRuntime(), fetch_json=fetch)
        await bridge._initialize_cursor_impl()
        await bridge.poll_once()
        first = bridge.diagnostics()["provenance"]["first_reset_required"]
        assert first["reason"] == "SEQUENCE_GAP"
        assert first["cursor_before"] == 0
        assert first["observed_adapter_sequence"] == 5

    asyncio.run(scenario())


def test_blocked_normalization_records_category_without_payload_or_exception_text():
    async def scenario():
        calls = {"n": 0}

        def fetch(*_):
            calls["n"] += 1
            if calls["n"] == 1:
                return _payload(latest=0)
            poison = _event(1)
            poison["RealType"] = "PRIVATE_TEST_DETAIL"
            return _payload(oldest=1, latest=1, events=[poison])

        bridge = OpenApiStockConsumerBridge(ConsumerRuntime(), fetch_json=fetch)
        await bridge._initialize_cursor_impl()
        await bridge.poll_once()
        items = bridge.diagnostics()["provenance"]["blocked_incidents"]
        assert items[-1]["reason"] == "BLOCKED_NORMALIZATION"
        assert "PRIVATE_TEST_DETAIL" not in repr(bridge.diagnostics())

    asyncio.run(scenario())


def test_transition_history_is_bounded_and_reports_truncation():
    bridge = OpenApiStockConsumerBridge(ConsumerRuntime())
    for index in range(70):
        bridge._record_transition(
            "CONTIGUOUS" if index % 2 == 0 else "UNKNOWN",
            f"TEST_{index}",
        )
    provenance = bridge.diagnostics()["provenance"]
    assert len(provenance["transitions"]) == 64
    assert provenance["transition_count"] == 70
    assert provenance["transition_history_dropped"] == 6
    assert provenance["transition_history_truncated"] is True
    assert provenance["oldest_transition_index"] == 7
    assert provenance["newest_transition_index"] == 70


def test_diagnostics_returns_defensive_copies_and_has_no_raw_fields():
    bridge = OpenApiStockConsumerBridge(ConsumerRuntime())
    bridge._record_transition("CONTIGUOUS", "TEST")
    first = bridge.diagnostics()
    first["provenance"]["transitions"][0]["reason"] = "MUTATED"
    first["provenance"]["blocked_incidents"].append({"payload": "bad"})
    second = bridge.diagnostics()
    assert second["provenance"]["transitions"][0]["reason"] == "TEST"
    assert all("Fields" not in str(item) for item in second["provenance"]["transitions"])
    assert second["read_only"] is True
    assert second["execution_enabled"] is False
