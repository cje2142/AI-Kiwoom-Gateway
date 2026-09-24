"""Transport protocol used by collectors."""

from __future__ import annotations

from typing import Protocol

from ai_kiwoom_gateway.transport.models import TransportRequest, TransportResponse


class RestTransport(Protocol):
    async def request(self, request: TransportRequest) -> TransportResponse:
        ...
