from ai_kiwoom_gateway.events.finalizer import finalize_candidate
from ai_kiwoom_gateway.quality.realtime_common import QualityEvaluation


def test_finalizer_is_deterministic_except_publisher_sequence() -> None:
    candidate = {
        "candidate_id": "c1",
        "source": "KIWOOM",
        "source_channel": "KIWOOM_REST",
        "source_endpoint": "0B",
        "transport": "WEBSOCKET",
        "event_type": "TRADE_PRINT",
        "asset_class": "KOREAN_EQUITY",
        "symbol": "005930",
        "market": "KRX",
        "source_time": "2026-09-24T10:00:00+09:00",
        "source_time_quality": "DERIVED_DATE",
        "received_at": "2026-09-24T10:00:01+09:00",
        "normalized_at": "2026-09-24T10:00:01+09:00",
        "lineage": {"store_sequence": 1},
        "payload": {"x": 1},
    }
    q = QualityEvaluation("PARTIAL", {"gate_action": "DEGRADED"})
    a = finalize_candidate(candidate, q, sequence=1)
    b = finalize_candidate(candidate, q, sequence=2)
    assert a["event_id"] == b["event_id"]
    assert a["sequence"] == 1
    assert b["sequence"] == 2
