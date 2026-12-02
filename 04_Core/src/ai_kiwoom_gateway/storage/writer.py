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


@dataclass(frozen=True)
class _StopSignal:
    """Private queue control item; it never consumes a store sequence."""


_STOP = _StopSignal()


class StorageWriter:
    """Owns a bounded intake queue and exactly one persistence worker."""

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
        self._queue: asyncio.Queue[_WriteRequest | _StopSignal] = asyncio.Queue(
            maxsize=queue_maxsize
        )
        self._task: asyncio.Task[None] | None = None
        self._state = _WriterState.NEW
        self._state_lock = asyncio.Lock()
        self._worker_done = asyncio.Event()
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
            self._worker_done.clear()
            try:
                self._task = asyncio.create_task(
                    self._run(),
                    name="ai-kiwoom-storage-writer",
                )
            except BaseException:
                self._state = _WriterState.FAILED
                self._worker_done.set()
                raise

    async def stop(self) -> None:
        async with self._state_lock:
            if self._state is _WriterState.CLOSED:
                return
            if self._state is _WriterState.NEW:
                self._state = _WriterState.CLOSED
                self._worker_done.set()
                return

            if self._state is _WriterState.RUNNING:
                self._state = _WriterState.CLOSING
                self._stop_task = asyncio.create_task(
                    self._finish_stop(),
                    name="ai-kiwoom-storage-writer-stop",
                )
            stop_task = self._stop_task
            task = self._task

        if stop_task is not None:
            try:
                await asyncio.shield(stop_task)
            except asyncio.CancelledError as exc:
                # A cancelled worker task propagates through the coordinator.
                # Do not confuse it with cancellation of this caller.
                if self._worker_error is not None:
                    raise StorageError(
                        "StorageWriter worker failed"
                    ) from self._worker_error
                raise exc
        elif task is not None:
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError as exc:
                if self._worker_error is not None:
                    raise StorageError(
                        "StorageWriter worker failed"
                    ) from self._worker_error
                raise exc

        if self._worker_error is not None:
            raise StorageError("StorageWriter worker failed") from self._worker_error

    async def _finish_stop(self) -> None:
        task = self._task
        try:
            # Stop intake was closed under _state_lock. Awaiting queue.put
            # applies backpressure if the bounded queue is full; the worker
            # consumes accepted writes first and then exits on this signal.
            await self._queue.put(_STOP)
            await self._worker_done.wait()
            if task is not None:
                try:
                    await task
                except asyncio.CancelledError as exc:
                    # The worker itself may have been cancelled. The stop
                    # coordinator is shielded from caller cancellation.
                    if self._worker_error is not None:
                        raise StorageError(
                            "StorageWriter worker failed"
                        ) from self._worker_error
                    raise exc
        except asyncio.CancelledError:
            raise
        except Exception:
            async with self._state_lock:
                self._state = _WriterState.FAILED
            raise
        else:
            async with self._state_lock:
                if self._worker_error is None:
                    self._state = _WriterState.CLOSED
                else:
                    self._state = _WriterState.FAILED

    async def submit(self, capture: PendingRawCapture) -> StorageAck:
        loop = asyncio.get_running_loop()
        future: asyncio.Future[StorageAck] = loop.create_future()
        request = _WriteRequest(capture, future)

        # Admission and transition to CLOSING are serialized by the same lock.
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

        # Cancellation belongs to the caller, not to an already accepted write.
        return await asyncio.shield(future)

    async def _run(self) -> None:
        current: _WriteRequest | None = None
        try:
            while True:
                item = await self._queue.get()
                if item is _STOP:
                    self._queue.task_done()
                    return

                current = item
                try:
                    await self._persist_request(current)
                except BaseException:
                    self._queue.task_done()
                    raise
                else:
                    self._queue.task_done()
                    current = None
        except asyncio.CancelledError as exc:
            self._record_worker_failure(exc, current)
            raise
        except Exception as exc:
            self._record_worker_failure(exc, current)
        finally:
            # A stop signal may already be queued when a fatal worker error
            # occurs. Drain all queued writes and control items before
            # publishing worker completion.
            self._fail_queued_requests()
            if self._worker_error is not None:
                async with self._state_lock:
                    self._state = _WriterState.FAILED
            self._worker_done.set()

    def _record_worker_failure(
        self,
        exc: BaseException,
        current: _WriteRequest | None,
    ) -> None:
        self._worker_error = exc
        self._metrics.record_storage_pipeline_failure(
            f"StorageWriterWorker:{type(exc).__name__}"
        )
        if current is not None:
            self._settle_failure(current, "StorageWriterWorkerFailed")
        # State transition is finalized in _run's finally block without
        # awaiting the state lock, avoiding a worker/stop lock dependency.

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
                break
            try:
                if item is not _STOP:
                    self._settle_failure(item, "StorageWriterWorkerFailed")
            finally:
                self._queue.task_done()
