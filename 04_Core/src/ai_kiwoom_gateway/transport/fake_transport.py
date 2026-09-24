"""Deterministic fake REST transport for offline tests."""

from __future__ import annotations

import asyncio
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Deque

from ai_kiwoom_gateway.errors import TransportTimeout, TransportUnavailable
from ai_kiwoom_gateway.transport.models import TransportRequest, TransportResponse


@dataclass(frozen=True)
class FakeResponse:
    http_status: int = 200
    headers: dict[str, str] | None = None
    body_bytes: bytes = b"{}"


@dataclass(frozen=True)
class FakeFailure:
    kind: str
    message: str = "fake transport failure"


class FakeRestTransport:
    """Queue-backed fake transport. Every request consumes one outcome."""

    def __init__(self) -> None:
        self._outcomes: Deque[FakeResponse | FakeFailure] = deque()
        self.requests: list[TransportRequest] = []

    def enqueue_response(
        self,
        *,
        http_status: int = 200,
        headers: dict[str, str] | None = None,
        body_bytes: bytes = b"{}",
    ) -> None:
        self._outcomes.append(
            FakeResponse(
                http_status=http_status,
                headers=headers,
                body_bytes=body_bytes,
            )
        )

    def enqueue_timeout(self, message: str = "fake timeout") -> None:
        self._outcomes.append(FakeFailure(kind="TIMEOUT", message=message))

    def enqueue_unavailable(self, message: str = "fake unavailable") -> None:
        self._outcomes.append(FakeFailure(kind="UNAVAILABLE", message=message))

    async def request(self, request: TransportRequest) -> TransportResponse:
        self.requests.append(request)
        await asyncio.sleep(0)

        if not self._outcomes:
            raise TransportUnavailable("fake transport has no queued outcome")

        outcome = self._outcomes.popleft()
        if isinstance(outcome, FakeFailure):
            if outcome.kind == "TIMEOUT":
                raise TransportTimeout(outcome.message)
            raise TransportUnavailable(outcome.message)

        received_at = datetime.now(timezone.utc)
        completed_at = datetime.now(timezone.utc)
        return TransportResponse(
            request_id=request.request_id,
            http_status=outcome.http_status,
            headers=dict(outcome.headers or {}),
            body_bytes=bytes(outcome.body_bytes),
            received_at=received_at,
            completed_at=completed_at,
        )
