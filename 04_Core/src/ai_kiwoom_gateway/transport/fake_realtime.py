"""Deterministic fake realtime transport for offline tests."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Any

from ai_kiwoom_gateway.collectors.realtime.models import RealtimeFrame


class FakeRealtimeTransport:
    def __init__(self) -> None:
        self._connected = False
        self._frames: asyncio.Queue[RealtimeFrame | Exception] = asyncio.Queue()
        self.sent: list[Any] = []
        self.connect_calls: list[dict[str, str]] = []

    @property
    def is_connected(self) -> bool:
        return self._connected

    async def connect(self, *, api_path: str, access_token: str) -> None:
        if not access_token:
            raise ValueError("access_token is required")
        self.connect_calls.append(
            {"api_path": api_path, "access_token": "<redacted>"}
        )
        self._connected = True

    async def send(self, payload: Any) -> None:
        if not self._connected:
            raise RuntimeError("fake realtime transport is not connected")
        self.sent.append(payload)

    async def receive(self) -> RealtimeFrame:
        if not self._connected:
            raise RuntimeError("fake realtime transport is not connected")
        value = await self._frames.get()
        if isinstance(value, Exception):
            raise value
        return value

    async def close(self) -> None:
        self._connected = False

    def enqueue_error(self, error: Exception) -> None:
        self._frames.put_nowait(error)

    def enqueue(
        self,
        payload: Any,
        *,
        received_at: datetime | None = None,
        raw_bytes: bytes | None = None,
    ) -> None:
        if raw_bytes is None:
            raw_bytes = json.dumps(
                payload,
                ensure_ascii=False,
                separators=(",", ":"),
            ).encode("utf-8")
        self._frames.put_nowait(
            RealtimeFrame(
                payload=payload,
                received_at=received_at or datetime.now(timezone.utc),
                raw_bytes=raw_bytes,
            )
        )
