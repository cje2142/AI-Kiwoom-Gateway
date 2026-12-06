"""Raw capture builder for Windows OpenAPI+ futures adapter events."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Mapping
from uuid import uuid4

from ai_kiwoom_gateway.capture.hashing import sha256_bytes
from ai_kiwoom_gateway.capture.models import PendingRawCapture


_EVENT_ENDPOINT = {
    "FUTURES_TRADE_RAW": "openapi_plus.futures.trades",
    "FUTURES_ORDERBOOK_RAW": "openapi_plus.futures.orderbook",
}

_SOURCE_TIME_FID = {
    "FUTURES_TRADE_RAW": "20",
    "FUTURES_ORDERBOOK_RAW": "21",
}


class OpenApiFuturesRawBuilder:
    def build(
        self,
        event: Mapping[str, Any],
        *,
        session_id: str,
        collector_id: str,
    ) -> PendingRawCapture:
        event_type = str(event.get("EventType", ""))
        source_endpoint = _EVENT_ENDPOINT.get(event_type)
        if source_endpoint is None:
            raise ValueError(f"unsupported OpenAPI adapter event: {event_type}")

        symbol = str(event.get("Symbol", "")).strip()
        if not symbol:
            raise ValueError("OpenAPI futures symbol is required")

        fields = event.get("Fields")
        if not isinstance(fields, Mapping):
            raise ValueError("OpenAPI futures Fields must be an object")

        if event.get("ExecutionEnabled") is not False:
            raise ValueError("OpenAPI adapter execution must remain disabled")

        source_identity = str(event.get("SourceIdentity", "")).strip()
        if not source_identity:
            raise ValueError("OpenAPI adapter source identity is required")

        received_at = datetime.fromisoformat(str(event["ReceivedAt"]))
        if received_at.tzinfo is None:
            raise ValueError("OpenAPI adapter ReceivedAt must be timezone-aware")

        sequence = int(event["AdapterSequence"])
        native = {
            "schema_version": str(event.get("SchemaVersion", "0.1")),
            "source_identity": source_identity,
            "event_type": event_type,
            "symbol": symbol,
            "real_type": str(event.get("RealType", "")),
            "adapter_sequence": sequence,
            "received_at": received_at.isoformat(),
            "fields": {str(k): str(v) for k, v in fields.items()},
            "source_verification": str(event.get("SourceVerification", "")),
            "execution_enabled": False,
        }
        payload = json.dumps(
            native,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")

        source_time_fid = _SOURCE_TIME_FID[event_type]
        source_time_raw = str(fields.get(source_time_fid, "")).strip() or None

        return PendingRawCapture(
            capture_id=str(uuid4()),
            session_id=session_id,
            collector_id=collector_id,
            collector_sequence=sequence,
            source="KIWOOM",
            source_channel="KIWOOM_OPENAPI_PLUS",
            source_endpoint=source_endpoint,
            transport="OCX_REALTIME",
            capture_type="RAW_REALTIME_EVENT",
            asset_class="KOSPI200_FUTURES",
            market="KRX",
            symbol=symbol,
            request_id=None,
            subscription_id="openapi-windows-front-future",
            source_time_raw=source_time_raw,
            source_time=None,
            source_time_quality="MISSING",
            received_at=received_at,
            capture_completed_at=received_at,
            capture_fidelity="STRUCTURED_NATIVE",
            request_context={
                "adapter_sequence": sequence,
                "source_identity": source_identity,
                "real_type": native["real_type"],
            },
            payload_encoding="JSON",
            payload_raw=payload,
            payload_sha256=sha256_bytes(payload),
            payload_size_bytes=len(payload),
            transport_status="LOCALHOST_BRIDGE",
            validation={
                "execution_disabled": True,
                "source_identity_present": True,
                "adapter_sequence_present": True,
                "source_time_fid_present": source_time_raw is not None,
            },
            metadata={
                "source_identity": source_identity,
                "source_verification": native["source_verification"],
                "bridge": "LOCALHOST_HTTP_EVENT_BUFFER",
            },
        )
