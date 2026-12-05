"""Polling collector for the localhost OpenAPI+ Windows Adapter buffer."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Awaitable, Callable

from ai_kiwoom_gateway.capture.openapi_futures_raw_builder import (
    OpenApiFuturesRawBuilder,
)
from ai_kiwoom_gateway.openapi_windows.client import (
    AdapterEventBatch,
    OpenApiWindowsClient,
)
from ai_kiwoom_gateway.storage.models import StorageAck


Submitter = Callable[[object], Awaitable[StorageAck]]


@dataclass(frozen=True)
class OpenApiPollResult:
    event_count: int
    persisted_count: int
    latest_sequence: int
    overflow_detected: bool
    continuity_status: str


class OpenApiFuturesCollector:
    def __init__(
        self,
        *,
        client: OpenApiWindowsClient,
        storage_submitter: Submitter,
        session_id: str,
        collector_id: str = "kiwoom-openapi-windows-futures",
        start_after_sequence: int = 0,
    ) -> None:
        if start_after_sequence < 0:
            raise ValueError("start_after_sequence must be >= 0")
        self._client = client
        self._submit = storage_submitter
        self._session_id = session_id
        self._collector_id = collector_id
        self._after = start_after_sequence
        self._builder = OpenApiFuturesRawBuilder()
        self._reset_required = False

    def bind_storage_submitter(self, storage_submitter: Submitter) -> None:
        """Bind the central StorageWriter submit callback during Runtime.start.

        The Collector keeps its established `_submit` call path; Runtime owns
        the injection timing and supplies the one shared Writer callback.
        """
        if not callable(storage_submitter):
            raise TypeError("storage_submitter must be callable")
        self._submit = storage_submitter

    @property
    def collector_id(self) -> str:
        return self._collector_id

    @property
    def session_id(self) -> str:
        return self._session_id

    @property
    def after_sequence(self) -> int:
        return self._after

    async def poll_once(self, *, limit: int = 500) -> OpenApiPollResult:
        batch = await self._client.events_after(self._after, limit=limit)
        if batch.overflow_detected:
            self._reset_required = True

        persisted = 0
        for event in batch.events:
            sequence = int(event["AdapterSequence"])
            if sequence <= self._after:
                continue
            capture = self._builder.build(
                event,
                session_id=self._session_id,
                collector_id=self._collector_id,
            )
            ack = await self._submit(capture)
            if ack.status == "PERSISTED":
                persisted += 1
                self._after = sequence
            else:
                break

        continuity = "RESET_REQUIRED" if self._reset_required else "CONTIGUOUS"
        return OpenApiPollResult(
            event_count=len(batch.events),
            persisted_count=persisted,
            latest_sequence=self._after,
            overflow_detected=batch.overflow_detected,
            continuity_status=continuity,
        )
