"""Data Quality evaluator for Kiwoom 0B TRADE_PRINT."""

from ai_kiwoom_gateway.quality.realtime_common import (
    POLICY_VERSION,
    QualityEvaluation,
    evaluate_realtime_candidate,
)


def evaluate_0b_candidate(
    candidate,
    *,
    source_verification: str = "PENDING_DIRECT_RUNTIME",
    continuity_status: str = "UNKNOWN",
) -> QualityEvaluation:
    return evaluate_realtime_candidate(
        candidate,
        expected_endpoint="0B",
        expected_event_type="TRADE_PRINT",
        freshness_profile="LIVE_TRADE",
        stale_after_sec=15,
        block_after_sec=60,
        source_verification=source_verification,
        continuity_status=continuity_status,
    )
