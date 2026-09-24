"""Transport protocol for Kiwoom realtime WebSocket collectors."""

from __future__ import annotations

from typing import Any, Protocol

from ai_kiwoom_gateway.collectors.realtime.models import RealtimeFrame


class RealtimeTransport(Protocol):
    @property
    def is_connected(self) -> bool:
        ...

    async def connect(
        self,
        *,
        api_path: str,
        access_token: str,
    ) -> None:
        ...

    async def send(self, payload: Any) -> None:
        ...

    async def receive(self) -> RealtimeFrame:
        ...

    async def close(self) -> None:
        ...
