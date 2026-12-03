"""Raw-first realtime collector core for Kiwoom 0B/0D frames."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from ai_kiwoom_gateway.collectors.realtime.models import RealtimeEndpointSpec

from ai_kiwoom_gateway.capture.hashing import sha256_bytes
from ai_kiwoom_gateway.capture.realtime_raw_builder import RealtimeRawCaptureBuilder
from ai_kiwoom_gateway.collectors.realtime.endpoint_registry import (
    get_realtime_endpoint,
)
from ai_kiwoom_gateway.collectors.realtime.models import (
    RealtimeFrame,
    RealtimeSubscription,
)
from ai_kiwoom_gateway.storage.models import StorageAck


RawSubmitter = Callable[[Any], Awaitable[StorageAck]]


class BaseRealtimeCollector:
    def __init__(
        self,
        *,
        collector_id: str,
        session_id: str,
        storage_submitter: RawSubmitter,
        raw_builder: RealtimeRawCaptureBuilder | None = None,
        endpoint_resolver: Callable[[str], RealtimeEndpointSpec] | None = None,
        execution_enabled: bool = False,
    ) -> None:
        if execution_enabled:
            raise ValueError("execution must remain disabled")
        self._collector_id = collector_id
        self._session_id = session_id
        self._storage_submitter = storage_submitter
        self._raw_builder = raw_builder or RealtimeRawCaptureBuilder()
        self._endpoint_resolver = endpoint_resolver or get_realtime_endpoint
        self._collector_sequence = 0
        self._sequence_lock = asyncio.Lock()

    async def process_frame(
        self,
        frame: RealtimeFrame,
        *,
        subscription: RealtimeSubscription,
    ) -> list[StorageAck]:
        message = frame.payload
        if not isinstance(message, dict):
            return []

        trnm = str(message.get("trnm", "")).upper()
        if trnm != "REAL":
            return []

        data = message.get("data")
        if not isinstance(data, list):
            return []

        frame_hash = (
            sha256_bytes(frame.raw_bytes)
            if frame.raw_bytes is not None
            else None
        )

        acknowledgements: list[StorageAck] = []
        for entry in data:
            if not isinstance(entry, dict):
                continue
            source_endpoint = str(entry.get("type", "")).strip()
            if source_endpoint not in subscription.source_endpoints:
                continue
            symbol = str(entry.get("item", "")).strip()
            if symbol not in subscription.symbols:
                continue

            endpoint = self._endpoint_resolver(source_endpoint)
            if endpoint.verification != "SPEC_VERIFIED":
                continue

            sequence = await self._next_collector_sequence()
            capture = self._raw_builder.build_real_entry_capture(
                session_id=self._session_id,
                collector_id=self._collector_id,
                collector_sequence=sequence,
                subscription_id=subscription.subscription_id,
                endpoint=endpoint,
                entry=entry,
                received_at=frame.received_at,
                frame_payload_sha256=frame_hash,
            )
            acknowledgements.append(
                await self._storage_submitter(capture)
            )

        return acknowledgements

    async def _next_collector_sequence(self) -> int:
        async with self._sequence_lock:
            self._collector_sequence += 1
            return self._collector_sequence
