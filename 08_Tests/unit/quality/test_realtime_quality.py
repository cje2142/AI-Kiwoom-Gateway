from copy import deepcopy

from ai_kiwoom_gateway.quality.realtime_0b import evaluate_0b_candidate
from ai_kiwoom_gateway.quality.realtime_0d import evaluate_0d_candidate


def _candidate(endpoint: str, event_type: str, *, source_time: str, received_at: str):
    return {
        "candidate_id": "c",
        "source": "KIWOOM",
        "source_channel": "KIWOOM_REST",
        "source_endpoint": endpoint,
        "transport": "WEBSOCKET",
        "event_type": event_type,
        "asset_class": "KOREAN_EQUITY",
        "symbol": "005930",
        "market": "KRX",
        "source_time": source_time,
        "source_time_quality": "DERIVED_DATE",
        "received_at": received_at,
        "lineage": {"capture_id": "cap"},
        "normalization": {"status": "OK"},
        "payload": {"price_sign_semantics": "PENDING_DIRECT_RUNTIME"},
    }


def test_0b_pending_runtime_is_partial_degraded() -> None:
    c = _candidate(
        "0B", "TRADE_PRINT",
        source_time="2026-09-24T10:00:00+09:00",
        received_at="2026-09-24T10:00:01+09:00",
    )
    result = evaluate_0b_candidate(c, continuity_status="CONTIGUOUS")
    assert result.data_quality == "PARTIAL"
    assert result.quality_report["gate_action"] == "DEGRADED"


def test_0b_direct_runtime_can_verify_after_price_semantics_verified() -> None:
    c = _candidate(
        "0B", "TRADE_PRINT",
        source_time="2026-09-24T10:00:00+09:00",
        received_at="2026-09-24T10:00:01+09:00",
    )
    c["payload"]["price_sign_semantics"] = "VERIFIED_DIRECTION_PREFIX"
    result = evaluate_0b_candidate(
        c,
        source_verification="DIRECT_RUNTIME",
        continuity_status="CONTIGUOUS",
    )
    assert result.data_quality == "VERIFIED"
    assert result.quality_report["gate_action"] == "ACCEPT"


def test_0d_five_second_delivery_latency_is_stale_degraded() -> None:
    c = _candidate(
        "0D", "ORDERBOOK_SNAPSHOT",
        source_time="2026-09-24T10:00:00+09:00",
        received_at="2026-09-24T10:00:05+09:00",
    )
    result = evaluate_0d_candidate(c, continuity_status="CONTIGUOUS")
    assert result.data_quality == "STALE"
    assert result.quality_report["gate_action"] == "DEGRADED"


def test_0d_eleven_second_delivery_latency_is_stale_blocked() -> None:
    c = _candidate(
        "0D", "ORDERBOOK_SNAPSHOT",
        source_time="2026-09-24T10:00:00+09:00",
        received_at="2026-09-24T10:00:11+09:00",
    )
    result = evaluate_0d_candidate(c, continuity_status="CONTIGUOUS")
    assert result.data_quality == "STALE"
    assert result.quality_report["gate_action"] == "BLOCK"


def test_future_source_time_is_invalid() -> None:
    c = _candidate(
        "0B", "TRADE_PRINT",
        source_time="2026-09-24T10:00:20+09:00",
        received_at="2026-09-24T10:00:00+09:00",
    )
    result = evaluate_0b_candidate(c, continuity_status="CONTIGUOUS")
    assert result.data_quality == "INVALID"
    assert result.quality_report["gate_action"] == "BLOCK"


def test_reset_required_prevents_direct_verified_accept() -> None:
    c = _candidate(
        "0D", "ORDERBOOK_SNAPSHOT",
        source_time="2026-09-24T10:00:00+09:00",
        received_at="2026-09-24T10:00:01+09:00",
    )
    c["payload"]["price_sign_semantics"] = "VERIFIED_DIRECTION_PREFIX"
    result = evaluate_0d_candidate(
        c,
        source_verification="DIRECT_RUNTIME",
        continuity_status="RESET_REQUIRED",
    )
    assert result.data_quality == "PARTIAL"
    assert result.quality_report["gate_action"] == "DEGRADED"


def test_reset_required_degrades_even_when_source_is_direct_runtime_verified() -> None:
    c = _candidate(
        "0B", "TRADE_PRINT",
        source_time="2026-09-24T10:00:00+09:00",
        received_at="2026-09-24T10:00:01+09:00",
    )
    c["payload"]["price_sign_semantics"] = "VERIFIED_DIRECTION_PREFIX"
    result = evaluate_0b_candidate(
        c,
        source_verification="DIRECT_RUNTIME",
        continuity_status="RESET_REQUIRED",
    )
    assert result.data_quality == "PARTIAL"
    assert result.quality_report["gate_action"] == "DEGRADED"
    assert {
        "code": "SEQUENTIAL_FEATURE_RESET_REQUIRED",
        "severity": "WARNING",
    } in result.quality_report["anomalies"]


def test_sequence_gap_does_not_allow_direct_verified_accept() -> None:
    c = _candidate(
        "0D", "ORDERBOOK_SNAPSHOT",
        source_time="2026-09-24T10:00:00+09:00",
        received_at="2026-09-24T10:00:01+09:00",
    )
    c["payload"]["price_sign_semantics"] = "VERIFIED_DIRECTION_PREFIX"
    result = evaluate_0d_candidate(
        c,
        source_verification="DIRECT_RUNTIME",
        continuity_status="GAP_DETECTED",
    )
    assert result.data_quality == "PARTIAL"
    assert result.quality_report["gate_action"] == "DEGRADED"
    assert result.quality_report["continuity_status"] == "GAP_DETECTED"
