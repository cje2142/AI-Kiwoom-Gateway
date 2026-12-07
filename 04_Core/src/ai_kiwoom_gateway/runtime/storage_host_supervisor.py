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
                if observed == identity:
                    await self._backend.terminate(identity)
                    process_exit_confirmed = await self._backend.wait_exit(
                        identity, self._shutdown_timeout_sec
                    )
                    if not process_exit_confirmed:
                        raise StorageSupervisorError(
                            "child process did not exit before shutdown deadline"
                        )
                elif observed is None:
                    process_exit_confirmed = True
                else:
                    raise StorageSupervisorError(
                        "refusing to terminate unverified/reused PID; ownership evidence retained"
                    )
            except BaseException as exc:
                errors.append(exc)

        if self._exit_monitor is not None:
            self._exit_monitor.cancel()
            await asyncio.gather(self._exit_monitor, return_exceptions=True)
            self._exit_monitor = None

        # Owner record and in-memory identity are evidence. Retain both whenever
        # Host stop, process exit, or exact owner-record release is unproven.
        host_stop_confirmed = not any(
            isinstance(error, BaseException) for error in errors[:1]
        )
        if host_stop_confirmed and process_exit_confirmed and record is not None:
            try:
                removed = await self._owner_store.remove_if_matches(record)
                if not removed:
                    errors.append(
                        StorageSupervisorError("owner record changed; refusing to remove it")
                    )
                else:
                    self._identity = None
                    self._owner_record = None
            except BaseException as exc:
                errors.append(exc)
        elif host_stop_confirmed and process_exit_confirmed:
            self._identity = None
            self._owner_record = None

        if prior_failure is not None:
            errors.insert(0, StorageSupervisorError(prior_failure))
        self._state = SupervisorState.FAILED if errors else SupervisorState.CLOSED
        self._failure_reason = type(errors[0]).__name__ if errors else None
        if errors:
            raise StorageSupervisorError("Storage Host supervisor shutdown failed") from errors[0]
