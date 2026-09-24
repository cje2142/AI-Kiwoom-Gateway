"""Raw capture builder for Kiwoom realtime REAL entries."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Mapping
from uuid import uuid4

from ai_kiwoom_gateway.capture.hashing import sha256_bytes
from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.collectors.realtime.models import RealtimeEndpointSpec


class RealtimeRawCaptureBuilder:
    def build_real_entry_capture(
        self,
        *,
        session_id: str,
        collector_id: str,
        collector_sequence: int,
        subscription_id: str,
        endpoint: RealtimeEndpointSpec,
        entry: Mapping[str, Any],
        received_at: datetime,
        frame_payload_sha256: str | None = None,
    ) -> PendingRawCapture:
        symbol = str(entry.get("item", "")).strip()
        values = entry.get("values")
        if not symbol:
            raise ValueError("realtime entry item is required")
        if not isinstance(values, Mapping):
            raise ValueError("realtime entry values must be an object")

        native_entry = {
            "type": str(entry.get("type", "")).strip(),
            "name": entry.get("name"),
            "item": symbol,
            "values": dict(values),
        }
        payload = json.dumps(
            native_entry,
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")

        source_time_raw_value = values.get(endpoint.source_time_fid)
        source_time_raw = (
            str(source_time_raw_value).strip()
            if source_time_raw_value not in (None, "")
            else None
        )

        return PendingRawCapture(
            capture_id=str(uuid4()),
            session_id=session_id,
            collector_id=collector_id,
            collector_sequence=collector_sequence,
            source="KIWOOM",
            source_channel="KIWOOM_REST",
            source_endpoint=endpoint.source_endpoint,
            transport="WEBSOCKET",
            capture_type="RAW_REALTIME_EVENT",
            asset_class=endpoint.asset_class,
            market=None,
            symbol=symbol,
            request_id=None,
            subscription_id=subscription_id,
            source_time_raw=source_time_raw,
            source_time=None,
            source_time_quality="MISSING",
            received_at=received_at,
            capture_completed_at=received_at,
            capture_fidelity="STRUCTURED_NATIVE",
            request_context={
                "source_endpoint": endpoint.source_endpoint,
                "symbol": symbol,
            },
            payload_encoding="JSON",
            payload_raw=payload,
            payload_sha256=sha256_bytes(payload),
            payload_size_bytes=len(payload),
            transport_status="WEBSOCKET_REAL",
            validation={
                "entry_type_matches_endpoint": (
                    native_entry["type"] == endpoint.source_endpoint
                ),
                "values_present": True,
                "source_time_fid_present": endpoint.source_time_fid in values,
            },
            metadata={
                "event_type": endpoint.event_type,
                "gap_capability": endpoint.gap_capability,
                "frame_payload_sha256": frame_payload_sha256,
                "wire_fidelity_note": (
                    "entry is STRUCTURED_NATIVE; full frame hash may be retained "
                    "separately until NDJSON frame storage is implemented"
                ),
            },
        )
