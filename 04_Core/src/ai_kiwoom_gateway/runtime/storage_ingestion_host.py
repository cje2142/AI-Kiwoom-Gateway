"""Lifecycle owner for StorageIngestionRuntime and collector runner tasks.

The host accepts already-constructed, offline-capable runner bindings. It does
not create transports, obtain tokens, connect to providers, or launch Ops
processes. Production wiring remains a separate approval gate.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, Awaitable, Callable

from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.runtime.storage_ingestion import StorageIngestionRuntime


RunnerFactory = Callable[[], Awaitable[Any]]


@dataclass(frozen=True)
class StorageRunnerBinding:
    """A named async runner task factory plus its explicit async close hook."""

    name: str
    run: RunnerFactory
    close: Callable[[], Awaitable[None]]

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("runner name must not be empty")


class StorageIngestionHost:
    """Own runner tasks and enforce storage-safe startup and shutdown order.

    Startup: storage runtime healthy -> launch runner tasks.
    Shutdown: reject new runner launches -> cancel runner tasks -> invoke each
    runner close hook -> wait for in-flight frame/capture handlers -> stop the
    storage runtime (which drains Writer and closes segments/session/store).
    """

    def __init__(
        self,
        runtime: StorageIngestionRuntime,
        *,
        runners: tuple[StorageRunnerBinding, ...] = (),
    ) -> None:
        self._runtime = runtime
        self._runners = runners
        self._state = "NEW"
        self._lock = asyncio.Lock()
        self._tasks: dict[str, asyncio.Task[Any]] = {}
        self._stop_task: asyncio.Task[None] | None = None
        self._runner_errors: list[BaseException] = []

    @property
    def state(self) -> str:
        return self._state

    @property
    def runner_states(self) -> dict[str, str]:
        return {
            name: (
                "DONE" if task.done()
                else "RUNNING" if not task.cancelled()
                else "CANCELLED"
            )
            for name, task in self._tasks.items()
        }

    async def start(self) -> None:
        async with self._lock:
            if self._state == "RUNNING":
                return
            if self._state != "NEW":
                raise StorageError(f"StorageIngestionHost cannot start from {self._state}")
            self._state = "STARTING"

        try:
            # No runner task is allowed to receive frames before storage is
            # fully initialized and the single writer reports RUNNING.
            await self._runtime.start()
            if self._runtime.state != "RUNNING":
                raise StorageError("storage runtime did not reach RUNNING")
            async with self._lock:
                for binding in self._runners:
                    task = asyncio.create_task(
                        binding.run(),
                        name=f"storage-runner-{binding.name}",
                    )
                    self._tasks[binding.name] = task
                self._state = "RUNNING"
        except BaseException as exc:
            self._state = "FAILED"
            cleanup_error: BaseException | None = None
            try:
            force_crashed=bool(errors),
                await self._runtime.stop(
                    notes=f"host startup failed: {type(exc).__name__}"
                )
            except BaseException as stop_exc:
                cleanup_error = stop_exc
            if cleanup_error is not None:
                raise StorageError("host startup and storage rollback failed") from cleanup_error
            raise

    async def stop(self, *, notes: str | None = None) -> None:
        async with self._lock:
            if self._state == "CLOSED":
                return
            if self._state == "NEW":
                self._state = "CLOSED"
                return
            if self._stop_task is None:
                self._state = "STOPPING"
                self._stop_task = asyncio.create_task(
                    self._finish_stop(notes=notes),
                    name="storage-ingestion-host-stop",
                )
            task = self._stop_task
        await asyncio.shield(task)

    async def _finish_stop(self, *, notes: str | None) -> None:
        errors: list[BaseException] = []
        # Stop intake first: runner task cancellation prevents new frames from
        # entering collectors. Existing frame handlers may still be awaiting
        # a StorageAck and are awaited below before Writer shutdown.
        tasks = list(self._tasks.values())
        for task in tasks:
            if not task.done():
                task.cancel()

        if tasks:
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for result in results:
                if isinstance(result, BaseException) and not isinstance(
                    result, asyncio.CancelledError
                ):
                    errors.append(result)

        # Explicit close is required even when run() was cancelled while
        # receive() was blocked. A failed close must not be hidden.
        for binding in reversed(self._runners):
            try:
                await binding.close()
            except BaseException as exc:
                errors.append(exc)

        # Every runner task is now complete, so frame processing and accepted
        # storage submits have settled. The Runtime owns Writer drain, segment
        # close, session finalization, and DB connection close.
        try:
            await self._runtime.stop(
                force_crashed=bool(errors),
                notes=notes or (
                    "; ".join(type(exc).__name__ for exc in errors)
                    if errors else "host shutdown"
                )
            )
        except BaseException as exc:
            errors.append(exc)

        self._runner_errors = errors
        self._state = "FAILED" if errors or self._runtime.state != "CLOSED" else "CLOSED"
        if self._state == "FAILED":
            raise StorageError("StorageIngestionHost shutdown failed") from (
                errors[0] if errors else None
            )
