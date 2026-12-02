import asyncio
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from ai_kiwoom_gateway.consumer.openapi_stock_bridge import (
    OpenApiStockConsumerBridge,
    normalize_stock_adapter_event,
)
from ai_kiwoom_gateway.ingress.realtime_source_contract_v02 import IngressContractError
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime

SEOUL = ZoneInfo("Asia/Seoul")


def _received_at_and_hhmmss():
    now = datetime.now(timezone.utc)
    return now.isoformat(), now.astimezone(SEOUL).strftime("%H%M%S")


def stock_trade_event(seq=1):
    received_at, hhmmss = _received_at_and_hhmmss()
    return {
        "SchemaVersion": "0.1", "EventType": "STOCK_TRADE_RAW",
        "Symbol": "005930", "RealType": "주식체결", "AdapterSequence": seq,
        "ReceivedAt": received_at,
        "Fields": {"20": hhmmss, "10": "-20800", "11": "-50", "12": "-0.24",
                   "15": "+82", "13": "30379732", "14": "632640",
                   "16": "-20700", "17": "-20900", "18": "-20500",
                   "25": "5", "27": "-20900", "28": "-20700", "290": "장중", "9081": "KRX"},
        "SourceVerification": "PENDING_DIRECT_RUNTIME", "ExecutionEnabled": False,
    }


def stock_book_event(seq=2):
    received_at, hhmmss = _received_at_and_hhmmss()
    fields = {"21": hhmmss, "41": "-20900", "61": "100", "81": "1",
              "51": "-20700", "71": "200", "91": "-1", "121": "12622527",
              "125": "14453430", "13": "30379650", "129": "50.1", "139": "49.9"}
    for level in range(2, 11):
        fields[str(40 + level)] = str(20900 + level)
        fields[str(60 + level)] = "100"
        fields[str(50 + level)] = str(20700 - level)
        fields[str(70 + level)] = "120"
    return {
        "SchemaVersion": "0.1", "EventType": "STOCK_ORDERBOOK_RAW",
        "Symbol": "005930", "RealType": "주식호가잔량", "AdapterSequence": seq,
        "ReceivedAt": received_at, "Fields": fields,
        "SourceVerification": "PENDING_DIRECT_RUNTIME", "ExecutionEnabled": False,
    }


def test_bridge_wires_versioned_identity_for_0b_and_0d_and_preserves_v01_fields():
    trade = normalize_stock_adapter_event(stock_trade_event(1))
    book = normalize_stock_adapter_event(stock_book_event(2))
    for event, endpoint, kind, seq in (
        (trade, "0B", "TRADE_PRINT", 1), (book, "0D", "ORDERBOOK_SNAPSHOT", 2)
    ):
        assert event["source_endpoint"] == endpoint
        assert event["event_type"] == kind
        assert event["lineage"]["store_sequence"] == seq
        assert event["source_channel"] == "KIWOOM_REST"
        assert event["transport"] == "WEBSOCKET"
        assert event["ingress_identity"]["upstream"] == "KIWOOM_OPENAPI_PLUS_OCX"
        assert event["ingress_identity"]["ingress"] == "WINDOWS_ADAPTER_LOCAL_HTTP"
        assert event["ingress_contract_verification"]["runtime_source_verification"] == "PENDING_DIRECT_RUNTIME"
        assert event["quality_report"]["source_verification"] == "PENDING_DIRECT_RUNTIME"
        assert event["data_quality"] == "PARTIAL"
        assert event["quality_report"]["gate_action"] == "DEGRADED"


def test_bridge_fails_closed_before_normalizer_on_missing_ingress_identity_metadata():
    event = stock_trade_event(1)
    event["AdapterSequence"] = True
    with pytest.raises(IngressContractError, match="positive integer"):
        normalize_stock_adapter_event(event)

    event = stock_trade_event(1)
    del event["Fields"]["20"]
    with pytest.raises(IngressContractError, match="clock FID"):
        normalize_stock_adapter_event(event)


def test_bridge_fails_closed_when_candidate_projection_does_not_match_adapter_envelope(monkeypatch):
    import ai_kiwoom_gateway.consumer.openapi_stock_bridge as module
    original = module.normalize_0b_record

    def mismatch(record, *, normalized_at=None):
        candidate = original(record, normalized_at=normalized_at)
        candidate["lineage"] = dict(candidate["lineage"])
        candidate["lineage"]["store_sequence"] += 1
        return candidate

    monkeypatch.setattr(module, "normalize_0b_record", mismatch)
    with pytest.raises(IngressContractError, match="sequence differs"):
        normalize_stock_adapter_event(stock_trade_event(7))


def test_bridge_poll_ingests_event_with_ingress_identity_and_keeps_quality_pending():
    async def scenario():
        runtime = ConsumerRuntime()
        event = stock_trade_event(1)

        def fetch(url, timeout):
            if url.rsplit("?", 1)[-1] == "after_sequence=0&limit=1":
                return {"latest_sequence": 0, "oldest_sequence": None, "events": [], "overflow_detected": False}
            return {"latest_sequence": 1, "oldest_sequence": 1, "events": [event], "overflow_detected": False}

        bridge = OpenApiStockConsumerBridge(runtime, fetch_json=fetch)
        await bridge.initialize_cursor()
        # Test the selected retained event at sequence 1, not the production
        # default-new-start-at-tip behavior.
        bridge.cursor = 0
        assert await bridge.poll_once() == 1
        quality = runtime.quality_state(asset="stock", symbol="005930")
        assert quality["events"][0]["data_quality"] == "PARTIAL"
        assert quality["events"][0]["gate_action"] == "DEGRADED"
        assert runtime.stock_snapshot("005930") is not None
    asyncio.run(scenario())


def test_0d_partial_normalization_is_not_promoted_by_ingress_contract():
    event = stock_book_event(2)
    # Existing v0.1 normalizer sets PARTIAL when an entire depth level is absent.
    # Remove the complete ask/bid price+quantity pairs from level 10:
    # ask FIDs 50/60 and bid FIDs 70/80.
    for fid in ("50", "60", "70", "80"):
        event["Fields"].pop(fid, None)
    normalized = normalize_stock_adapter_event(event)
    assert normalized["normalization"]["status"] == "PARTIAL"
    assert normalized["ingress_contract_verification"]["runtime_source_verification"] == "PENDING_DIRECT_RUNTIME"
    assert normalized["data_quality"] == "PARTIAL"
    assert normalized["quality_report"]["gate_action"] == "DEGRADED"
