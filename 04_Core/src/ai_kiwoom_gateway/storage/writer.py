"""Central bounded single-writer queue for Raw persistence."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from enum import Enum

from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.observability.runtime_metrics import (
    RuntimeMetricsRecorder,
    get_process_runtime_metrics,
)
from ai_kiwoom_gateway.storage.models import StorageAck
from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore


class _WriterState(str, Enum):
    NEW = "NEW"
    RUNNING = "RUNNING"
    CLOSING = "CLOSING"
    CLOSED = "CLOSED"
    FAILED = "FAILED"


@dataclass
class _WriteRequest:
    capture: PendingRawCapture
    future: asyncio.Future[StorageAck]


class StorageWriter:
    """Owns a bounded intake queue and one persistence worker.

    A request is accepted only when it has been placed on the queue. Sequence
    allocation happens later, inside the worker, so queue saturation never
    consumes a store_sequence value.
    """

    def __init__(
        self,
        store: SQLiteStore,
        allocator: StoreSequenceAllocator,
        *,
        queue_maxsize: int = 1024,
        metrics: RuntimeMetricsRecorder | None = None,
    ) -> None:
        if queue_maxsize <= 0:
            raise ValueError("queue_maxsize must be > 0")
        self._store = store
        self._allocator = allocator
        self._queue: asyncio.Queue[_WriteRequest | None] = asyncio.Queue(
            maxsize=queue_maxsize
        )
        self._task: asyncio.Task[None] | None = None
        self._state = _WriterState.NEW
        self._state_lock = asyncio.Lock()
        self._stop_task: asyncio.Task[None] | None = None
        self._worker_error: BaseException | None = None
        self._metrics = metrics or get_process_runtime_metrics()

    @property
    def metrics_snapshot(self) -> dict[str, object]:
        return self._metrics.snapshot()

    @property
    def state(self) -> str:
        return self._state.value

    @property
    def queue_size(self) -> int:
        return self._queue.qsize()

    async def start(self) -> None:
        async with self._state_lock:
            if self._state is _WriterState.RUNNING:
                return
            if self._state is not _WriterState.NEW:
                raise StorageError(
                    f"StorageWriter cannot start from {self._state.value}"
                )
            self._state = _WriterState.RUNNING
            try:
                self._task = asyncio.create_task(
                    self._run(),
                    name="ai-kiwoom-storage-writer",
                )
            except BaseException:
                self._state = _WriterState.FAILED
                raise

    async def stop(self) -> None:
        async with self._state_lock:
            if self._state is _WriterState.CLOSED:
                return
            if self._state is _WriterState.NEW:
                self._state = _WriterState.CLOSED
                return
            if self._state is _WriterState.FAILED:
                task = self._task
                stop_task = None
            elif self._state is _WriterState.RUNNING:
                self._state = _WriterState.CLOSING
                task = self._task
                self._stop_task = asyncio.create_task(
                    self._finish_stop(task),
                    name="ai-kiwoom-storage-writer-stop",
                )
                stop_task = self._stop_task
            else:
                task = self._task
                stop_task = self._stop_task

        if stop_task is not None:
            await asyncio.shield(stop_task)
        elif task is not None:
            await asyncio.shield(task)

        if self._worker_error is not None:
            raise StorageError("StorageWriter worker failed") from self._worker_error

    async def _finish_stop(self, task: asyncio.Task[None] | None) -> None:
        if task is None:
            async with self._state_lock:
                self._state = _WriterState.CLOSED
            return

        try:
            if not task.done():
                # Wait for already accepted requests without inserting a
                # sentinel into a possibly full bounded queue. Once drained,
                # the worker is idle and the sentinel admission is immediate.
                await self._queue.join()
                await self._queue.put(None)
            await task
        except BaseException:
            async with self._state_lock:
                if self._state is not _WriterState.FAILED:
                    self._state = _WriterState.FAILED
            raise
        else:
            async with self._state_lock:
                if self._state is not _WriterState.FAILED:
                    self._state = _WriterState.CLOSED

    async def submit(self, capture: PendingRawCapture) -> StorageAck:
        loop = asyncio.get_running_loop()
        future: asyncio.Future[StorageAck] = loop.create_future()
        request = _WriteRequest(capture, future)

        # Non-blocking admission is deliberate: queue saturation is an
        # immediate persistence rejection, not an unbounded wait.
        async with self._state_lock:
            if self._state is not _WriterState.RUNNING:
                raise StorageError(
                    f"StorageWriter does not accept submissions in {self._state.value}"
                )
            try:
                self._queue.put_nowait(request)
            except asyncio.QueueFull:
                self._metrics.record_storage_pipeline_failure("StorageQueueFull")
                return StorageAck(
                    status="COLLECTED_NOT_PERSISTED",
                    capture_id=capture.capture_id,
                    store_sequence=None,
                    storage_location=None,
                    error_code="StorageQueueFull",
                )

        # A caller cancellation does not cancel the accepted persistence
        # request. The worker still settles the Future after processing.
        return await asyncio.shield(future)

    async def _run(self) -> None:
        current: _WriteRequest | None = None
        try:
            while True:
                item = await self._queue.get()
                current = item if item is not None else None
                try:
                    if item is None:
                        return
                    await self._persist_request(item)
                finally:
                    self._queue.task_done()
                    current = None
        except asyncio.CancelledError as exc:
            self._worker_error = exc
            self._metrics.record_storage_pipeline_failure(
                "StorageWriterWorker:Cancelled"
            )
            if current is not None:
                self._settle_failure(current, "StorageWriterWorkerFailed")
            self._fail_queued_requests()
            async with self._state_lock:
                self._state = _WriterState.FAILED
            raise
        except Exception as exc:
            self._worker_error = exc
            self._metrics.record_storage_pipeline_failure(
                f"StorageWriterWorker:{type(exc).__name__}"
            )
            if current is not None:
                self._settle_failure(current, "StorageWriterWorkerFailed")
            self._fail_queued_requests()
            async with self._state_lock:
                self._state = _WriterState.FAILED

    async def _persist_request(self, item: _WriteRequest) -> None:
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

    @staticmethod
    def _settle_failure(item: _WriteRequest, error_code: str) -> None:
        if not item.future.done():
            item.future.set_result(
                StorageAck(
                    status="COLLECTED_NOT_PERSISTED",
                    capture_id=item.capture.capture_id,
                    store_sequence=None,
                    storage_location=None,
                    error_code=error_code,
                )
            )

    def _fail_queued_requests(self) -> None:
        while True:
            try:
                item = self._queue.get_nowait()
            except asyncio.QueueEmpty:
                return
            try:
                if item is not None:
                    self._settle_failure(item, "StorageWriterWorkerFailed")
            finally:
                self._queue.task_done()
