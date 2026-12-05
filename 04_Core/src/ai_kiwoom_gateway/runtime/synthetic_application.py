"""Synthetic-only Application composition for the three Raw input families.

This module deliberately accepts preconstructed provider instances. It never
creates a real credential provider, OAuth issuer, HTTP/WebSocket transport,
Windows Adapter client, or live subscription. It exists to make the ordering
contract executable in offline integration tests:
construct providers -> construct collectors -> Runtime.start (Writer start and
Collector injection) -> Host.start (Runner start).
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, Awaitable, Callable

from ai_kiwoom_gateway.runtime.storage_ingestion import (
    StorageIngestionComponents,
    StorageIngestionConfig,
    StorageIngestionRuntime,
)
from ai_kiwoom_gateway.runtime.storage_ingestion_host import (
    StorageIngestionHost,
    StorageRunnerBinding,
)


@dataclass(frozen=True)
class SyntheticRestInput:
    collector: Any
    schedules: tuple[Any, ...] = ()


@dataclass(frozen=True)
class SyntheticRealtimeInput:
    collector: Any
    binding: StorageRunnerBinding


@dataclass(frozen=True)
class SyntheticOpenApiFuturesInput:
    collector: Any
    binding: StorageRunnerBinding


@dataclass(frozen=True)
class SyntheticApplicationInputs:
    """Already-constructed fake provider graph supplied by tests only."""

    rest: tuple[SyntheticRestInput, ...] = ()
    realtime: tuple[SyntheticRealtimeInput, ...] = ()
    openapi_futures: tuple[SyntheticOpenApiFuturesInput, ...] = ()


@dataclass
class SyntheticStorageApplication:
    runtime: StorageIngestionRuntime
    host: StorageIngestionHost
    _schedulers: tuple[Any, ...]

    async def start(self) -> None:
        """Start Writer/inject collectors before any runner or scheduler."""
        await self.host.start()
        started: list[Any] = []
        try:
            for scheduler in self._schedulers:
                await scheduler.start()
                started.append(scheduler)
        except BaseException:
            # Host owns scheduler shutdown after it has been attached. If a
            # later scheduler fails during startup, Host.stop drains/stops
            # those already started as well as its runner bindings.
            await self.host.stop(notes="synthetic scheduler startup failed")
            raise

    async def stop(self) -> None:
        await self.host.stop(notes="synthetic application shutdown")


def compose_synthetic_application(
    *,
    config: StorageIngestionConfig,
    inputs: SyntheticApplicationInputs,
    scheduler_factory: Callable[[tuple[Any, ...]], Any] | None = None,
) -> SyntheticStorageApplication:
    """Compose a fake-only dependency graph without starting any dependency.

    Collector constructors and all provider objects are supplied by caller.
    This factory validates identities and injection slots but performs no I/O.
    The injected Runtime factory is not replaceable here: the tested Runtime
    must remain the sole owner of the central StorageWriter.
    """
    rest_collectors = tuple(item.collector for item in inputs.rest)
    realtime_collectors = tuple(
        [item.collector for item in inputs.realtime]
        + [item.collector for item in inputs.openapi_futures]
    )
    runner_bindings = tuple(
        [item.binding for item in inputs.realtime]
        + [item.binding for item in inputs.openapi_futures]
    )

    if len({id(item) for item in rest_collectors}) != len(rest_collectors):
        raise ValueError("duplicate REST collector instance")
    if len({id(item) for item in realtime_collectors}) != len(realtime_collectors):
        raise ValueError("duplicate non-REST collector instance")
    if set(map(id, rest_collectors)) & set(map(id, realtime_collectors)):
        raise ValueError("collector instance cannot belong to multiple families")

    components = StorageIngestionComponents(
        rest_collectors=rest_collectors,
        realtime_collectors=realtime_collectors,
    )
    runtime = StorageIngestionRuntime(config, components=components)
    host = StorageIngestionHost(
        runtime,
        runners=runner_bindings,
        rest_collectors=rest_collectors,
    )

    schedules = []
    for item in inputs.rest:
        for schedule in item.schedules:
            host.attach_rest_scheduler(schedule)
            schedules.append(schedule)

    return SyntheticStorageApplication(
        runtime=runtime,
        host=host,
        _schedulers=tuple(schedules),
    )


class SyntheticOpenApiPollingLoop:
    """Test-only polling loop adapter; not an operational Runner.

    The actual OpenApiFuturesCollector intentionally exposes poll_once only.
    This helper is used solely to exercise Host task ownership with a fake
    localhost Client. Operational cadence, cursor persistence and recovery
    remain undefined and are not supplied here.
    """

    def __init__(
        self,
        collector: Any,
        *,
        interval_sec: float = 0.01,
        batch_limit: int = 500,
        max_polls: int = 1,
    ) -> None:
        if interval_sec <= 0:
            raise ValueError("interval_sec must be > 0")
        if not 1 <= batch_limit <= 1000:
            raise ValueError("batch_limit must be between 1 and 1000")
        if max_polls <= 0:
            raise ValueError("max_polls must be > 0")
        self._collector = collector
        self._interval_sec = interval_sec
        self._batch_limit = batch_limit
        self._max_polls = max_polls
        self.poll_count = 0
        self.closed = False
        self._stop = asyncio.Event()

    async def run(self) -> None:
        while not self._stop.is_set() and self.poll_count < self._max_polls:
            await self._collector.poll_once(limit=self._batch_limit)
            self.poll_count += 1
            if self.poll_count >= self._max_polls:
                return
            try:
                await asyncio.wait_for(
                    self._stop.wait(),
                    timeout=self._interval_sec,
                )
            except TimeoutError:
                continue

    async def close(self) -> None:
        self.closed = True
        self._stop.set()
