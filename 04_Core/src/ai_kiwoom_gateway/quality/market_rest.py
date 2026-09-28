"""DQ evaluators for market index/breadth and aggregate investor flow."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping


@dataclass(frozen=True)
class QualityEvaluation:
    data_quality: str
    quality_report: dict[str, Any]


def _evaluate(
    candidate: Mapping[str, Any],
    *,
    endpoint: str,
    event_type: str,
    component: str,
    source_verification: str,
) -> QualityEvaluation:
    invalid = []
    if candidate.get("source_endpoint") != endpoint:
        invalid.append("source_endpoint")
    if candidate.get("event_type") != event_type:
        invalid.append("event_type")
    if candidate.get("source_time") is not None:
        invalid.append("source_time")
    if candidate.get("source_time_quality") != "MISSING":
        invalid.append("source_time_quality")
    if not isinstance(candidate.get("payload"), Mapping):
        invalid.append("payload")
    normalization = candidate.get("normalization")
    if not isinstance(normalization, Mapping) or normalization.get("status") != "OK":
        invalid.append("normalization")

    if invalid:
        quality, gate = "INVALID", "BLOCK"
    elif source_verification == "DIRECT_RUNTIME":
        quality, gate = "VERIFIED", "ACCEPT"
    elif source_verification == "HOLD":
        quality, gate = "MISSING", "BLOCK"
    else:
        quality, gate = "PARTIAL", "DEGRADED"

    return QualityEvaluation(quality, {
        "policy_version": "0.1",
        "gate_action": gate,
        "freshness_profile": "MARKET_SNAPSHOT_COMPONENT_RECEIVED_AT",
        "age_ms": None,
        "age_basis": "RECEIVED_AT_ONLY_NO_SOURCE_TIMESTAMP",
        "delivery_latency_ms": None,
        "source_verification": source_verification,
        "continuity_status": "NOT_APPLICABLE",
        "field_quality": {"identity": "OK" if not invalid else "INVALID"},
        "component_quality": {component: quality},
        "missing_fields": [],
        "invalid_fields": sorted(invalid),
        "stale_fields": [],
        "unverified_fields": [],
        "anomalies": [],
        "notes": [
            "This response has no source timestamp; current Production validation is anchored to received_at capture evidence.",
            "DIRECT_RUNTIME is supplied only after explicit Production review and is never auto-promoted by offline/demo validation.",
        ],
    })


def evaluate_ka20001_candidate(
    candidate: Mapping[str, Any],
    *,
    source_verification: str = "SPEC_VERIFIED",
) -> QualityEvaluation:
    return _evaluate(
        candidate,
        endpoint="ka20001",
        event_type="MARKET_INDEX_BREADTH",
        component="market_index_breadth",
        source_verification=source_verification,
    )


def evaluate_ka10051_market_candidate(
    candidate: Mapping[str, Any],
    *,
    source_verification: str = "SPEC_VERIFIED",
) -> QualityEvaluation:
    return _evaluate(
        candidate,
        endpoint="ka10051",
        event_type="MARKET_INVESTOR_FLOW",
        component="market_investor_flow",
        source_verification=source_verification,
    )


def evaluate_ka20001_sector_candidate(
    candidate: Mapping[str, Any],
    *,
    source_verification: str = "SPEC_VERIFIED",
) -> QualityEvaluation:
    return _evaluate(
        candidate,
        endpoint="ka20001",
        event_type="SECTOR_INDEX",
        component="sector_index",
        source_verification=source_verification,
    )


def evaluate_ka10051_sector_candidate(
    candidate: Mapping[str, Any],
    *,
    source_verification: str = "SPEC_VERIFIED",
) -> QualityEvaluation:
    return _evaluate(
        candidate,
        endpoint="ka10051",
        event_type="SECTOR_INVESTOR_FLOW",
        component="sector_investor_flow",
        source_verification=source_verification,
    )
