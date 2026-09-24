"""Real async HTTP transport backed by httpx."""

from __future__ import annotations

from datetime import datetime, timezone

import httpx

from ai_kiwoom_gateway.errors import TransportTimeout, TransportUnavailable
from ai_kiwoom_gateway.transport.models import TransportRequest, TransportResponse


class HttpxRestTransport:
    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._owned_client = client is None
        self._client = client or httpx.AsyncClient()

    async def request(self, request: TransportRequest) -> TransportResponse:
        try:
            response = await self._client.request(
                method=request.method,
                url=request.url,
                headers=dict(request.headers),
                content=request.body,
                timeout=request.timeout_sec,
            )
        except httpx.TimeoutException as exc:
            raise TransportTimeout("HTTP request timed out") from exc
        except httpx.RequestError as exc:
            raise TransportUnavailable("HTTP transport unavailable") from exc

        received_at = datetime.now(timezone.utc)
        body = bytes(response.content)
        completed_at = datetime.now(timezone.utc)

        return TransportResponse(
            request_id=request.request_id,
            http_status=response.status_code,
            headers=dict(response.headers),
            body_bytes=body,
            received_at=received_at,
            completed_at=completed_at,
        )

    async def aclose(self) -> None:
        if self._owned_client:
            await self._client.aclose()
