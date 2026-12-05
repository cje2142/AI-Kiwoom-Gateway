"""Synthetic-only application composition for the StorageIngestionHost.

The factory composes already supplied dependencies. It never creates credentials,
opens network connections, sends requests, starts runners, or touches Ops config.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Iterable

from ai_kiwoom_gateway.collectors.realtime.base import BaseRealtimeCollector
from ai_kiwoom_gateway.collectors.realtime.models import RealtimeSubscription
from ai_kiwoom_gateway.runtime.storage_ingestion import (
    StorageIngestionComponents,
    StorageIngestionConfig,
    StorageIngestionRuntime,
)
from ai_kiwoom_gateway.runtime.storage_ingestion_host import (
    StorageIngestionHost,
    StorageRunnerBinding,
)
from ai_kiwoom_gateway.scheduling.rest_scheduler import RestSchedule, RestScheduler
from ai_kiwoom_gateway.runtime.c4_5c_request_factory import (
    FixtureSequenceRequestFactory,
    RequestFactoryIdentity,
    verify_manifest_bound_request_factory,
)


@dataclass(frozen=True)
class RestCollectorSpec:
    """Pre-constructed REST collector and its explicit on-demand/schedule plan."""

    collector: Any
    schedule_id: str
    request_factory: Callable[[], Any]
    interval_sec: float
    min_interval_sec: float = 0.0
    request_factory_identity: RequestFactoryIdentity | None = None
    manifest_sha256: str | None = None

    def __post_init__(self) -> None:
        if not self.schedule_id.strip():
            raise ValueError("REST schedule_id must not be empty")
        if self.interval_sec <= 0:
            raise ValueError("REST interval_sec must be > 0")
        if self.min_interval_sec < 0:
            raise ValueError("REST min_interval_sec must be >= 0")
        if not callable(getattr(self.collector, "collect", None)):
            raise TypeError("REST collector must expose collect(request)")
        if not str(getattr(self.collector, "_collector_id", "")).strip():
            raise TypeError("REST collector must expose a non-empty _collector_id")
        if not callable(self.request_factory):
            raise TypeError("REST request_factory must be callable")
        if self.request_factory_identity is not None:
            if self.manifest_sha256 is None:
                raise ValueError("manifest_sha256 is required with request_factory_identity")
            verify_manifest_bound_request_factory(
                self.request_factory,
                expected_manifest_sha256=self.manifest_sha256,
                expected_identity=self.request_factory_identity,
            )
        elif self.manifest_sha256 is not None:
            raise ValueError("request_factory_identity is required with manifest_sha256")


@dataclass(frozen=True)
class RealtimeRunnerSpec:
    """Pre-constructed realtime runner bound to one explicit subscription."""

    name: str
    runner: Any
    subscription: RealtimeSubscription
    max_frames: int | None = None

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Realtime runner name must not be empty")
        if not callable(getattr(self.runner, "run", None)):
            raise TypeError("Realtime runner must expose run(subscription=...)")
        if not callable(getattr(self.runner, "close", None)):
            raise TypeError("Realtime runner must expose close()")
        if self.max_frames is not None and self.max_frames <= 0:
            raise ValueError("max_frames must be > 0 when set")
        if not isinstance(self.subscription, RealtimeSubscription):
            raise TypeError("subscription must be RealtimeSubscription")


@dataclass(frozen=True)
class ApplicationComposition:
    """The composed, not-yet-started synthetic application."""

    runtime: StorageIngestionRuntime
    host: StorageIngestionHost
    rest_scheduler: RestScheduler | None
    rest_collectors: tuple[Any, ...]
    realtime_runners: tuple[Any, ...]
    rest_schedules: tuple[RestSchedule, ...] = ()

    async def start(self) -> None:
        """Start Writer/Host first, then its attached REST Scheduler."""
        await self.host.start()
        try:
            if self.rest_scheduler is not None:
                await self.rest_scheduler.start()
        except BaseException:
            await self.host.stop(notes="application composition startup failed")
            raise

    async def stop(self, *, notes: str | None = None) -> None:
        """Delegate shutdown once to Host, which owns scheduler drain and stop."""
        await self.host.stop(notes=notes)


def build_synthetic_application(
    storage_config: StorageIngestionConfig,
    *,
    rest_specs: Iterable[RestCollectorSpec] = (),
    realtime_specs: Iterable[RealtimeRunnerSpec] = (),
    rest_scheduler_queue_maxsize: int = 64,
    runtime_factory: Callable[..., StorageIngestionRuntime] = StorageIngestionRuntime,
    scheduler_factory: Callable[..., RestScheduler] = RestScheduler,
    host_factory: Callable[..., StorageIngestionHost] = StorageIngestionHost,
) -> ApplicationComposition:
    """Compose dependencies with no IO; caller owns explicit start/stop.

    Collector and Runner objects must already be constructed with fake or
    otherwise approved dependencies. Runtime then injects its one Writer into
    those Collector instances. Host owns REST schedules and realtime runners.
    """
    rest_specs = tuple(rest_specs)
    realtime_specs = tuple(realtime_specs)
    if rest_scheduler_queue_maxsize <= 0:
        raise ValueError("rest_scheduler_queue_maxsize must be > 0")

    rest_ids = [
        str(getattr(spec.collector, "_collector_id", "")).strip()
        for spec in rest_specs
    ]
    if any(not value for value in rest_ids):
        raise ValueError("REST collectors must expose non-empty _collector_id")
    if len(rest_ids) != len(set(rest_ids)):
        raise ValueError("REST collector ids must be unique")
    schedule_ids = [spec.schedule_id for spec in rest_specs]
    if len(schedule_ids) != len(set(schedule_ids)):
        raise ValueError("REST schedule ids must be unique")

    runner_names = [spec.name for spec in realtime_specs]
    if len(runner_names) != len(set(runner_names)):
        raise ValueError("Realtime runner names must be unique")

    rest_collectors = tuple(spec.collector for spec in rest_specs)
    realtime_collectors = tuple(
        getattr(spec.runner, "_collector", None) for spec in realtime_specs
    )
    if any(collector is None for collector in realtime_collectors):
        raise TypeError("Realtime runner must expose its BaseRealtimeCollector")
    if len({id(item) for item in realtime_collectors}) != len(realtime_collectors):
        raise ValueError("Realtime runners must not share one collector instance")
    for collector in realtime_collectors:
        if not isinstance(collector, BaseRealtimeCollector):
            raise TypeError("Realtime runner must own a BaseRealtimeCollector")
        if not hasattr(collector, "_storage_submitter"):
            raise TypeError("Realtime collector lacks _storage_submitter injection point")
    realtime_ids = [
        str(getattr(item, "_collector_id", "")).strip()
        for item in realtime_collectors
    ]
    if any(not value for value in realtime_ids):
        raise ValueError("Realtime collectors must expose non-empty _collector_id")
    if len(realtime_ids) != len(set(realtime_ids)):
        raise ValueError("Realtime collector ids must be unique")

    runtime = runtime_factory(
        storage_config,
        components=StorageIngestionComponents(
            rest_collectors=rest_collectors,
            realtime_collectors=realtime_collectors,
        ),
    )

    holder: dict[str, StorageIngestionHost] = {}

    def make_rest_submitter(collector: Any):
        async def submit(request: Any):
            return await holder["host"].collect_rest(collector, request)
        return submit

    schedules = tuple(
        RestSchedule(
            schedule_id=spec.schedule_id,
            collector_id=str(spec.collector._collector_id),
            submit=make_rest_submitter(spec.collector),
            request_factory=spec.request_factory,
            interval_sec=spec.interval_sec,
            request_factory_identity=spec.request_factory_identity,
            manifest_sha256=spec.manifest_sha256,
            min_interval_sec=spec.min_interval_sec,
        )
        for spec in rest_specs
    )
    scheduler = scheduler_factory(
        schedules,
        queue_maxsize=rest_scheduler_queue_maxsize,
    ) if schedules else None
    if scheduler is not None and tuple(getattr(scheduler, "_schedules", ())) != schedules:
        raise ValueError("REST scheduler factory must retain supplied schedule objects")

    runner_bindings = tuple(
        StorageRunnerBinding(
            name=spec.name,
            runner=spec.runner,
            run=_runner_run(spec.runner, spec.subscription, spec.max_frames),
            close=spec.runner.close,
        )
        for spec in realtime_specs
    )
    host = host_factory(
        runtime,
        runners=runner_bindings,
        rest_collectors=rest_collectors,
    )
    holder["host"] = host
    if scheduler is not None:
        host.attach_rest_scheduler(scheduler)

    return ApplicationComposition(
        runtime=runtime,
        host=host,
        rest_scheduler=scheduler,
        rest_collectors=rest_collectors,
        realtime_runners=tuple(spec.runner for spec in realtime_specs),
        rest_schedules=schedules,
    )


def _runner_run(
    runner: Any,
    subscription: RealtimeSubscription,
    max_frames: int | None,
) -> Callable[[], Awaitable[Any]]:
    async def run() -> Any:
        return await runner.run(
            subscription=subscription,
            max_frames=max_frames,
        )
    return run
