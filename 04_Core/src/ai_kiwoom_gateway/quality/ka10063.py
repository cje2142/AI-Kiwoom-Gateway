"""Data Quality evaluator for normalized ka10063 STOCK_INVESTOR_FLOW."""

from __future__ import annotations

from dataclasses import dataclass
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


@dataclass(frozen=True)
class QualityEvaluation:
    data_quality: str
    quality_report: dict[str, Any]


def evaluate_ka10063_candidate(
    candidate: Mapping[str, Any],
    *,
    source_verification: str = "PENDING_DIRECT_RUNTIME",
) -> QualityEvaluation:
    if source_verification not in _VERIFICATION_CAP:
        raise ValueError(f"unsupported source verification: {source_verification}")

    required_identity = (
        "candidate_id",
        "source",
        "source_channel",
        "source_endpoint",
        "transport",
        "event_type",
        "asset_class",
        "symbol",
        "market",
        "received_at",
        "lineage",
        "payload",
        "normalization",
    )
    missing = [key for key in required_identity if key not in candidate]

    invalid: list[str] = []
    if candidate.get("source_endpoint") != "ka10063":
        invalid.append("source_endpoint")
    if candidate.get("event_type") != "STOCK_INVESTOR_FLOW":
        invalid.append("event_type")
    if candidate.get("source_time") is not None:
        invalid.append("source_time")
    if candidate.get("source_time_quality") != "MISSING":
        invalid.append("source_time_quality")

    normalization = candidate.get("normalization")
    if not isinstance(normalization, Mapping):
        invalid.append("normalization")
    elif normalization.get("status") != "OK":
        invalid.append("normalization.status")

    payload = candidate.get("payload")
    if not isinstance(payload, Mapping):
        invalid.append("payload")
        payload = {}

    participant = payload.get("participant")
    if not isinstance(participant, Mapping):
        invalid.append("payload.participant")

    quote = payload.get("quote")
    if not isinstance(quote, Mapping):
        invalid.append("payload.quote")
        quote = {}

    flow = payload.get("flow")
    if not isinstance(flow, Mapping):
        invalid.append("payload.flow")
        flow = {}

    unverified_fields: list[str] = []
    if quote.get("price_sign_semantics") == "PENDING_DIRECT_RUNTIME":
        unverified_fields.append("payload.quote.price_sign_semantics")

    field_quality = {
        "identity": "OK" if not missing and not invalid else "INVALID",
        "participant": "OK" if isinstance(participant, Mapping) else "INVALID",
        "flow.quantity": "OK" if isinstance(flow, Mapping) else "INVALID",
        "quote.price_sign_semantics": (
            "UNVERIFIED"
            if "payload.quote.price_sign_semantics" in unverified_fields
            else "OK"
        ),
        "source_time": "NOT_APPLICABLE",
    }

    if invalid:
        data_quality = "INVALID"
        gate_action = "BLOCK"
    elif missing:
        data_quality = "MISSING"
        gate_action = "BLOCK"
    elif source_verification == "HOLD":
        data_quality = "MISSING"
        gate_action = "BLOCK"
    else:
        cap = _VERIFICATION_CAP[source_verification]
        if cap == "VERIFIED" and not unverified_fields:
            data_quality = "VERIFIED"
            gate_action = "ACCEPT"
        else:
            data_quality = "PARTIAL"
            gate_action = "DEGRADED"

    notes = [
        "ka10063 has no source timestamp in the response contract; runtime freshness must use received_at.",
    ]
    if unverified_fields:
        notes.append(
            "Current-price sign semantics remain unverified until direct runtime comparison."
        )
    else:
        notes.append(
            "Current-price directional-prefix semantics were verified by production runtime evidence; canonical price is absolute while native signed value is preserved."
        )

    report = {
        "policy_version": POLICY_VERSION,
        "gate_action": gate_action,
        "freshness_profile": "INVESTOR_FLOW",
        "age_ms": None,
        "age_basis": "RECEIVED_AT_ONLY_NO_SOURCE_TIMESTAMP",
        "delivery_latency_ms": None,
        "source_verification": source_verification,
        "continuity_status": "NOT_APPLICABLE",
        "field_quality": field_quality,
        "component_quality": {
            "stock_investor_flow": data_quality,
        },
        "missing_fields": sorted(missing),
        "invalid_fields": sorted(invalid),
        "stale_fields": [],
        "unverified_fields": sorted(unverified_fields),
        "anomalies": [],
        "notes": notes,
    }
    return QualityEvaluation(data_quality=data_quality, quality_report=report)
