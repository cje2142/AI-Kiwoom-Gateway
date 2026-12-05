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


@dataclass(frozen=True)
class RestSubmitterBinding:
    host: Any
    collector: Any
    callback: Callable[[Any], Awaitable[Any]]

    def __post_init__(self) -> None:
        if self.host is None or self.collector is None:
            raise ValueError("REST submitter dependencies must not be None")
        collector_id = str(getattr(self.collector, "_collector_id", "")).strip()
        if not collector_id or getattr(self.host, "_rest_collectors", {}).get(collector_id) is not self.collector:
            raise ValueError("REST submitter collector must be registered with its Host")
        if not callable(self.callback):
            raise TypeError("REST submitter callback must be callable")


@dataclass(frozen=True)
class StorageRunnerBinding:
    name: str
    runner: Any
    run: RunnerFactory
    close: Callable[[], Awaitable[None]]

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("runner name must not be empty")
        if self.runner is None:
            raise ValueError("runner reference must not be None")
        if not callable(getattr(self.runner, "run", None)):
            raise TypeError("runner reference must expose run()")
        if not callable(getattr(self.runner, "close", None)):
            raise TypeError("runner reference must expose close()")
        if not callable(self.run) or not callable(self.close):
            raise TypeError("runner binding callbacks must be callable")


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
        return {
            "host_state": self._state,
            "runtime": runtime_health,
            "active_operations": self._active_operations,
            "runners": runners,
            "runners_healthy": runner_healthy,
            "healthy": (
                self._state=="RUNNING"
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
            async with self._operation_condition:
                self._accept_operations=True
                self._operation_condition.notify_all()
            async with self._lock:
                for binding in self._runners:
                    self._tasks[binding.name]=asyncio.create_task(
                        binding.run(), name=f"storage-runner-{binding.name}"
                    )
                self._state="RUNNING"
        except BaseException as exc:
            self._state="FAILED"
            self._reject_operations()
            rollback_error=None
            try:
                await self._runtime.stop(
                    force_crashed=True,
                    notes=f"host startup failed: {type(exc).__name__}",
                )
            except BaseException as stop_exc:
                rollback_error=stop_exc
            if rollback_error is not None:
                raise StorageError("host startup and storage rollback failed") from rollback_error
            raise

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
        """Return a callable Host-gated callback for REST scheduler workers."""
        return self.rest_submitter_binding_for(collector).callback

    def rest_submitter_binding_for(self, collector: Any) -> RestSubmitterBinding:
        """Return an explicit Host/Collector-bound callback contract."""
        collector_id = str(getattr(collector, "_collector_id", "")).strip()
        registered = self._rest_collectors.get(collector_id)
        if registered is None or registered is not collector:
            raise StorageError("REST collector is not registered with StorageIngestionHost")

        async def collect(request: Any) -> Any:
            return await self._collect_rest_from_scheduler(
                collector, request, self._drain_capability
            )

        return RestSubmitterBinding(host=self, collector=collector, callback=collect)

    def rest_schedule(self, collector: Any, *, schedule_id: str,
                      request_factory: Callable[[], Any], interval_sec: float,
                      min_interval_sec: float = 0.0,
                      request_factory_identity: Any | None = None,
                      manifest_sha256: str | None = None) -> Any:
        """Build a schedule bound to this Host's in-flight REST gate."""
        from ai_kiwoom_gateway.scheduling.rest_scheduler import RestSchedule

        submit_binding = self.rest_submitter_binding_for(collector)
        return RestSchedule(
            schedule_id=schedule_id,
            collector_id=str(getattr(collector, "_collector_id", "")),
            submit=submit_binding.callback,
            request_factory=request_factory,
            interval_sec=interval_sec,
            min_interval_sec=min_interval_sec,
            request_factory_identity=request_factory_identity,
            manifest_sha256=manifest_sha256,
            submit_binding=submit_binding,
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
