"""Data Quality for OpenAPI+ KOSPI200 futures orderbook events."""

from ai_kiwoom_gateway.quality.realtime_common import (
    QualityEvaluation,
    evaluate_realtime_candidate,
)


def evaluate_openapi_futures_orderbook(
    candidate,
    *,
    source_verification: str = "PENDING_DIRECT_RUNTIME",
    continuity_status: str = "UNKNOWN",
) -> QualityEvaluation:
    return evaluate_realtime_candidate(
        candidate,
        expected_endpoint="openapi_plus.futures.orderbook",
        expected_event_type="FUTURES_ORDERBOOK_SNAPSHOT",
        freshness_profile="FUTURES_LIVE_ORDERBOOK",
        stale_after_sec=3,
        block_after_sec=10,
        source_verification=source_verification,
        continuity_status=continuity_status,
        expected_transport="OCX_REALTIME",
    )
