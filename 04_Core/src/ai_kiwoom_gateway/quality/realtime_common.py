"""Shared Data Quality policy for Kiwoom 0B/0D realtime candidates."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Mapping


POLICY_VERSION = "0.1"

_VERIFICATION_CAP = {
    "DIRECT_RUNTIME": "VERIFIED",
    "SPEC_VERIFIED": "PARTIAL",
    "SPEC_MIRROR_VERIFIED": "PARTIAL",
    "PENDING_DIRECT_RUNTIME": "PARTIAL",
    "UNVERIFIED": "PARTIAL",
    "HOLD": "MISSING",
}

_CONTINUITY = {
    "CONTIGUOUS",
    "GAP_DETECTED",
    "RESET_REQUIRED",
    "UNKNOWN",
    "NOT_APPLICABLE",
}


@dataclass(frozen=True)
class QualityEvaluation:
    data_quality: str
    quality_report: dict[str, Any]


def evaluate_realtime_candidate(
    candidate: Mapping[str, Any],
    *,
    expected_endpoint: str,
    expected_event_type: str,
    freshness_profile: str,
    stale_after_sec: float,
    block_after_sec: float,
    source_verification: str,
    continuity_status: str,
    future_tolerance_sec: float = 5.0,
    expected_transport: str = "WEBSOCKET",
) -> QualityEvaluation:
    if source_verification not in _VERIFICATION_CAP:
        raise ValueError(f"unsupported source verification: {source_verification}")
    if continuity_status not in _CONTINUITY:
        raise ValueError(f"unsupported continuity status: {continuity_status}")

    required = (
        "candidate_id", "source", "source_channel", "source_endpoint",
        "transport", "event_type", "asset_class", "symbol", "market",
        "source_time", "source_time_quality", "received_at",
        "lineage", "normalization", "payload",
    )
    missing = [name for name in required if candidate.get(name) is None]
    invalid: list[str] = []

    if candidate.get("source_endpoint") != expected_endpoint:
        invalid.append("source_endpoint")
    if candidate.get("event_type") != expected_event_type:
        invalid.append("event_type")
    if candidate.get("transport") != expected_transport:
        invalid.append("transport")
    if candidate.get("source_time_quality") != "DERIVED_DATE":
        invalid.append("source_time_quality")

    normalization = candidate.get("normalization")
    if not isinstance(normalization, Mapping):
        invalid.append("normalization")
        normalization_status = "INVALID"
    else:
        normalization_status = str(normalization.get("status", "INVALID"))
        if normalization_status not in {"OK", "PARTIAL"}:
            invalid.append("normalization.status")

    payload = candidate.get("payload")
    if not isinstance(payload, Mapping):
        invalid.append("payload")
        payload = {}

    unverified_fields: list[str] = []
    if payload.get("price_sign_semantics") == "PENDING_DIRECT_RUNTIME":
        unverified_fields.append("payload.price_sign_semantics")

    delivery_latency_ms: float | None = None
    future_violation = False
    stale = False
    blocked_by_age = False
    try:
        source_time = datetime.fromisoformat(str(candidate["source_time"]))
        received_at = datetime.fromisoformat(str(candidate["received_at"]))
        if source_time.tzinfo is None or received_at.tzinfo is None:
            raise ValueError("timestamps must be timezone-aware")
        delivery_latency_ms = (
            received_at - source_time
        ).total_seconds() * 1000.0
        if delivery_latency_ms < -(future_tolerance_sec * 1000.0):
            future_violation = True
        elif delivery_latency_ms > block_after_sec * 1000.0:
            stale = True
            blocked_by_age = True
        elif delivery_latency_ms > stale_after_sec * 1000.0:
            stale = True
    except (KeyError, TypeError, ValueError):
        invalid.append("timestamp")

    anomalies: list[dict[str, str]] = []
    if future_violation:
        invalid.append("future_source_time")
        anomalies.append({
            "code": "FUTURE_SOURCE_TIME",
            "severity": "CRITICAL",
        })
    if stale:
        anomalies.append({
            "code": "DELIVERY_LATENCY_STALE",
            "severity": "WARNING" if not blocked_by_age else "CRITICAL",
        })
    if continuity_status in {"RESET_REQUIRED", "GAP_DETECTED"}:
        anomalies.append({
            "code": "SEQUENTIAL_FEATURE_RESET_REQUIRED",
            "severity": "WARNING",
        })

    if invalid:
        quality = "INVALID"
        gate = "BLOCK"
    elif missing or source_verification == "HOLD":
        quality = "MISSING"
        gate = "BLOCK"
    elif stale:
        quality = "STALE"
        gate = "BLOCK" if blocked_by_age else "DEGRADED"
    else:
        direct_ok = _VERIFICATION_CAP[source_verification] == "VERIFIED"
        continuity_ok = continuity_status in {"CONTIGUOUS", "NOT_APPLICABLE"}
        if (
            direct_ok
            and normalization_status == "OK"
            and not unverified_fields
            and continuity_ok
        ):
            quality = "VERIFIED"
            gate = "ACCEPT"
        else:
            quality = "PARTIAL"
            gate = "DEGRADED"

    report = {
        "policy_version": POLICY_VERSION,
        "gate_action": gate,
        "freshness_profile": freshness_profile,
        "event_age_ms": None,
        "age_basis": "SOURCE_TIME_VS_RECEIVED_AT",
        "delivery_latency_ms": (
            round(delivery_latency_ms, 3)
            if delivery_latency_ms is not None
            else None
        ),
        "source_verification": source_verification,
        "continuity_status": continuity_status,
        "field_quality": {
            "identity": "OK" if not missing and not invalid else "INVALID",
            "source_time": "OK" if "timestamp" not in invalid else "INVALID",
            "price_sign_semantics": (
                "UNVERIFIED"
                if "payload.price_sign_semantics" in unverified_fields
                else "OK"
            ),
        },
        "component_quality": {
            expected_event_type.lower(): quality,
        },
        "missing_fields": sorted(set(missing)),
        "invalid_fields": sorted(set(invalid)),
        "stale_fields": ["event"] if stale else [],
        "unverified_fields": sorted(unverified_fields),
        "anomalies": anomalies,
        "notes": [
            "Realtime event freshness is evaluated by source-to-receive delivery latency, not wall-clock replay age.",
            "Silence alone is not treated as a provider data gap.",
        ],
    }
    return QualityEvaluation(data_quality=quality, quality_report=report)
