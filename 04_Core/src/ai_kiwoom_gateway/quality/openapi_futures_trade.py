"""Data Quality for OpenAPI+ KOSPI200 futures trade events."""

from ai_kiwoom_gateway.quality.realtime_common import (
    QualityEvaluation,
    evaluate_realtime_candidate,
)


def evaluate_openapi_futures_trade(
    candidate,
    *,
    source_verification: str = "PENDING_DIRECT_RUNTIME",
    continuity_status: str = "UNKNOWN",
) -> QualityEvaluation:
    return evaluate_realtime_candidate(
        candidate,
        expected_endpoint="openapi_plus.futures.trades",
        expected_event_type="FUTURES_TRADE_PRINT",
        freshness_profile="FUTURES_LIVE_TRADE",
        stale_after_sec=15,
        block_after_sec=60,
        source_verification=source_verification,
        continuity_status=continuity_status,
        expected_transport="OCX_REALTIME",
    )
