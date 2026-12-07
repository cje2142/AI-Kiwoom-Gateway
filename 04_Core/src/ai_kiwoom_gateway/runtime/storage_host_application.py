"""Inert Storage Host application wrapper.

This module only composes an already-approved Runtime with its lifecycle Host.
It never resolves paths, constructs a Store/Provider/Adapter, reads Ops config,
starts a process, or performs network I/O. The Runtime remains the sole owner
of its Store factory and SQLite connection; the Host owns lifecycle bindings.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Awaitable, Callable

from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.runtime.storage_ingestion import StorageIngestionRuntime
from ai_kiwoom_gateway.runtime.storage_ingestion_host import (
    StorageIngestionHost,
    StorageRunnerBinding,
)


@dataclass
class StorageHostApplication:
    """Single application handle delegating lifecycle to one Storage Host."""

    runtime: StorageIngestionRuntime
    host: StorageIngestionHost

    def __post_init__(self) -> None:
        if self.host._runtime is not self.runtime:
            raise ValueError("Storage Host must own the exact injected Runtime")
        if self.runtime.state != "NEW" or self.host.state != "NEW":
            raise StorageError("Storage Host application must be composed before start")

    @property
    def health_snapshot(self) -> dict[str, object]:
        """Return the Host's sanitized lifecycle/readiness snapshot."""
        return self.host.health_snapshot

    async def start(self) -> None:
        """Start Runtime/Writer first; Host starts RunnerBindings afterward."""
        await self.host.start()

    async def stop(self, *, notes: str | None = None) -> None:
        """Stop RunnerBindings before Runtime drains Writer and closes Store."""
        await self.host.stop(notes=notes)


def compose_storage_host_application(
    *,
    runtime: StorageIngestionRuntime,
    runners: tuple[StorageRunnerBinding, ...] = (),
) -> StorageHostApplication:
    """Compose exactly one Host around an already-constructed Runtime.

    The Store factory must already be injected into Runtime by its authorized
    composition root. This function accepts neither a database path nor a
    Store factory and therefore cannot create/open SQLite independently.
    """
    if not isinstance(runtime, StorageIngestionRuntime):
        raise TypeError("runtime must be an already-constructed StorageIngestionRuntime")
    if runtime.state != "NEW":
        raise StorageError("Runtime must be NEW before Host composition")
    host = StorageIngestionHost(runtime, runners=runners)
    return StorageHostApplication(runtime=runtime, host=host)
