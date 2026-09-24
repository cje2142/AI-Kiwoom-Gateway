"""Data Quality evaluator for Kiwoom 0D ORDERBOOK_SNAPSHOT."""

from ai_kiwoom_gateway.quality.realtime_common import (
    POLICY_VERSION,
    QualityEvaluation,
    evaluate_realtime_candidate,
)


def evaluate_0d_candidate(
    candidate,
    *,
    source_verification: str = "PENDING_DIRECT_RUNTIME",
    continuity_status: str = "UNKNOWN",
) -> QualityEvaluation:
    return evaluate_realtime_candidate(
        candidate,
        expected_endpoint="0D",
        expected_event_type="ORDERBOOK_SNAPSHOT",
        freshness_profile="LIVE_ORDERBOOK",
        stale_after_sec=3,
        block_after_sec=10,
        source_verification=source_verification,
        continuity_status=continuity_status,
    )
