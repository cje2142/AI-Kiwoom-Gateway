"""Central single-writer queue for Raw persistence."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.observability.runtime_metrics import (
    RuntimeMetricsRecorder,
    get_process_runtime_metrics,
)
from ai_kiwoom_gateway.storage.models import StorageAck
from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore


@dataclass
class _WriteRequest:
    capture: PendingRawCapture
    future: asyncio.Future[StorageAck]


class StorageWriter:
    def __init__(
        self,
        store: SQLiteStore,
        allocator: StoreSequenceAllocator,
        *,
        metrics: RuntimeMetricsRecorder | None = None,
    ) -> None:
        self._store = store
        self._allocator = allocator
        self._queue: asyncio.Queue[_WriteRequest | None] = asyncio.Queue()
        self._task: asyncio.Task[None] | None = None
        self._metrics = metrics or get_process_runtime_metrics()

    @property
    def metrics_snapshot(self) -> dict[str, object]:
        return self._metrics.snapshot()

    async def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        if self._task is None:
            return
        await self._queue.put(None)
        await self._task
        self._task = None

    async def submit(self, capture: PendingRawCapture) -> StorageAck:
        if self._task is None:
            raise StorageError("StorageWriter is not started")

        loop = asyncio.get_running_loop()
        future: asyncio.Future[StorageAck] = loop.create_future()
        await self._queue.put(_WriteRequest(capture, future))
        return await future

    async def _run(self) -> None:
        while True:
            item = await self._queue.get()
            if item is None:
                self._queue.task_done()
                break

            store_sequence: int | None = None
            try:
                store_sequence = await self._allocator.next_sequence()
                self._store.insert_raw_capture(
                    item.capture,
                    store_sequence=store_sequence,
                )
                ack = StorageAck(
                    status="PERSISTED",
                    capture_id=item.capture.capture_id,
                    store_sequence=store_sequence,
                    storage_location="SQLITE:raw_capture",
                )
                self._metrics.record_storage_pipeline_success()
            except Exception as exc:
                self._metrics.record_storage_pipeline_failure(type(exc).__name__)
                ack = StorageAck(
                    status="COLLECTED_NOT_PERSISTED",
                    capture_id=item.capture.capture_id,
                    store_sequence=store_sequence,
                    storage_location=None,
                    error_code=type(exc).__name__,
                )

            if not item.future.done():
                item.future.set_result(ack)
            self._queue.task_done()
