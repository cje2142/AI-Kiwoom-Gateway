"""Data Quality evaluator for normalized ka90005 PROGRAM_FLOW candidates."""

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


def _residual_anomalies(payload: Mapping[str, Any]) -> list[dict[str, Any]]:
    definitions = (
        ("arbitrage.net_buy_amount", "arbitrage", "net_buy_amount", "buy_amount", "sell_amount"),
        ("non_arbitrage.net_buy_amount", "non_arbitrage", "net_buy_amount", "buy_amount", "sell_amount"),
        ("total.net_buy_amount", "total", "net_buy_amount", "buy_amount", "sell_amount"),
        ("arbitrage.net_buy_quantity", "arbitrage", "net_buy_quantity", "buy_quantity", "sell_quantity"),
        ("non_arbitrage.net_buy_quantity", "non_arbitrage", "net_buy_quantity", "buy_quantity", "sell_quantity"),
    )
    anomalies: list[dict[str, Any]] = []

    for field_name, component, net_key, buy_key, sell_key in definitions:
        values = payload.get(component)
        if not isinstance(values, Mapping):
            continue
        if not all(key in values for key in (net_key, buy_key, sell_key)):
            continue
        try:
            net = int(values[net_key])
            buy = int(values[buy_key])
            sell = int(values[sell_key])
        except (TypeError, ValueError):
            continue

        residual = net - (buy - sell)
        if residual != 0:
            anomalies.append(
                {
                    "severity": "WARNING",
                    "code": "SOURCE_NET_RECONCILIATION_RESIDUAL",
                    "field": field_name,
                    "message": (
                        f"provider net differs from buy-sell by residual {residual}; "
                        "Raw provider value preserved"
                    ),
                }
            )

    return anomalies


def evaluate_ka90005_candidate(
    candidate: Mapping[str, Any],
    *,
    source_verification: str = "PENDING_DIRECT_RUNTIME",
    replay_demo_mode: bool = False,
    runtime_freshness_verified: bool = False,
) -> QualityEvaluation:
    """Evaluate one normalized ka90005 candidate without modifying payload."""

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
        "market",
        "received_at",
        "lineage",
        "payload",
        "normalization",
    )
    missing = [key for key in required_identity if key not in candidate]

    invalid: list[str] = []
    if candidate.get("source_endpoint") != "ka90005":
        invalid.append("source_endpoint")
    if candidate.get("event_type") != "PROGRAM_FLOW":
        invalid.append("event_type")
    normalization = candidate.get("normalization")
    if not isinstance(normalization, Mapping):
        invalid.append("normalization")
    elif normalization.get("status") != "OK":
        invalid.append("normalization.status")

    payload = candidate.get("payload")
    if not isinstance(payload, Mapping):
        invalid.append("payload")
        payload = {}

    unit_semantics = payload.get("native_unit_semantics")
    if not isinstance(unit_semantics, Mapping):
        invalid.append("payload.native_unit_semantics")
        unit_semantics = {}

    unverified_fields: list[str] = []
    for key in ("amount_scale", "quantity_scale", "kospi200_scale"):
        if unit_semantics.get(key) == "UNVERIFIED_NATIVE_SCALE":
            unverified_fields.append(f"payload.native_unit_semantics.{key}")

    field_quality: dict[str, str] = {
        "identity": "OK" if not missing and not invalid else "INVALID",
        "payload.program_flow": "OK" if isinstance(payload, Mapping) else "INVALID",
        "payload.native_unit_semantics.amount_scale": (
            "UNVERIFIED"
            if "payload.native_unit_semantics.amount_scale" in unverified_fields
            else "OK"
        ),
        "payload.native_unit_semantics.quantity_scale": (
            "UNVERIFIED"
            if "payload.native_unit_semantics.quantity_scale" in unverified_fields
            else "OK"
        ),
        "payload.native_unit_semantics.kospi200_scale": (
            "UNVERIFIED"
            if "payload.native_unit_semantics.kospi200_scale" in unverified_fields
            else "OK"
        ),
    }

    anomalies = _residual_anomalies(payload)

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
        direct_freshness_ok = (
            source_verification != "DIRECT_RUNTIME"
            or runtime_freshness_verified
        )
        if cap == "VERIFIED" and not unverified_fields and direct_freshness_ok:
            data_quality = "VERIFIED"
            gate_action = "ACCEPT"
        else:
            data_quality = "PARTIAL"
            gate_action = "DEGRADED"

    notes: list[str] = []
    if replay_demo_mode:
        notes.append(
            "Demo source_time is excluded from wall-clock freshness evaluation."
        )
        freshness_profile = None
        age_ms = None
        age_basis = "UNKNOWN"
        delivery_latency_ms = None
    elif runtime_freshness_verified:
        notes.append(
            "Production freshness/progression was verified by the bounded ka90005 series audit; per-candidate DQ references that external evidence."
        )
        freshness_profile = "PROGRAM_FLOW_PRODUCTION_SERIES"
        age_ms = None
        age_basis = "SEPARATE_PRODUCTION_SERIES_AUDIT"
        delivery_latency_ms = None
    else:
        notes.append(
            "Production freshness/progression evidence is not linked; DIRECT_RUNTIME cannot reach VERIFIED."
        )
        freshness_profile = "PROGRAM_FLOW_PRODUCTION_SERIES"
        age_ms = None
        age_basis = "EXTERNAL_EVIDENCE_REQUIRED"
        delivery_latency_ms = None

    if source_verification == "DIRECT_RUNTIME" and not runtime_freshness_verified:
        notes.append(
            "DIRECT_RUNTIME source verification requires a verified Production series freshness/progression audit."
        )
    if unverified_fields:
        notes.append(
            "Native unit scale is not directly verified; no unit conversion is authorized."
        )
    if anomalies:
        notes.append(
            "Source net reconciliation residuals are diagnostic only; Raw values are preserved."
        )

    report = {
        "policy_version": POLICY_VERSION,
        "gate_action": gate_action,
        "freshness_profile": freshness_profile,
        "age_ms": age_ms,
        "age_basis": age_basis,
        "delivery_latency_ms": delivery_latency_ms,
        "source_verification": source_verification,
        "continuity_status": "NOT_APPLICABLE",
        "field_quality": {
            **field_quality,
            "runtime_freshness": (
                "OK" if runtime_freshness_verified
                else "NOT_APPLICABLE" if replay_demo_mode
                else "UNVERIFIED"
            ),
        },
        "component_quality": {
            "program_flow": data_quality,
        },
        "missing_fields": sorted(missing),
        "invalid_fields": sorted(invalid),
        "stale_fields": [],
        "unverified_fields": sorted(unverified_fields),
        "anomalies": anomalies,
        "notes": notes,
    }
    return QualityEvaluation(
        data_quality=data_quality,
        quality_report=report,
    )
