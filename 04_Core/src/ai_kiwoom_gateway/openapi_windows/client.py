"""Read-only localhost client for the Windows OpenAPI+ Adapter."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx


@dataclass(frozen=True)
class AdapterEventBatch:
    source_identity: str
    after_sequence: int
    oldest_sequence: int | None
    latest_sequence: int | None
    overflow_detected: bool
    events: tuple[dict[str, Any], ...]
    event_count: int | None = None


class OpenApiWindowsClient:
    def __init__(
        self,
        *,
        base_url: str = "http://127.0.0.1:18765",
        timeout_sec: float = 3.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        normalized = base_url.rstrip("/")
        if normalized not in {
            "http://127.0.0.1:18765",
            "http://localhost:18765",
        }:
            raise ValueError("OpenAPI Windows Adapter v0.1 must use localhost")
        self._base_url = normalized
        self._timeout_sec = timeout_sec
        self._client = client
        self._owns_client = client is None

    async def health(self) -> dict[str, Any]:
        return await self._get_json("/health")

    async def status(self) -> dict[str, Any]:
        return await self._get_json("/status")

    async def front_future(self) -> dict[str, Any]:
        return await self._get_json("/futures/front")

    async def events_after(
        self,
        after_sequence: int,
        *,
        limit: int = 500,
    ) -> AdapterEventBatch:
        if after_sequence < 0:
            raise ValueError("after_sequence must be >= 0")
        if not 1 <= limit <= 1000:
            raise ValueError("limit must be between 1 and 1000")

        payload = await self._get_json(
            "/futures/realtime/events",
            params={
                "after_sequence": str(after_sequence),
                "limit": str(limit),
            },
        )
        source_identity = payload.get("source_identity")
        if not isinstance(source_identity, str) or not source_identity.strip():
            raise ValueError("adapter events response is missing source_identity")

        events = payload.get("events")
        if not isinstance(events, list):
            raise ValueError("adapter events response is missing events[]")

        normalized_events: list[dict[str, Any]] = []
        for event in events:
            if not isinstance(event, dict):
                raise ValueError("adapter event must be an object")
            if event.get("SourceIdentity") != source_identity:
                raise ValueError("adapter event source identity does not match batch identity")
            if event.get("ExecutionEnabled") is not False:
                raise ValueError("adapter event execution boundary violation")
            normalized_events.append(event)

        return AdapterEventBatch(
            source_identity=source_identity,
            after_sequence=int(payload.get("after_sequence", after_sequence)),
            oldest_sequence=_optional_int(payload.get("oldest_sequence")),
            latest_sequence=_optional_int(payload.get("latest_sequence")),
            overflow_detected=bool(payload.get("overflow_detected", False)),
            events=tuple(normalized_events),
            event_count=_optional_int(payload.get("event_count", len(normalized_events))),
        )

    async def aclose(self) -> None:
        if self._owns_client and self._client is not None:
            await self._client.aclose()
            self._client = None

    async def _get_json(
        self,
        path: str,
        *,
        params: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        client = self._client
        if client is None:
            client = httpx.AsyncClient(timeout=self._timeout_sec, trust_env=False)
            self._client = client

        response = await client.get(
            f"{self._base_url}{path}",
            params=params,
        )
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            raise ValueError("adapter response must be an object")
        if "error" in payload:
            raise ValueError(f"adapter error: {payload['error']}")
        return payload


def _optional_int(value: Any) -> int | None:
    if value is None:
        return None
    return int(value)
