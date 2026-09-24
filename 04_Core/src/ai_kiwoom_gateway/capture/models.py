"""Internal Raw-capture models."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Mapping


@dataclass(frozen=True)
class PendingRawCapture:
    capture_id: str
    session_id: str
    collector_id: str
    collector_sequence: int
    source: str
    source_channel: str
    source_endpoint: str
    transport: str
    capture_type: str
    asset_class: str | None
    market: str | None
    symbol: str | None
    request_id: str | None
    subscription_id: str | None
    source_time_raw: str | None
    source_time: datetime | None
    source_time_quality: str
    received_at: datetime
    capture_completed_at: datetime | None
    capture_fidelity: str
    request_context: Mapping[str, Any]
    payload_encoding: str
    payload_raw: bytes
    payload_sha256: str
    payload_size_bytes: int
    transport_status: str
    validation: Mapping[str, Any] = field(default_factory=dict)
    metadata: Mapping[str, Any] = field(default_factory=dict)
