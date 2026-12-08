"""Fakeable process ownership contract for the dedicated Storage Host supervisor.

This module is deliberately inert. It never launches, signals, terminates, or
connects to a process. A separately reviewed Windows adapter must implement
the ProcessBackend protocol before any local operator-controlled activation.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from enum import Enum
from typing import Protocol


class StorageSupervisorError(RuntimeError):
    """Raised when Storage Host process ownership cannot be proven."""


class SupervisorState(str, Enum):
    NEW = "NEW"
    STARTING = "STARTING"
    READY = "READY"
    STOPPING = "STOPPING"
    CLOSED = "CLOSED"
    FAILED = "FAILED"


@dataclass(frozen=True)
class ProcessIdentity:
    pid: int
    creation_time_ns: int
    executable: str
    command_fingerprint: str

    def __post_init__(self) -> None:
        if isinstance(self.pid, bool) or self.pid <= 0:
            raise ValueError("pid must be a positive integer")
        if isinstance(self.creation_time_ns, bool) or self.creation_time_ns <= 0:
            raise ValueError("process creation time must be positive")
        for name in ("executable", "command_fingerprint"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be non-empty")


@dataclass(frozen=True)
class ProcessOwnerRecord:
    schema_version: str
    instance_id: str
    identity: ProcessIdentity

    def __post_init__(self) -> None:
        if self.schema_version != "1":
            raise ValueError("unsupported owner record schema")
        if not isinstance(self.instance_id, str) or not self.instance_id.strip():
            raise ValueError("instance_id must be non-empty")


class ProcessBackend(Protocol):
    """Injected process inspection/launch adapter; tests use fake backends."""

    parent_crash_containment_proven: bool

    async def launch(self) -> ProcessIdentity: ...
    async def inspect(self, pid: int) -> ProcessIdentity | None: ...
    async def wait_exit(self, identity: ProcessIdentity, timeout_sec: float) -> bool: ...
    async def terminate(self, identity: ProcessIdentity) -> None: ...


class OwnerRecordStore(Protocol):
    """Atomic owner record storage. Implementations must use create-if-absent."""

    async def create_exclusive(self, record: ProcessOwnerRecord) -> bool: ...
    async def read(self) -> ProcessOwnerRecord | None: ...
    async def remove_if_matches(self, record: ProcessOwnerRecord) -> bool: ...


class HostReadiness(Protocol):
    async def wait_ready(self, timeout_sec: float) -> None: ...
    async def wait_failed(self, timeout_sec: float) -> bool: ...
    async def stop(self) -> None: ...


class StorageHostSupervisor:
    """Fail-closed single-process supervisor with an injected Host readiness bridge.

    Construction is inert. No filesystem, OS process, or network operation is
    performed until start(). Backend and owner-store operations are abstract,
    allowing deterministic tests without launching the real Adapter or Host.
    """

    def __init__(
        self,
        *,
        backend: ProcessBackend,
        owner_store: OwnerRecordStore,
        host: HostReadiness,
        instance_id: str,
        expected_executable: str,
        expected_command_fingerprint: str,
        startup_timeout_sec: float = 10.0,
        shutdown_timeout_sec: float = 10.0,
    ) -> None:
        for name, value in (
            ("instance_id", instance_id),
            ("expected_executable", expected_executable),
            ("expected_command_fingerprint", expected_command_fingerprint),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be non-empty")
        for name, value in (
            ("startup_timeout_sec", startup_timeout_sec),
            ("shutdown_timeout_sec", shutdown_timeout_sec),
        ):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
                raise ValueError(f"{name} must be positive")
        self._backend = backend
        self._owner_store = owner_store
        self._host = host
        self._instance_id = instance_id
        self._expected_executable = expected_executable
        self._expected_command_fingerprint = expected_command_fingerprint
        self._startup_timeout_sec = float(startup_timeout_sec)
        self._shutdown_timeout_sec = float(shutdown_timeout_sec)
        self._state = SupervisorState.NEW
        self._identity: ProcessIdentity | None = None
        self._owner_record: ProcessOwnerRecord | None = None
        self._lock = asyncio.Lock()
        self._exit_monitor: asyncio.Task[None] | None = None
        self._failure_reason: str | None = None

    @property
    def state(self) -> SupervisorState:
        return self._state

    @property
    def failure_reason(self) -> str | None:
        return self._failure_reason

    @property
    def health_snapshot(self) -> dict[str, object]:
        return {
            "supervisor_state": self._state.value,
            "process_owned": self._identity is not None,
            "pid": self._identity.pid if self._identity else None,
            "failure_reason": self._failure_reason,
            "ready": self._state is SupervisorState.READY,
        }

    async def start(self) -> None:
        async with self._lock:
            if self._state is SupervisorState.READY:
                await self._verify_owned_process()
                return
            if self._state is not SupervisorState.NEW:
                raise StorageSupervisorError(f"cannot start from {self._state.value}")
            if getattr(self._backend, "parent_crash_containment_proven", False) is not True:
                self._failure_reason = "LaunchContainmentUnproven"
                self._state = SupervisorState.FAILED
                raise StorageSupervisorError(
                    "Storage Host launch blocked: parent-crash containment is unproven"
                )
            self._state = SupervisorState.STARTING

        record: ProcessOwnerRecord | None = None
        launched_identity: ProcessIdentity | None = None
        try:
            existing = await self._owner_store.read()
            if existing is not None:
                observed = await self._backend.inspect(existing.identity.pid)
                if observed == existing.identity:
                    raise StorageSupervisorError("Storage Host process is already owned")
                # Never delete a stale record automatically: that could race
                # with an operator or another supervisor resolving PID reuse.
                raise StorageSupervisorError("owner record is stale or process identity changed; manual reconciliation required")

            launched_identity = await self._backend.launch()
            self._validate_identity(launched_identity)
            record = ProcessOwnerRecord("1", self._instance_id, launched_identity)
            if not await self._owner_store.create_exclusive(record):
                raise StorageSupervisorError("duplicate Storage Host start rejected by atomic owner record")
            self._identity = launched_identity
            self._owner_record = record

            await asyncio.wait_for(
                self._host.wait_ready(self._startup_timeout_sec),
                timeout=self._startup_timeout_sec,
            )
            await self._verify_owned_process()
            self._state = SupervisorState.READY
            self._exit_monitor = asyncio.create_task(
                self._monitor_exit(launched_identity),
                name="storage-host-supervisor-exit-monitor",
            )
        except BaseException as exc:
            self._failure_reason = type(exc).__name__
            self._state = SupervisorState.FAILED
            try:
                await self._rollback_start(record, launched_identity)
            except BaseException as rollback_exc:
                # Preserve the startup failure and include the failed rollback
                # state in the message; the rollback exception remains chained.
                raise StorageSupervisorError(
                    f"supervisor startup failed ({exc}); rollback failed ({rollback_exc})"
                ) from rollback_exc
            raise

    def _validate_identity(self, identity: ProcessIdentity) -> None:
        if not isinstance(identity, ProcessIdentity):
            raise StorageSupervisorError("process backend returned an invalid identity")
        if identity.executable.casefold() != self._expected_executable.casefold():
            raise StorageSupervisorError("child executable identity mismatch")
        if identity.command_fingerprint != self._expected_command_fingerprint:
            raise StorageSupervisorError("child command fingerprint mismatch")

    async def _verify_owned_process(self) -> ProcessIdentity:
        if self._identity is None:
            raise StorageSupervisorError("no child process is owned")
        observed = await self._backend.inspect(self._identity.pid)
        if observed != self._identity:
            raise StorageSupervisorError("child process identity mismatch or PID reuse")
        self._validate_identity(observed)
        return observed

    async def _rollback_start(
        self,
        record: ProcessOwnerRecord | None,
        identity: ProcessIdentity | None,
    ) -> None:
        process_exit_confirmed = identity is None
        if identity is not None:
            observed = await self._backend.inspect(identity.pid)
            if observed == identity:
                await self._backend.terminate(identity)
                process_exit_confirmed = await self._backend.wait_exit(
                    identity, self._shutdown_timeout_sec
                )
                if not process_exit_confirmed:
                    raise StorageSupervisorError(
                        "startup rollback could not confirm direct-child and Job descendant exit"
                    )
            else:
                raise StorageSupervisorError(
                    "startup rollback refused unverified child identity; owner record retained"
                )
        await self._host.stop()
        owner_record_removed = record is None
        if record is not None and process_exit_confirmed:
            owner_record_removed = await self._owner_store.remove_if_matches(record)
            if not owner_record_removed:
                raise StorageSupervisorError(
                    "startup rollback owner record changed; manual reconciliation required"
                )
        if process_exit_confirmed and owner_record_removed:
            self._identity = None
            self._owner_record = None

    async def _monitor_exit(self, identity: ProcessIdentity) -> None:
        try:
            exited = await self._backend.wait_exit(identity, 365 * 24 * 60 * 60)
            if exited and self._state is SupervisorState.READY:
                self._failure_reason = "child_process_exited"
                self._state = SupervisorState.FAILED
                try:
                    await self._host.stop()
                except BaseException as exc:
                    self._failure_reason = f"child_process_exited;host_stop:{type(exc).__name__}"
        except asyncio.CancelledError:
            raise
        except BaseException as exc:
            self._failure_reason = type(exc).__name__
            self._state = SupervisorState.FAILED

    async def stop(self) -> None:
        async with self._lock:
            if self._state is SupervisorState.CLOSED:
                return
            if self._state is SupervisorState.NEW:
                self._state = SupervisorState.CLOSED
                return
            if self._state is SupervisorState.STOPPING:
                raise StorageSupervisorError("stop already in progress")
            prior_state = self._state
            prior_failure = self._failure_reason if prior_state is SupervisorState.FAILED else None
            self._state = SupervisorState.STOPPING

        errors: list[BaseException] = []
        try:
            await self._host.stop()
        except BaseException as exc:
            errors.append(exc)

        identity = self._identity
        record = self._owner_record
        process_exit_confirmed = identity is None
        if identity is not None:
            try:
                observed = await self._backend.inspect(identity.pid)
                if observed != identity:
                    raise StorageSupervisorError("refusing to terminate unverified/reused PID")
                await self._backend.terminate(identity)
                process_exit_confirmed = await self._backend.wait_exit(
                    identity, self._shutdown_timeout_sec
                )
                if not process_exit_confirmed:
                    raise StorageSupervisorError(
                        "child process or Job descendants did not exit before shutdown deadline"
                    )
            except BaseException as exc:
                errors.append(exc)

        if self._exit_monitor is not None:
            self._exit_monitor.cancel()
            await asyncio.gather(self._exit_monitor, return_exceptions=True)
            self._exit_monitor = None

        owner_record_removed = record is None
        if record is not None and process_exit_confirmed:
            try:
                owner_record_removed = await self._owner_store.remove_if_matches(record)
                if not owner_record_removed:
                    errors.append(StorageSupervisorError("owner record changed; refusing to remove it"))
            except BaseException as exc:
                errors.append(exc)
        elif record is not None:
            # Retain the cross-process duplicate-start guard until the backend
            # proves the direct child and every process in its Job have exited.
            errors.append(StorageSupervisorError(
                "owner record retained because process/Job exit was not confirmed"
            ))

        if prior_failure is not None:
            errors.insert(0, StorageSupervisorError(prior_failure))
        self._state = SupervisorState.FAILED if errors else SupervisorState.CLOSED
        self._failure_reason = type(errors[0]).__name__ if errors else None
        if process_exit_confirmed and owner_record_removed:
            self._identity = None
            self._owner_record = None
        if errors:
            raise StorageSupervisorError("Storage Host supervisor shutdown failed") from errors[0]
