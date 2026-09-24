"""Transport request/response models."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Mapping


@dataclass(frozen=True)
class TransportRequest:
    request_id: str
    method: str
    url: str
    headers: Mapping[str, str] = field(default_factory=dict)
    body: bytes | None = None
    timeout_sec: float | None = None


@dataclass(frozen=True)
class TransportResponse:
    request_id: str
    http_status: int
    headers: Mapping[str, str]
    body_bytes: bytes
    received_at: datetime
    completed_at: datetime
