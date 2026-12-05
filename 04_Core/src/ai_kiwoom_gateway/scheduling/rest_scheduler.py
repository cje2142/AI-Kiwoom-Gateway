"""Host-gated asynchronous scheduler for read-only REST collectors.

The scheduler owns periodic trigger tasks and a bounded request queue. It does
not create transports, obtain tokens, construct requests, or enable live/Ops
collection. Callers provide immutable CollectorRequest objects and must supply
the StorageIngestionHost-provided submit callback.
"""
from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from ai_kiwoom_gateway.errors import StorageError


RestSubmitter = Callable[..., Awaitable[Any]]
RequestFactory = Callable[[], Any]


@dataclass(frozen=True)
class RestSchedule:
    """One periodic REST collection definition."""

    schedule_id: str
    collector_id: str
    submit: RestSubmitter
    request_factory: RequestFactory
    interval_sec: float
    submit_binding: Any | None = None
    min_interval_sec: float = 0.0
    request_factory_identity: Any | None = None
    manifest_sha256: str | None = None

    def __post_init__(self) -> None:
        if not self.schedule_id.strip():
            raise ValueError("schedule_id must not be empty")
        if not self.collector_id.strip():
            raise ValueError("collector_id must not be empty")
        if self.interval_sec <= 0:
            raise ValueError("interval_sec must be > 0")
        if self.min_interval_sec < 0:
            raise ValueError("min_interval_sec must be >= 0")
        if not callable(self.submit) or not callable(self.request_factory):
            raise TypeError("submit and request_factory must be callable")
        if self.submit_binding is not None:
            from ai_kiwoom_gateway.runtime.storage_ingestion_host import RestSubmitterBinding
            if type(self.submit_binding) is not RestSubmitterBinding:
                raise TypeError("submit_binding must be RestSubmitterBinding")
            if self.submit_binding.callback is not self.submit:
                raise ValueError("submit callback must match explicit submit binding")
        if self.request_factory_identity is not None and not self.manifest_sha256:
            raise ValueError("manifest_sha256 is required with request_factory_identity")
        if self.manifest_sha256 is not None and self.request_factory_identity is None:
            raise ValueError("request_factory_identity is required with manifest_sha256")


@dataclass(frozen=True)
class RestScheduleResult:
    schedule_id: str
    status: str
    value: Any = None
    error_type: str | None = None


class RestScheduler:
    """Periodic scheduler with backpressure, rate limiting and overlap control.

    Trigger loops only enqueue requests. A bounded worker queue applies
    backpressure and serializes work for each collector. A cancelled caller
    cannot cancel the shared scheduler shutdown task.
    """

    def __init__(
        self,
        schedules: tuple[RestSchedule, ...],
        *,
        queue_maxsize: int = 64,
        idle_poll_sec: float = 0.01,
    ) -> None:
        if queue_maxsize <= 0:
            raise ValueError("queue_maxsize must be > 0")
        if idle_poll_sec <= 0:
            raise ValueError("idle_poll_sec must be > 0")
        ids = [item.schedule_id for item in schedules]
        if len(ids) != len(set(ids)):
            raise ValueError("schedule_id values must be unique")
        # A Collector has one rate-limit policy even when several schedules
        # target it. Reject ambiguous configurations instead of depending on
        # which schedule happened to be dequeued last.
        collector_intervals: dict[str, float] = {}
        for item in schedules:
            configured = collector_intervals.setdefault(
                item.collector_id, item.min_interval_sec
            )
            if configured != item.min_interval_sec:
                raise ValueError(
                    "all schedules for a collector_id must use the same min_interval_sec"
                )
        self._collector_min_interval = collector_intervals
        self._schedules = schedules
        self._queue: asyncio.Queue[tuple[RestSchedule, Any] | None] = (
            asyncio.Queue(maxsize=queue_maxsize)
        )
        self._idle_poll_sec = idle_poll_sec
        self._state = "NEW"
        self._accepting = False
        self._draining = False
        self._runner_tasks: dict[str, asyncio.Task[None]] = {};
        self._worker_task: asyncio.Task[None] | None = None
        self._stop_task: asyncio.Task[None] | None = None
        self._stop_lock = asyncio.Lock()
        self._collector_locks: dict[str, asyncio.Lock] = {}
        self._last_started: dict[str, float] = {}
        self._last_error: dict[str, str] = {}
        self._completed = 0
        self._rejected = 0
        self._in_flight = 0
        self._results: asyncio.Queue[RestScheduleResult] = asyncio.Queue()
        self._first_submission_events: dict[str, asyncio.Event] = {
            item.schedule_id: asyncio.Event() for item in schedules
        }

    @property
    def state(self) -> str:
        return self._state

    def begin_drain(self) -> None:
        """Stop new periodic ticks while allowing already queued work to drain."""
        if self._state not in {"RUNNING", "STOPPING"}:
            return
        self._draining = True
        self._accepting = False
        self.mark_stopping()

    def mark_stopping(self) -> None:
        """Publish STOPPING synchronously after intake has been closed."""
        if self._state in {"STARTING", "RUNNING"}:
            self._state = "STOPPING"
            self._accepting = False
            self._draining = True

    @property
    def health_snapshot(self) -> dict[str, object]:
        return {
            "state": self._state,
            "accepting": self._accepting,
            "draining": self._draining,
            "queue_depth": self._queue.qsize(),
            "queue_capacity": self._queue.maxsize,
            "in_flight": self._in_flight,
            "completed": self._completed,
            "rejected": self._rejected,
            "runner_states": {
                name: "FAILED" if task.done() and not task.cancelled()
                and task.exception() is not None else
                "CANCELLED" if task.cancelled() else
                "DONE" if task.done() else "RUNNING"
                for name, task in self._runner_tasks.items()
            },
            "last_error_types": dict(self._last_error),
        }

    async def start(self) -> None:
        if self._state == "RUNNING":
            return
        if self._state != "NEW":
            raise StorageError(f"RestScheduler cannot start from {self._state}")
        self._state = "STARTING"
        self._accepting = True
        try:
            # Construct first requests before reporting RUNNING. No background
            # ticker is required to make the first collection eligible.
            initial_items: list[tuple[RestSchedule, Any]] = []
            loop = asyncio.get_running_loop()
            first_run_at: dict[str, float] = {}
            for schedule in self._schedules:
                try:
                    initial_items.append((schedule, schedule.request_factory()))
                except Exception as exc:
                    self._last_error[schedule.schedule_id] = type(exc).__name__
                    await self._results.put(
                        RestScheduleResult(
                            schedule.schedule_id,
                            "REQUEST_BUILD_FAILED",
                            error_type=type(exc).__name__,
                        )
                    )
                first_run_at[schedule.schedule_id] = loop.time() + schedule.interval_sec

            worker_ready = asyncio.Event()
            self._worker_task = asyncio.create_task(
                self._worker(worker_ready), name="rest-scheduler-worker"
            )
            # Wait only for worker-task startup, never for collector I/O.
            await worker_ready.wait()

            # Queue the immediate first tick. start() guarantees enqueueing,
            # not submit-callback entry; observe that separately via
            # wait_for_first_submission().
            for schedule, request in initial_items:
                try:
                    self._queue.put_nowait((schedule, request))
                except asyncio.QueueFull:
                    self._rejected += 1
                    self._last_error[schedule.schedule_id] = "QUEUE_FULL"
            for schedule in self._schedules:
                self._runner_tasks[schedule.schedule_id] = asyncio.create_task(
                    self._run_schedule(schedule, first_run_at[schedule.schedule_id]),
                    name=f"rest-schedule-{schedule.schedule_id}",
                )
            self._state = "RUNNING"
        except BaseException:
            self._accepting = False
            self._state = "FAILED"
            await self._cancel_tasks()
            raise

    async def _run_schedule(self, schedule: RestSchedule, first_run_at: float) -> None:
        loop = asyncio.get_running_loop()
        next_run = first_run_at
        while self._accepting:
            delay = next_run - loop.time()
            if delay > 0:
                await asyncio.sleep(delay)
            if not self._accepting:
                break
            try:
                request = schedule.request_factory()
                self._queue.put_nowait((schedule, request))
            except asyncio.QueueFull:
                self._rejected += 1
                self._last_error[schedule.schedule_id] = "QUEUE_FULL"
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self._last_error[schedule.schedule_id] = type(exc).__name__
                await self._results.put(
                    RestScheduleResult(
                        schedule.schedule_id,
                        "REQUEST_BUILD_FAILED",
                        error_type=type(exc).__name__,
                    )
                )
            next_run += schedule.interval_sec
            # Do not busy-loop to catch up missed intervals.
            if next_run < loop.time():
                next_run = loop.time() + schedule.interval_sec

    async def _worker(self, ready: asyncio.Event) -> None:
        # Signal readiness immediately before awaiting the bounded queue.
        ready.set()
        while True:
            item = await self._queue.get()
            try:
                if item is None:
                    return
                schedule, request = item
                await self._execute(schedule, request)
            finally:
                self._queue.task_done()

    async def _execute(self, schedule: RestSchedule, request: Any) -> None:
        lock = self._collector_locks.setdefault(
            schedule.collector_id, asyncio.Lock()
        )
        if lock.locked():
            self._rejected += 1
            self._last_error[schedule.schedule_id] = "OVERLAP_REJECTED"
            await self._results.put(
                RestScheduleResult(schedule.schedule_id, "OVERLAP_REJECTED")
            )
            return
        async with lock:
            loop = asyncio.get_running_loop()
            now = loop.time()
            last = self._last_started.get(schedule.collector_id)
            min_interval = self._collector_min_interval[schedule.collector_id]
            if last is not None:
                wait = min_interval - (now - last)
                if wait > 0:
                    await asyncio.sleep(wait)
            if not self._accepting and not self._draining:
                self._rejected += 1
                await self._results.put(
                    RestScheduleResult(schedule.schedule_id, "STOPPING_REJECTED")
                )
                return
            self._last_started[schedule.collector_id] = loop.time()
            self._in_flight += 1
            try:
                # Invoke the public submit callback with its documented single
                # request argument. Host-bound submitters close over drain
                # admission internally; plain callbacks need no private keyword.
                async def observe_submit() -> Any:
                    self._first_submission_events[schedule.schedule_id].set()
                    return await schedule.submit(request)

                submit_task = asyncio.create_task(observe_submit())
                value = await submit_task
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self._last_error[schedule.schedule_id] = type(exc).__name__
                await self._results.put(
                    RestScheduleResult(
                        schedule.schedule_id,
                        "FAILED",
                        error_type=type(exc).__name__,
                    )
                )
            else:
                self._completed += 1
                await self._results.put(
                    RestScheduleResult(schedule.schedule_id, "COMPLETED", value=value)
                )
            finally:
                self._in_flight -= 1

    async def wait_for_first_submission(
        self, schedule_id: str, *, timeout: float | None = None
    ) -> None:
        """Wait until a schedule enters its first submit callback.

        This observation does not block start() and does not imply completion
        or persistence of the request.
        """
        event = self._first_submission_events.get(schedule_id)
        if event is None:
            raise KeyError(f"unknown schedule_id: {schedule_id}")
        waiter = event.wait()
        if timeout is None:
            await waiter
        else:
            await asyncio.wait_for(waiter, timeout=timeout)

    async def get_result(self) -> RestScheduleResult:
        return await self._results.get()

    async def stop(self) -> None:
        async with self._stop_lock:
            if self._state == "CLOSED":
                return
            if self._state == "NEW":
                self._state = "CLOSED"
                return
            if self._stop_task is None:
                self._state = "STOPPING"
                self._accepting = False
                self._draining = True
                self._stop_task = asyncio.create_task(
                    self._finish_stop(), name="rest-scheduler-stop"
                )
            task = self._stop_task
        await asyncio.shield(task)

    async def _finish_stop(self) -> None:
        errors: list[BaseException] = []
        self._accepting = False
        for task in self._runner_tasks.values():
            task.cancel()
        runner_results = await asyncio.gather(
            *self._runner_tasks.values(), return_exceptions=True
        )
        errors.extend(
            item for item in runner_results
            if isinstance(item, BaseException)
            and not isinstance(item, asyncio.CancelledError)
        )

        try:
            await self._queue.join()
            if self._worker_task is not None:
                await self._queue.put(None)
                await self._worker_task
        except BaseException as exc:
            errors.append(exc)
            if self._worker_task is not None and not self._worker_task.done():
                self._worker_task.cancel()
                await asyncio.gather(self._worker_task, return_exceptions=True)

        self._state = "FAILED" if errors else "CLOSED"
        if errors:
            raise StorageError("RestScheduler shutdown failed") from errors[0]

    async def _cancel_tasks(self) -> None:
        tasks = list(self._runner_tasks.values())
        if self._worker_task is not None:
            tasks.append(self._worker_task)
        for task in tasks:
            if not task.done():
                task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
