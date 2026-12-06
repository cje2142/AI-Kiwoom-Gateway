"""Lifecycle owner for storage ingestion, collector operations and runner tasks.

No transports, tokens, network sessions, or Ops processes are constructed here.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, Awaitable, Callable

from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.runtime.storage_ingestion import StorageIngestionRuntime


RunnerFactory = Callable[[], Awaitable[Any]]
RunnerReadyWaiter = Callable[[], Awaitable[None]]


@dataclass(frozen=True)
class StorageRunnerBinding:
    name: str
    run: RunnerFactory
    close: Callable[[], Awaitable[None]]
    wait_ready: RunnerReadyWaiter | None = None

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("runner name must not be empty")


class StorageIngestionHost:
    """Own active operations, runner tasks, and storage-safe shutdown."""

    def __init__(
        self,
        runtime: StorageIngestionRuntime,
        *,
        runners: tuple[StorageRunnerBinding, ...] = (),
        rest_collectors: tuple[Any, ...] = (),
    ) -> None:
        names=[binding.name for binding in runners]
        if len(names) != len(set(names)):
            raise ValueError("runner names must be unique")
        self._runtime = runtime
        self._runners = runners
        self._rest_schedulers: list[Any] = []
        self._rest_collectors: dict[str, Any] = {}
        for collector in rest_collectors:
            collector_id = str(getattr(collector, "_collector_id", "")).strip()
            if not collector_id:
                raise ValueError("REST collectors must expose a non-empty _collector_id")
            if collector_id in self._rest_collectors:
                raise ValueError(f"duplicate REST collector id: {collector_id}")
            if not callable(getattr(collector, "collect", None)):
                raise TypeError("REST collectors must expose collect(request)")
            self._rest_collectors[collector_id] = collector
        self._state = "NEW"
        self._lock=asyncio.Lock()
        self._operation_condition=asyncio.Condition()
        self._accept_operations=False
        self._scheduler_drain_allowed=False
        self._drain_capability=object()
        self._active_operations=0
        self._tasks:dict[str,asyncio.Task[Any]]={}
        self._stop_task:asyncio.Task[None]|None=None
        self._runner_errors:list[BaseException]=[]
        self._runner_ready:dict[str,bool]={}
        self._runner_startup_timeout_sec=5.0
        self._runner_startup_monitors: dict[str, asyncio.Task[None]] = {}

    @property
    def state(self)->str:
        return self._state

    @property
    def active_operations(self)->int:
        return self._active_operations

    @property
    def health_snapshot(self)->dict[str,object]:
        runtime_health=self._runtime.health_snapshot
        runners=self.runner_states
        runner_healthy=all(value=="RUNNING" for value in runners.values())
        readiness = (
            "READY" if self._state == "RUNNING" and all(self._runner_ready.values())
            else "STARTING" if self._state in {"STARTING", "RUNNERS_STARTING"}
            else "FAILED" if self._state == "FAILED"
            else "NOT_READY"
        )
        return {
            "host_state": self._state,
            "readiness": readiness,
            "runtime": runtime_health,
            "active_operations": self._active_operations,
            "runners": runners,
            "runner_readiness": dict(self._runner_ready),
            "runners_healthy": runner_healthy,
            "healthy": (
                readiness == "READY"
                and bool(runtime_health.get("healthy"))
                and runner_healthy
            ),
        }

    @property
    def runner_states(self)->dict[str,str]:
        result={}
        for name,task in self._tasks.items():
            if task.cancelled():
                result[name]="CANCELLED"
            elif task.done():
                result[name]="FAILED" if task.exception() else "DONE"
            else:
                result[name]="RUNNING"
        return result

    async def start(self)->None:
        async with self._lock:
            if self._state=="RUNNING":
                return
            if self._state!="NEW":
                raise StorageError(f"StorageIngestionHost cannot start from {self._state}")
            self._state="STARTING"
        try:
            await self._runtime.start()
            if self._runtime.state!="RUNNING":
                raise StorageError("storage runtime did not reach RUNNING")
            async with self._lock:
                self._state = "RUNNERS_STARTING"
                for binding in self._runners:
                    self._runner_ready[binding.name] = False
                    self._tasks[binding.name] = asyncio.create_task(
                        binding.run(), name=f"storage-runner-{binding.name}"
                    )
            await self._await_runner_readiness()
            async with self._operation_condition:
                self._accept_operations=True
                self._operation_condition.notify_all()
            async with self._lock:
                self._state="RUNNING"
            self._start_runner_monitors()
        except BaseException as exc:
            self._state="FAILED"
            self._reject_operations()
            rollback_error=None
            try:
                await self._stop_started_runners()
                await self._runtime.stop(
                    force_crashed=True,
                    notes=f"host startup failed: {type(exc).__name__}",
                )
            except BaseException as stop_exc:
                rollback_error=stop_exc
            if rollback_error is not None:
                raise StorageError("host startup and storage rollback failed") from rollback_error
            raise

    def _start_runner_monitors(self) -> None:
        for name, task in self._tasks.items():
            if name in self._runner_startup_monitors:
                continue
            self._runner_startup_monitors[name] = asyncio.create_task(
                self._monitor_runner(name, task),
                name=f"storage-runner-monitor-{name}",
            )

    async def _monitor_runner(self, name: str, task: asyncio.Task[Any]) -> None:
        try:
            await task
        except asyncio.CancelledError:
            return
        except BaseException as exc:
            self._runner_errors.append(exc)
        finally:
            if self._state == "RUNNING":
                self._state = "FAILED"
                self._reject_operations()

    async def _await_runner_readiness(self) -> None:
        async def wait_one(binding: StorageRunnerBinding) -> None:
            task = self._tasks[binding.name]
            if binding.wait_ready is None:
                # Compatibility fallback: one event-loop turn only. New
                # operational runners must provide an explicit readiness signal.
                await asyncio.sleep(0)
                if task.done():
                    error = task.exception() if not task.cancelled() else None
                    raise StorageError(
                        f"Runner {binding.name} failed before readiness"
                    ) from error
            else:
                waiter = asyncio.create_task(
                    binding.wait_ready(), name=f"storage-runner-ready-{binding.name}"
                )
                done, _pending = await asyncio.wait(
                    (task, waiter),
                    timeout=self._runner_startup_timeout_sec,
                    return_when=asyncio.FIRST_COMPLETED,
                )
                if not done:
                    waiter.cancel()
                    await asyncio.gather(waiter, return_exceptions=True)
                    raise StorageError(f"Runner {binding.name} readiness timed out")
                if task in done:
                    waiter.cancel()
                    await asyncio.gather(waiter, return_exceptions=True)
                    error = task.exception() if not task.cancelled() else None
                    raise StorageError(
                        f"Runner {binding.name} exited before readiness"
                    ) from error
                await waiter
            if task.done():
                error = task.exception() if not task.cancelled() else None
                raise StorageError(f"Runner {binding.name} exited during readiness") from error
            self._runner_ready[binding.name] = True

        if not self._runners:
            return

        waiters = [asyncio.create_task(wait_one(binding)) for binding in self._runners]
        done, pending = await asyncio.wait(
            waiters,
            timeout=self._runner_startup_timeout_sec,
        )
        if pending:
            for waiter in pending:
                waiter.cancel()
            await asyncio.gather(*pending, return_exceptions=True)
            raise StorageError("Storage Runner readiness timed out")
        results = await asyncio.gather(*done, return_exceptions=True)
        failures = [result for result in results if isinstance(result, BaseException)]
        if failures:
            raise failures[0]

    async def _stop_started_runners(self) -> None:
        for task in self._tasks.values():
            if not task.done():
                task.cancel()
        if self._tasks:
            await asyncio.gather(*self._tasks.values(), return_exceptions=True)
        for binding in reversed(self._runners):
            try:
                await binding.close()
            except BaseException:
                # Preserve the original startup failure while still attempting
                # every reverse-order close before Runtime rollback.
                continue

    def _reject_operations(self)->None:
        self._accept_operations=False

    async def run_operation(self, operation: Callable[[], Awaitable[Any]])->Any:
        """Run one REST/scheduled operation under the host intake gate."""
        async with self._operation_condition:
            if not self._accept_operations or self._state != "RUNNING":
                raise StorageError("StorageIngestionHost is not accepting operations")
            self._active_operations+=1
        try:
            return await operation()
        finally:
            async with self._operation_condition:
                self._active_operations-=1
                self._operation_condition.notify_all()

    async def collect_rest(self, collector: Any, request: Any) -> Any:
        """Invoke a registered REST collector under the ordinary Host intake gate."""
        collector_id = str(getattr(collector, "_collector_id", "")).strip()
        registered = self._rest_collectors.get(collector_id)
        if registered is None or registered is not collector:
            raise StorageError("REST collector is not registered with StorageIngestionHost")

        async def operation() -> Any:
            return await collector.collect(request)

        return await self.run_operation(operation)

    async def _collect_rest_from_scheduler(
        self, collector: Any, request: Any, capability: object
    ) -> Any:
        """Admit only Host-created Scheduler submissions during owned shutdown."""
        if capability is not self._drain_capability:
            raise StorageError("Host scheduler capability is invalid")
        collector_id = str(getattr(collector, "_collector_id", "")).strip()
        if self._rest_collectors.get(collector_id) is not collector:
            raise StorageError("REST collector is not registered with StorageIngestionHost")

        async def operation() -> Any:
            return await collector.collect(request)

        if self._state == "RUNNING":
            return await self.run_operation(operation)
        if self._state != "STOPPING" or not self._scheduler_drain_allowed:
            raise StorageError("StorageIngestionHost is not accepting operations")
        async with self._operation_condition:
            if self._state != "STOPPING" or not self._scheduler_drain_allowed:
                raise StorageError("StorageIngestionHost is not accepting operations")
            self._active_operations += 1
        try:
            return await operation()
        finally:
            async with self._operation_condition:
                self._active_operations -= 1
                self._operation_condition.notify_all()

    def rest_submitter_for(self, collector: Any) -> Callable[[Any], Awaitable[Any]]:
        """Return a Host-gated callback for REST scheduler workers."""
        collector_id = str(getattr(collector, "_collector_id", "")).strip()
        registered = self._rest_collectors.get(collector_id)
        if registered is None or registered is not collector:
            raise StorageError("REST collector is not registered with StorageIngestionHost")

        async def collect(request: Any) -> Any:
            return await self._collect_rest_from_scheduler(
                collector, request, self._drain_capability
            )

        return collect

    def rest_schedule(self, collector: Any, *, schedule_id: str,
                      request_factory: Callable[[], Any], interval_sec: float,
                      min_interval_sec: float = 0.0) -> Any:
        """Build a schedule bound to this Host's in-flight REST gate."""
        from ai_kiwoom_gateway.scheduling.rest_scheduler import RestSchedule

        return RestSchedule(
            schedule_id=schedule_id,
            collector_id=str(getattr(collector, "_collector_id", "")),
            submit=self.rest_submitter_for(collector),
            request_factory=request_factory,
            interval_sec=interval_sec,
            min_interval_sec=min_interval_sec,
        )

    def attach_rest_scheduler(self, scheduler: Any) -> None:
        """Register a started/later-started scheduler for Host-owned shutdown."""
        if self._state != "NEW":
            raise StorageError("REST schedulers must be attached before Host.start()")
        if not callable(getattr(scheduler, "stop", None)):
            raise TypeError("REST scheduler must expose stop()")
        if not callable(getattr(scheduler, "begin_drain", None)):
            raise TypeError("REST scheduler must expose begin_drain()")
        if scheduler in self._rest_schedulers:
            raise ValueError("REST scheduler is already attached")
        self._rest_schedulers.append(scheduler)

    def submitter_for(self, collector: Any) -> Callable[[Any], Awaitable[Any]]:
        """Return a gated submit callback for non-runner realtime ingestion."""
        async def submit(capture: Any) -> Any:
            return await self.run_operation(lambda: self._runtime.submit(capture))
        return submit

    async def wait_for_operations(self)->None:
        async with self._operation_condition:
            await self._operation_condition.wait_for(lambda:self._active_operations==0)

    async def stop(self,*,notes:str|None=None)->None:
        async with self._lock:
            if self._state=="CLOSED":
                return
            if self._state=="NEW":
                self._state="CLOSED"
                return
            if self._stop_task is None:
                # Close normal intake and publish each Scheduler's STOPPING
                # state in this same transition, before _finish_stop is spawned.
                self._state="STOPPING"
                self._reject_operations()
                for scheduler in reversed(self._rest_schedulers):
                    begin_drain = getattr(scheduler, "begin_drain", None)
                    if not callable(begin_drain):
                        raise StorageError("attached REST scheduler lacks begin_drain()")
                    begin_drain()
                    mark_stopping = getattr(scheduler, "mark_stopping", None)
                    if callable(mark_stopping):
                        mark_stopping()
                self._stop_task=asyncio.create_task(
                    self._finish_stop(notes=notes),name="storage-ingestion-host-stop"
                )
            task=self._stop_task
        await asyncio.shield(task)

    async def _finish_stop(self,*,notes:str|None)->None:
        errors:list[BaseException]=[]

        # Scheduler admission was closed in the same transition as Host.stop().
        # Drain accepted work before closing collectors and Runtime.
        self._scheduler_drain_allowed=True
        try:
            for scheduler in reversed(self._rest_schedulers):
                try:
                    await scheduler.stop()
                except BaseException as exc:
                    errors.append(exc)
        finally:
            self._scheduler_drain_allowed=False
        # Stop all periodic runner loops and close their transports.
        for task in self._tasks.values():
            if not task.done():
                task.cancel()
        if self._tasks:
            results=await asyncio.gather(*self._tasks.values(),return_exceptions=True)
            for result in results:
                if isinstance(result,BaseException) and not isinstance(result,asyncio.CancelledError):
                    errors.append(result)

        # Runner monitors only observe tasks; collect their completion before
        # final Host state is published and prevent monitor tasks from leaking.
        if self._runner_startup_monitors:
            monitor_results = await asyncio.gather(
                *self._runner_startup_monitors.values(),
                return_exceptions=True,
            )
            for result in monitor_results:
                if isinstance(result, BaseException) and not isinstance(result, asyncio.CancelledError):
                    errors.append(result)

        for binding in reversed(self._runners):
            try:
                await binding.close()
            except BaseException as exc:
                errors.append(exc)

        # Scheduled REST operations are independently tracked because they
        # may not be owned by a long-running runner task.
        try:
            await self.wait_for_operations()
        except BaseException as exc:
            errors.append(exc)

        try:
            await self._runtime.stop(
                force_crashed=bool(errors),
                notes=notes or (
                    "; ".join(type(exc).__name__ for exc in errors)
                    if errors else "host shutdown"
                ),
            )
        except BaseException as exc:
            errors.append(exc)

        self._runner_errors=errors
        self._state="FAILED" if errors or self._runtime.state!="CLOSED" else "CLOSED"
        if self._state=="FAILED":
            raise StorageError("StorageIngestionHost shutdown failed") from (errors[0] if errors else None)
