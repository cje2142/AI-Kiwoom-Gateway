"""Models for Kiwoom REST WebSocket realtime collection."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Mapping


@dataclass(frozen=True)
class RealtimeEndpointSpec:
    source_endpoint: str
    api_path: str
    enabled: bool
    read_only: bool
    verification: str
    asset_class: str
    source_time_fid: str
    event_type: str
    gap_capability: str = "HEARTBEAT_TRANSPORT_ONLY"


@dataclass(frozen=True)
class RealtimeSubscription:
    subscription_id: str
    symbols: tuple[str, ...]
    source_endpoints: tuple[str, ...]
    group_no: str = "1"
    refresh: str = "1"


@dataclass(frozen=True)
class RealtimeFrame:
    payload: Any
    received_at: datetime
    raw_bytes: bytes | None = None


@dataclass(frozen=True)
class ConnectionSnapshot:
    state: str
    connection_epoch: int
    reconnect_count: int
    last_message_at: datetime | None
    last_transition_at: datetime | None
    continuity_status: str
    gap_capability: str
    notes: tuple[str, ...] = field(default_factory=tuple)
