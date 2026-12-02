"""Adapter realtime Raw builder using the frozen Raw v0.1 channel/transport enums."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Mapping
from uuid import uuid4

from ai_kiwoom_gateway.capture.hashing import sha256_bytes
from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.collectors.realtime.endpoint_registry import get_realtime_endpoint
from ai_kiwoom_gateway.ingress.realtime_source_contract_v02 import (
    RealtimeIngressIdentity,
)

ADAPTER_UPSTREAM = "KIWOOM_OPENAPI_PLUS_OCX"
ADAPTER_INGRESS = "WINDOWS_ADAPTER_LOCAL_HTTP"


class AdapterRealtimeRawCaptureBuilder:
    """Create v0.1-compatible captures; preserve v0.2 ingress in lineage metadata."""

    def build_capture(
        self,
        event: Mapping[str, Any],
        *,
        identity: RealtimeIngressIdentity,
        session_id: str,
        collector_id: str,
        collector_sequence: int,
    ) -> PendingRawCapture:
        if identity.upstream != ADAPTER_UPSTREAM:
            raise ValueError("unexpected Adapter upstream")
        if identity.ingress != ADAPTER_INGRESS:
            raise ValueError("unexpected Adapter ingress")
        if not session_id.strip():
            raise ValueError("session_id is required")
        if collector_sequence < 1:
            raise ValueError("collector_sequence must be positive")
        if not isinstance(event.get("Fields"), Mapping):
            raise ValueError("Adapter FID Fields must be an object")

        endpoint = get_realtime_endpoint(identity.source_endpoint)
        fields = event["Fields"]
        source_time_raw = str(fields[endpoint.source_time_fid]).strip()
        received_at = datetime.fromisoformat(identity.received_at.replace("Z", "+00:00"))
        native_entry = {
            "type": identity.source_endpoint,
            "name": identity.real_type,
            "item": identity.symbol,
            "values": {str(key): str(value) for key, value in fields.items()},
        }
        payload = json.dumps(
            native_entry, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")

        return PendingRawCapture(
            capture_id=str(uuid4()),
            session_id=session_id,
            collector_id=collector_id,
            collector_sequence=collector_sequence,
            source="KIWOOM",
            # Keep v0.1 enum values; v0.2 Adapter provenance is explicit below.
            source_channel="KIWOOM_OPENAPI_PLUS",
            source_endpoint=identity.source_endpoint,
            transport="OCX_REALTIME",
            capture_type="RAW_REALTIME_EVENT",
            asset_class=endpoint.asset_class,
            market="KRX",
            symbol=identity.symbol,
            request_id=None,
            subscription_id=None,
            source_time_raw=source_time_raw,
            source_time=None,
            source_time_quality="MISSING",
            received_at=received_at,
            capture_completed_at=received_at,
            capture_fidelity="STRUCTURED_NATIVE",
            request_context={
                "upstream": identity.upstream,
                "ingress": identity.ingress,
                "contract_version": identity.contract_version,
                "adapter_sequence": identity.adapter_sequence,
                "source_endpoint": identity.source_endpoint,
                "symbol": identity.symbol,
            },
            payload_encoding="JSON",
            payload_raw=payload,
            payload_sha256=sha256_bytes(payload),
            payload_size_bytes=len(payload),
            transport_status="OCX_REALTIME_EVENT",
            validation={
                "ingress_identity_validated": True,
                "entry_type_matches_endpoint": native_entry["type"] == identity.source_endpoint,
                "symbol_matches_identity": native_entry["item"] == identity.symbol,
                "source_clock_fid": endpoint.source_time_fid,
                "source_clock_fid_present": bool(source_time_raw),
                "adapter_sequence": identity.adapter_sequence,
            },
            metadata={
                "event_type": identity.event_type,
                "real_type": identity.real_type,
                "upstream": identity.upstream,
                "ingress": identity.ingress,
                "adapter_sequence": identity.adapter_sequence,
                "continuity_scope": identity.continuity_scope,
                "source_semantics_ref": identity.source_semantics_ref,
                "runtime_source_verification": "PENDING_DIRECT_RUNTIME",
            },
        )
