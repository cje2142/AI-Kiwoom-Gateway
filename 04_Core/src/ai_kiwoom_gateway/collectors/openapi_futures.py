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
from ai_kiwoom_gateway.storage.models import SourceCursorMetadata, StorageAck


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
        source_identity: str | None = None,
    ) -> None:
        if start_after_sequence < 0:
            raise ValueError("start_after_sequence must be >= 0")
        self._client = client
        self._submit = storage_submitter
        self._session_id = session_id
        self._collector_id = collector_id
        self._after = start_after_sequence
        self._source_identity = source_identity
        self._builder = OpenApiFuturesRawBuilder()
        self._reset_required = False
        self._last_persisted_sequence = start_after_sequence

    def bind_storage_submitter(self, storage_submitter: Submitter) -> None:
        """Bind the central StorageWriter submit callback during Runtime.start.

        The Collector keeps its established `_submit` call path; Runtime owns
        the injection timing and supplies the one shared Writer callback.
        """
        if not callable(storage_submitter):
            raise TypeError("storage_submitter must be callable")
        self._submit = storage_submitter

    @property
    def source_identity(self) -> str | None:
        return self._source_identity

    def resolve_start_cursor(self, sequence: int, *, source_identity: str) -> None:
        if sequence < 0 or not source_identity or not source_identity.strip():
            raise ValueError('valid source identity and non-negative sequence are required')
        if self._after != self._last_persisted_sequence:
            raise RuntimeError('cannot resolve cursor after polling has started')
        self._source_identity = source_identity
        self._after = sequence
        self._last_persisted_sequence = sequence

    @property
    def collector_id(self) -> str:
        return self._collector_id

    @property
    def session_id(self) -> str:
        return self._session_id

    @property
    def after_sequence(self) -> int:
        return self._after

    @property
    def last_persisted_sequence(self) -> int:
        return self._last_persisted_sequence

    async def poll_once(self, *, limit: int = 500) -> OpenApiPollResult:
        if self._reset_required:
            return OpenApiPollResult(0, 0, self._after, True, "RESET_REQUIRED")
        batch = await self._client.events_after(self._after, limit=limit)
        if not self._source_identity or batch.source_identity != self._source_identity:
            self._reset_required = True
            return OpenApiPollResult(
                event_count=len(batch.events),
                persisted_count=0,
                latest_sequence=self._after,
                overflow_detected=batch.overflow_detected,
                continuity_status="RESET_REQUIRED",
            )

        declared_event_count = getattr(batch, "event_count", len(batch.events))
        if int(declared_event_count) != len(batch.events):
            self._reset_required = True
        if batch.latest_sequence is not None and batch.events:
            if int(batch.events[-1]["AdapterSequence"]) > int(batch.latest_sequence):
                self._reset_required = True
        if batch.overflow_detected:
            self._reset_required = True

        if batch.after_sequence != self._after:
            self._reset_required = True
        if len(batch.events) > limit:
            self._reset_required = True
        if batch.events and batch.oldest_sequence is not None:
            if int(batch.events[0]["AdapterSequence"]) != batch.oldest_sequence:
                self._reset_required = True

        if self._reset_required:
            return OpenApiPollResult(
                event_count=len(batch.events),
                persisted_count=0,
                latest_sequence=self._after,
                overflow_detected=batch.overflow_detected,
                continuity_status="RESET_REQUIRED",
            )

        persisted = 0
        expected_sequence = self._after + 1
        for event in batch.events:
            sequence = int(event["AdapterSequence"])
            if sequence <= self._after or sequence != expected_sequence:
                self._reset_required = True
                return OpenApiPollResult(
                    event_count=len(batch.events),
                    persisted_count=0,
                    latest_sequence=self._after,
                    overflow_detected=batch.overflow_detected,
                    continuity_status="RESET_REQUIRED",
                )
            expected_sequence = sequence + 1

        expected_sequence = self._after + 1
        for event in batch.events:
            sequence = int(event["AdapterSequence"])
            if sequence <= self._after:
                self._reset_required = True
                break
            if sequence != expected_sequence:
                self._reset_required = True
                break
            capture = self._builder.build(
                event,
                session_id=self._session_id,
                collector_id=self._collector_id,
            )
            if not self._source_identity:
                self._reset_required = True
                break
            ack = await self._submit(
                capture,
                source_cursor=SourceCursorMetadata(
                    source_identity=self._source_identity,
                    expected_previous_sequence=sequence - 1,
                    adapter_sequence=sequence,
                ),
            )
            if ack.status == "PERSISTED":
                persisted += 1
                self._after = sequence
                self._last_persisted_sequence = sequence
                expected_sequence = sequence + 1
            else:
                self._reset_required = True
                break

        continuity = "RESET_REQUIRED" if self._reset_required else "CONTIGUOUS"
        return OpenApiPollResult(
            event_count=len(batch.events),
            persisted_count=persisted,
            latest_sequence=self._after,
            overflow_detected=batch.overflow_detected,
            continuity_status=continuity,
        )
