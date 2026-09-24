"""REST collector endpoint models."""

from __future__ import annotations

from dataclasses import dataclass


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
