from __future__ import annotations

from datetime import datetime, timezone

import pytest

from ai_kiwoom_gateway.ingress.realtime_source_contract_v02 import (
    IngressContractError,
    build_realtime_ingress_identity,
    verify_legacy_candidate_projection,
)


def _event(event_type: str = "STOCK_TRADE_RAW") -> dict:
    now = datetime.now(timezone.utc).isoformat()
    fields = {"20": "101530", "10": "-1000", "15": "+5", "13": "500"}
    real_type = "주식체결"
    if event_type == "STOCK_ORDERBOOK_RAW":
        fields = {"21": "101530", "41": "-1010", "61": "10", "51": "-1000", "71": "20"}
        real_type = "주식호가잔량"
    return {
        "EventType": event_type,
        "RealType": real_type,
        "Symbol": "005930",
        "AdapterSequence": 17,
        "ReceivedAt": now,
        "Fields": fields,
        "ExecutionEnabled": False,
    }


def _candidate(identity, event_type: str = "TRADE_PRINT") -> dict:
    return {
        "source_endpoint": identity.source_endpoint,
        "event_type": event_type,
        "symbol": identity.symbol,
        "source_channel": "KIWOOM_REST",
        "transport": "WEBSOCKET",
        "received_at": identity.received_at,
        "lineage": {"store_sequence": identity.adapter_sequence},
        "normalization": {"status": "OK", "missing_fields": []},
        "payload": {"price_sign_semantics": "VERIFIED_DIRECTION_PREFIX"},
    }


@pytest.mark.parametrize(
    ("event_type", "expected_endpoint", "expected_canonical"),
    [
        ("STOCK_TRADE_RAW", "0B", "TRADE_PRINT"),
        ("STOCK_ORDERBOOK_RAW", "0D", "ORDERBOOK_SNAPSHOT"),
    ],
)
def test_contract_maps_adapter_event_identity_without_interpreting_fids(
    event_type, expected_endpoint, expected_canonical
):
    identity = build_realtime_ingress_identity(_event(event_type))
    assert identity.source_endpoint == expected_endpoint
    assert identity.event_type == expected_canonical
    assert identity.upstream == "KIWOOM_OPENAPI_PLUS_OCX"
    assert identity.ingress == "WINDOWS_ADAPTER_LOCAL_HTTP"
    assert identity.continuity_scope == "ADAPTER_QUEUE_SEQUENCE_ONLY_NO_PROVIDER_SEQUENCE"


def test_projection_preserves_legacy_v01_identity_and_holds_direct_verification():
    identity = build_realtime_ingress_identity(_event())
    candidate = _candidate(identity)
    projected = verify_legacy_candidate_projection(identity, candidate)
    assert projected["source_channel"] == "KIWOOM_REST"
    assert projected["transport"] == "WEBSOCKET"
    assert projected["ingress_identity"]["upstream"] == "KIWOOM_OPENAPI_PLUS_OCX"
    assert projected["ingress_contract_verification"]["status"] == "STRUCTURE_VERIFIED"
    assert projected["ingress_contract_verification"]["runtime_source_verification"] == "PENDING_DIRECT_RUNTIME"
    assert projected["ingress_contract_verification"]["limitations"]


def test_projection_rejects_sequence_mismatch():
    identity = build_realtime_ingress_identity(_event())
    candidate = _candidate(identity)
    candidate["lineage"]["store_sequence"] += 1
    with pytest.raises(IngressContractError, match="sequence"):
        verify_legacy_candidate_projection(identity, candidate)


def test_contract_rejects_wrong_real_type_and_invalid_identity():
    event = _event()
    event["RealType"] = "주식호가잔량"
    with pytest.raises(IngressContractError, match="RealType"):
        build_realtime_ingress_identity(event)

    event = _event()
    event["AdapterSequence"] = 0
    with pytest.raises(IngressContractError, match="positive"):
        build_realtime_ingress_identity(event)


def test_contract_rejects_naive_timestamp_and_missing_clock():
    event = _event()
    event["ReceivedAt"] = "2026-12-02T10:00:00"
    with pytest.raises(IngressContractError, match="timezone-aware"):
        build_realtime_ingress_identity(event)

    event = _event()
    event["Fields"] = {"10": "100"}
    with pytest.raises(IngressContractError, match="clock"):
        build_realtime_ingress_identity(event)

def test_projection_rejects_malformed_candidate_sequence_and_timestamp():
    identity = build_realtime_ingress_identity(_event())
    candidate = _candidate(identity)
    candidate["lineage"]["store_sequence"] = "not-a-sequence"
    with pytest.raises(IngressContractError, match="sequence"):
        verify_legacy_candidate_projection(identity, candidate)

    candidate = _candidate(identity)
    candidate["received_at"] = "not-a-timestamp"
    with pytest.raises(IngressContractError, match="received_at is invalid"):
        verify_legacy_candidate_projection(identity, candidate)


def test_projection_preserves_partial_normalization_without_promotion():
    identity = build_realtime_ingress_identity(_event("STOCK_ORDERBOOK_RAW"))
    candidate = _candidate(identity, event_type="ORDERBOOK_SNAPSHOT")
    candidate["normalization"] = {
        "status": "PARTIAL",
        "missing_fields": ["49", "69", "89", "59", "79", "99"],
    }
    projected = verify_legacy_candidate_projection(identity, candidate)
    assert projected["normalization"]["status"] == "PARTIAL"
    assert projected["ingress_contract_verification"]["runtime_source_verification"] == "PENDING_DIRECT_RUNTIME"
