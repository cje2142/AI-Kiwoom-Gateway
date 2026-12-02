"""Versioned provenance envelope for stock realtime OCX -> Adapter HTTP ingress.

This module deliberately does not alter the frozen v0.1 0B/0D normalizers or
quality policy. It records the actual ingress identity separately and permits
a legacy candidate projection only after explicit structural verification.
The projection remains PENDING_DIRECT_RUNTIME until a separately reviewed
runtime evidence decision is supplied by a future policy integration.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Mapping

CONTRACT_VERSION = "realtime-ingress-0.2"
UPSTREAM = "KIWOOM_OPENAPI_PLUS_OCX"
INGRESS = "WINDOWS_ADAPTER_LOCAL_HTTP"
SOURCE_SEMANTICS_REF = "realtime-0B0D-0.1.1"
CONTINUITY_SCOPE = "ADAPTER_QUEUE_SEQUENCE_ONLY_NO_PROVIDER_SEQUENCE"


class IngressContractError(ValueError):
    """Raised when an Adapter event cannot be bound to the v0.2 ingress contract."""


@dataclass(frozen=True)
class RealtimeIngressIdentity:
    contract_version: str
    upstream: str
    ingress: str
    adapter_sequence: int
    source_endpoint: str
    event_type: str
    symbol: str
    real_type: str
    received_at: str
    source_semantics_ref: str
    continuity_scope: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "contract_version": self.contract_version,
            "upstream": self.upstream,
            "ingress": self.ingress,
            "adapter_sequence": self.adapter_sequence,
            "source_endpoint": self.source_endpoint,
            "event_type": self.event_type,
            "symbol": self.symbol,
            "real_type": self.real_type,
            "received_at": self.received_at,
            "source_semantics_ref": self.source_semantics_ref,
            "continuity_scope": self.continuity_scope,
        }


_EXPECTED = {
    "STOCK_TRADE_RAW": ("0B", "TRADE_PRINT", "주식체결"),
    "STOCK_ORDERBOOK_RAW": ("0D", "ORDERBOOK_SNAPSHOT", "주식호가잔량"),
}


def build_realtime_ingress_identity(event: Mapping[str, Any]) -> RealtimeIngressIdentity:
    """Validate Adapter envelope identity without interpreting or copying FID values."""
    event_type = str(event.get("EventType", ""))
    expected = _EXPECTED.get(event_type)
    if expected is None:
        raise IngressContractError("unsupported Adapter stock event type")

    endpoint, canonical_type, real_type = expected
    if str(event.get("RealType", "")) != real_type:
        raise IngressContractError("Adapter RealType does not match event type")

    symbol = str(event.get("Symbol", "")).strip()
    if not symbol or len(symbol) > 32 or not all(
        ch.isalnum() or ch in {"_", "-"} for ch in symbol
    ):
        raise IngressContractError("invalid Adapter symbol")

    try:
        sequence = int(event["AdapterSequence"])
    except (KeyError, TypeError, ValueError) as exc:
        raise IngressContractError("invalid Adapter sequence") from exc
    if sequence < 1:
        raise IngressContractError("Adapter sequence must be positive")

    received_at = event.get("ReceivedAt")
    if not isinstance(received_at, str) or not received_at:
        raise IngressContractError("Adapter ReceivedAt is required")
    try:
        received = datetime.fromisoformat(received_at.replace("Z", "+00:00"))
    except ValueError as exc:
        raise IngressContractError("Adapter ReceivedAt is invalid") from exc
    if received.tzinfo is None:
        raise IngressContractError("Adapter ReceivedAt must be timezone-aware")

    fields = event.get("Fields")
    if not isinstance(fields, Mapping):
        raise IngressContractError("Adapter FID Fields must be an object")
    required_clock = "20" if endpoint == "0B" else "21"
    if required_clock not in fields or fields[required_clock] in (None, ""):
        raise IngressContractError("required source clock FID is missing")

    return RealtimeIngressIdentity(
        contract_version=CONTRACT_VERSION,
        upstream=UPSTREAM,
        ingress=INGRESS,
        adapter_sequence=sequence,
        source_endpoint=endpoint,
        event_type=canonical_type,
        symbol=symbol,
        real_type=real_type,
        received_at=received.isoformat(),
        source_semantics_ref=SOURCE_SEMANTICS_REF,
        continuity_scope=CONTINUITY_SCOPE,
    )


def verify_legacy_candidate_projection(
    identity: RealtimeIngressIdentity,
    candidate: Mapping[str, Any],
) -> dict[str, Any]:
    """Check event identity and attach a separate ingress envelope.

    The returned object does not rewrite candidate.source_channel or
    candidate.transport. Those remain historical v0.1 fields, not the
    authoritative description of this ingress path.
    """
    if candidate.get("source_endpoint") != identity.source_endpoint:
        raise IngressContractError("candidate endpoint differs from ingress identity")
    if candidate.get("event_type") != identity.event_type:
        raise IngressContractError("candidate event type differs from ingress identity")
    if candidate.get("symbol") != identity.symbol:
        raise IngressContractError("candidate symbol differs from ingress identity")

    lineage = candidate.get("lineage")
    if not isinstance(lineage, Mapping):
        raise IngressContractError("candidate lineage is required")
    try:
        candidate_sequence = int(lineage.get("store_sequence", -1))
    except (TypeError, ValueError) as exc:
        raise IngressContractError("candidate sequence is invalid") from exc
    if candidate_sequence != identity.adapter_sequence:
        raise IngressContractError("candidate sequence differs from Adapter sequence")

    received = candidate.get("received_at")
    if not isinstance(received, str):
        raise IngressContractError("candidate received_at is required")
    try:
        candidate_received = datetime.fromisoformat(received.replace("Z", "+00:00"))
    except ValueError as exc:
        raise IngressContractError("candidate received_at is invalid") from exc
    if candidate_received.tzinfo is None:
        raise IngressContractError("candidate received_at must be timezone-aware")
    adapter_received = datetime.fromisoformat(identity.received_at)
    if candidate_received != adapter_received:
        raise IngressContractError("candidate received_at differs from Adapter envelope")

    normalization = candidate.get("normalization")
    if not isinstance(normalization, Mapping):
        raise IngressContractError("candidate normalization metadata is required")
    if normalization.get("status") not in {"OK", "PARTIAL"}:
        raise IngressContractError("candidate normalization status is invalid")

    result = dict(candidate)
    result["ingress_identity"] = identity.as_dict()
    result["ingress_contract_verification"] = {
        "status": "STRUCTURE_VERIFIED",
        "contract_version": CONTRACT_VERSION,
        "source_semantics_ref": SOURCE_SEMANTICS_REF,
        "runtime_source_verification": "PENDING_DIRECT_RUNTIME",
        "continuity_scope": CONTINUITY_SCOPE,
        "limitations": [
            "AdapterSequence proves Adapter queue ordering only, not provider source sequence completeness.",
            "This envelope does not prove the running process imported a particular source revision.",
            "Legacy v0.1 source_channel and transport fields are retained unchanged and are not authoritative for this ingress path.",
            "No automatic quality promotion is performed.",
        ],
    }
    return result
