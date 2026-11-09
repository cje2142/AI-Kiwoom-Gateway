"""REST collector models."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Mapping


@dataclass(frozen=True)
class EndpointSpec:
    source_endpoint: str
    api_id: str
    http_path: str | None
    http_method: str
    enabled: bool
    read_only: bool
    verification: str
    request_context_allowlist: tuple[str, ...]
    asset_class: str | None = None
    market: str | None = None


@dataclass(frozen=True)
class CollectorRequest:
    request_id: str
    source_endpoint: str
    capture_reason: str
    request_context: Mapping[str, Any]
    body: Mapping[str, Any]
    created_at: datetime
    symbol: str | None = None
    cont_yn: str | None = None
    next_key: str | None = None
    market: str | None = None
