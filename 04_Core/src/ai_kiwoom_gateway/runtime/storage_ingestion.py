"""Explicit composition root for the in-process Raw storage ingestion runtime.

This module wires existing REST and realtime collector objects to one bounded
StorageWriter. It does not construct transports, acquire tokens, connect to
Kiwoom, or start any Ops process.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.storage.realtime_catalog_writer import (
    RealtimeSegmentStorageWriter,
)
from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore
from ai_kiwoom_gateway.storage.writer import StorageWriter


@dataclass(frozen=True)
class StorageIngestionConfig:
    """Explicit local storage/session configuration; no environment lookup."""

    database_path: str | Path
    schema_path: str | Path
    realtime_root: str | Path
    session_id: str
    gateway_version: str
    config_hash: str
    host_instance_id: str
    gateway_commit: str | None = None
    queue_maxsize: int = 1024
    sequence_range_size: int = 10_000
    realtime_max_events: int | None = None
    schema_version: str = "0.1"
    openapi_source_identity: str | None = None

    def __post_init__(self) -> None:
        if self.schema_version not in {"0.1", "0.2"}:
            raise ValueError("schema_version must be 0.1 or 0.2")
        if self.openapi_source_identity is not None and not self.openapi_source_identity.strip():
            raise ValueError("openapi_source_identity must not be empty")
        if not self.session_id.strip():
            raise ValueError("session_id must not be empty")
        if not self.gateway_version.strip():
            raise ValueError("gateway_version must not be empty")
        if not self.config_hash.strip():
            raise ValueError("config_hash must not be empty")
        if not self.host_instance_id.strip():
            raise ValueError("host_instance_id must not be empty")
        if self.queue_maxsize <= 0:
            raise ValueError("queue_maxsize must be > 0")
        if self.sequence_range_size <= 0:
            raise ValueError("sequence_range_size must be > 0")
        if self.realtime_max_events is not None and self.realtime_max_events <= 0:
            raise ValueError("realtime_max_events must be > 0 when set")


@dataclass(frozen=True)
class StorageIngestionComponents:
    """Already-constructed collectors; composition never starts network I/O."""

    rest_collectors: tuple[Any, ...] = ()
    realtime_collectors: tuple[Any, ...] = ()


class StorageIngestionRuntime:
    """Owns one DB connection, allocator, backends and Central StorageWriter.

    Lifecycle:
      start: initialize schema/session, start writer, inject the same submit
             callable into both collector families.
      stop: disable intake, drain writer, close realtime segments, finalize
            session and close the sole database connection.
    """

    def __init__(
        self,
        config: StorageIngestionConfig,
        *,
        components: StorageIngestionComponents = StorageIngestionComponents(),
        store_factory: Callable[..., SQLiteStore] = SQLiteStore.open,
        allocator_factory: Callable[..., StoreSequenceAllocator] = StoreSequenceAllocator,
        storage_resources_factory: Callable[..., Any] | None = None,
        realtime_backend_factory: Callable[..., RealtimeSegmentStorageWriter] = RealtimeSegmentStorageWriter,
        writer_factory: Callable[..., StorageWriter] = StorageWriter,
    ) -> None:
        self._config = config
        self._components = components
        self._store_factory = store_factory
        self._store_factory_capability: Any | None = None
        # OpenAPI production composition may bind a target capability after
        # Runtime construction but before start. Runtime remains the sole
        # invoker and verifies the exact Factory/target at its creation edge.
        self._store_factory_capability: Any | None = None
        self._allocator_factory = allocator_factory
        self._storage_resources_factory = storage_resources_factory
        self._storage_resources: Any | None = None
        self._realtime_backend_factory = realtime_backend_factory
        self._writer_factory = writer_factory
        self._store: SQLiteStore | None = None
        self._allocator: StoreSequenceAllocator | None = None
        self._realtime_backend: RealtimeSegmentStorageWriter | None = None
        self._writer: StorageWriter | None = None
        self._state = "NEW"
        self._lifecycle_lock = asyncio.Lock()
        self._stop_task: asyncio.Task[None] | None = None
        self._stop_error: BaseException | None = None
        self._session_created = False

    def bind_store_factory_capability(self, capability: Any) -> None:
        """Bind one inert target-bound Store Factory capability while NEW.

        The capability is verified again immediately before Store Factory
        invocation. Binding performs no I/O and does not authorize production
        activation by itself; upstream evidence authentication is external.
        """
        from ai_kiwoom_gateway.runtime.openapi_futures_config import (
            AuthorizedStoreFactoryCapability,
        )
        from ai_kiwoom_gateway.runtime.storage_path_policy import (
            is_validated_storage_target,
        )

        if self._state != "NEW":
            raise StorageError("Store Factory capability can only bind while Runtime is NEW")
        if self._storage_resources_factory is not None:
            raise StorageError("Store Factory capability cannot coexist with Storage Resources Factory")
        if not isinstance(capability, AuthorizedStoreFactoryCapability):
            raise StorageError("a valid AuthorizedStoreFactoryCapability is required")
        if not is_validated_storage_target(capability.target):
            raise StorageError("Store Factory capability target is not policy validated")
        if self._store_factory is not capability.factory:
            raise StorageError("Runtime Store Factory does not match the bound capability")
        if str(self._config.database_path).casefold() != capability.target.database_path.casefold():
            raise StorageError("Runtime database path does not match the bound capability target")
        if self._store_factory_capability is not None and self._store_factory_capability is not capability:
            raise StorageError("Runtime Store Factory capability is already bound")
        self._store_factory_capability = capability

    def _require_store_factory_capability(self) -> None:
        """Fail closed at the sole Store Factory invocation boundary."""
        from ai_kiwoom_gateway.runtime.openapi_futures_config import (
            AuthorizedStoreFactoryCapability,
        )
        from ai_kiwoom_gateway.runtime.storage_path_policy import (
            StorageTargetState,
            is_validated_storage_target,
        )

        capability = self._store_factory_capability
        if not isinstance(capability, AuthorizedStoreFactoryCapability):
            raise StorageError("OpenAPI Store Factory capability is missing")
        if capability.factory is not self._store_factory:
            raise StorageError("Runtime Store Factory no longer matches capability")
        if not is_validated_storage_target(capability.target):
            raise StorageError("Store Factory target is not policy validated")
        if capability.target.state is not StorageTargetState.ABSENT_REQUIRES_ACTIVATION:
            raise StorageError("Store Factory target is not in absent/activation-required state")
        if capability.target.database_exists or capability.target.realtime_root_exists:
            raise StorageError("Store Factory target has pre-existing DB/segment state")
        if str(self._config.database_path).casefold() != capability.target.database_path.casefold():
            raise StorageError("Runtime Store Factory path no longer matches capability target")

    def bind_store_factory_capability(self, capability: Any) -> None:
        """Bind one inert capability while NEW; Runtime remains sole Factory invoker."""
        from ai_kiwoom_gateway.runtime.openapi_futures_config import AuthorizedStoreFactoryCapability
        from ai_kiwoom_gateway.runtime.storage_path_policy import is_validated_storage_target

        if self._state != "NEW":
            raise StorageError("Store Factory capability can only bind while Runtime is NEW")
        if self._storage_resources_factory is not None:
            raise StorageError("Store Factory capability cannot coexist with Storage Resources Factory")
        if not isinstance(capability, AuthorizedStoreFactoryCapability):
            raise StorageError("a valid AuthorizedStoreFactoryCapability is required")
        if not is_validated_storage_target(capability.target):
            raise StorageError("Store Factory capability target is not policy validated")
        if self._store_factory is not capability.factory:
            raise StorageError("Runtime Store Factory does not match the bound capability")
        if str(self._config.database_path).casefold() != capability.target.database_path.casefold():
            raise StorageError("Runtime database path does not match the bound capability target")
        if self._store_factory_capability is not None and self._store_factory_capability is not capability:
            raise StorageError("Runtime Store Factory capability is already bound")
        self._store_factory_capability = capability

    def _require_store_factory_capability(self) -> None:
        """Revalidate target capability immediately before Store Factory invocation."""
        from ai_kiwoom_gateway.runtime.openapi_futures_config import AuthorizedStoreFactoryCapability
        from ai_kiwoom_gateway.runtime.storage_path_policy import (
            StorageTargetState,
            is_validated_storage_target,
        )

        capability = self._store_factory_capability
        if not isinstance(capability, AuthorizedStoreFactoryCapability):
            raise StorageError("OpenAPI Store Factory capability is missing")
        if capability.factory is not self._store_factory:
            raise StorageError("Runtime Store Factory no longer matches capability")
        if not is_validated_storage_target(capability.target):
            raise StorageError("Store Factory target is not policy validated")
        if capability.target.state is not StorageTargetState.ABSENT_REQUIRES_ACTIVATION:
            raise StorageError("Store Factory target is not absent/activation-required")
        if capability.target.database_exists or capability.target.realtime_root_exists:
            raise StorageError("Store Factory target has pre-existing DB/segment state")
        if str(self._config.database_path).casefold() != capability.target.database_path.casefold():
            raise StorageError("Runtime Store Factory path no longer matches capability target")

    @property
    def state(self) -> str:
        return self._state

    @property
    def writer(self) -> StorageWriter:
        if self._writer is None or self._state != "RUNNING":
            raise StorageError("StorageIngestionRuntime writer is not available")
        return self._writer

    @property
    def store(self) -> SQLiteStore:
        if self._store is None or self._state in {"STOPPING", "CLOSED", "FAILED"}:
            raise StorageError("StorageIngestionRuntime store is not available")
        return self._store

    @property
    def health_snapshot(self) -> dict[str, object]:
        """Sanitized in-process storage health; never includes paths or payloads."""
        writer_state = self._writer.state if self._writer is not None else "NOT_CREATED"
        queue_depth = self._writer.queue_size if self._writer is not None else 0
        queue_capacity = (
            self._config.queue_maxsize if self._writer is not None else 0
        )
        session_status = (
            "RUNNING" if self._session_created and self._state in {"RUNNING", "STOPPING"}
            else "CRASHED" if self._state == "FAILED"
            else "CLOSED" if self._state == "CLOSED"
            else "NOT_CREATED"
        )
        segment_counts = {"OPEN": 0, "CLOSED": 0, "QUARANTINED": 0}
        if self._store is not None and self._state not in {"CLOSED", "FAILED"}:
            try:
                rows = self._store.connection.execute(
                    "SELECT status, COUNT(*) AS count FROM raw_segment GROUP BY status"
                ).fetchall()
                for row in rows:
                    status = str(row["status"])
                    if status in segment_counts:
                        segment_counts[status] = int(row["count"])
            except Exception:
                # Health must fail closed without leaking DB errors or SQL data.
                session_status = "UNKNOWN"
        worker_healthy = writer_state == "RUNNING"
        return {
            "runtime_state": self._state,
            "writer_state": writer_state,
            "worker_healthy": worker_healthy,
            "queue_depth": queue_depth,
            "queue_capacity": queue_capacity,
            "queue_utilization": (
                queue_depth / queue_capacity if queue_capacity else 0.0
            ),
            "session_status": session_status,
            "segments": segment_counts,
            "healthy": self._state == "RUNNING" and worker_healthy,
        }

    async def start(self) -> None:
        async with self._lifecycle_lock:
            if self._state == "RUNNING":
                return
            if self._state != "NEW":
                raise StorageError(
                    f"StorageIngestionRuntime cannot start from {self._state}"
                )
            self._state = "STARTING"
            try:
                self._validate_component_injection_points()
                cfg = self._config
                if self._storage_resources_factory is None:
                    openapi_collectors_present = any(
                        type(item).__name__ == "OpenApiFuturesCollector"
                        for item in self._components.realtime_collectors
                    )
                    if openapi_collectors_present:
                        self._require_store_factory_capability()
                    self._store = self._store_factory(cfg.database_path)
                else:
                    # The resource owner creates/opens the approved database and
                    # owns its one SQLite connection. Runtime borrows Store and
                    # Allocator facades but closes the resource owner exactly once.
                    resources = self._storage_resources_factory()
                    required = ("store", "allocator", "close")
                    if any(not hasattr(resources, name) for name in required):
                        raise TypeError("storage resources must expose store, allocator and close()")
                    # Take ownership immediately after creation so every
                    # subsequent validation/startup failure closes the resource.
                    self._storage_resources = resources
                    if not isinstance(resources.store, SQLiteStore):
                        raise TypeError("storage resources store must be SQLiteStore")
                    if resources.allocator._connection is not resources.store.connection:
                        raise StorageError("storage resource Store and Allocator must share one connection")
                    self._store = resources.store
                openapi_collectors = tuple(
                    collector for collector in self._components.realtime_collectors
                    if type(collector).__name__ == "OpenApiFuturesCollector"
                )
                if openapi_collectors and cfg.schema_version != "0.2":
                    raise StorageError("OpenAPI durable cursor requires Storage schema v0.2")
                if openapi_collectors and not cfg.openapi_source_identity:
                    raise StorageError("OpenAPI durable cursor requires explicit source identity")

                self._store.initialize_schema(cfg.schema_path, expected_version=cfg.schema_version)
                if openapi_collectors:
                    for collector in openapi_collectors:
                        cursor = self._store.load_source_cursor_checkpoint(
                            source_identity=cfg.openapi_source_identity,
                            collector_id=collector.collector_id,
                        )
                        if cursor is None:
                            raise StorageError("OpenAPI durable cursor checkpoint is missing; explicit bootstrap required")
                        collector.resolve_start_cursor(
                            cursor, source_identity=cfg.openapi_source_identity
                        )
                self._store.create_session(
                    session_id=cfg.session_id,
                    gateway_version=cfg.gateway_version,
                    config_hash=cfg.config_hash,
                    host_instance_id=cfg.host_instance_id,
                    gateway_commit=cfg.gateway_commit,
                )
                self._session_created = True

                # The allocator and SQLite raw backend MUST share the exact
                # same connection, owned and closed by this composition root.
                if self._storage_resources is not None:
                    self._allocator = self._storage_resources.allocator
                else:
                    self._allocator = self._allocator_factory(
                        self._store.connection,
                        range_size=cfg.sequence_range_size,
                    )
                self._realtime_backend = self._realtime_backend_factory(
                    store=self._store,
                    root=cfg.realtime_root,
                    max_events=cfg.realtime_max_events,
                )
                self._writer = self._writer_factory(
                    self._store,
                    self._allocator,
                    queue_maxsize=cfg.queue_maxsize,
                    realtime_backend=self._realtime_backend,
                )
                await self._writer.start()

                # Existing collectors have no start/stop ownership here.
                # REST expects a StorageWriter object; realtime expects the
                # async submit method. Both receive the same writer instance.
                self._inject_collectors()
                self._state = "RUNNING"
            except BaseException as exc:
                self._state = "FAILED"
                await self._cleanup_start_failure(exc)
                raise

    def _validate_component_injection_points(self) -> None:
        for collector in self._components.rest_collectors:
            if not hasattr(collector, "_storage_writer"):
                raise TypeError(
                    f"{type(collector).__name__} does not expose _storage_writer"
                )
        for collector in self._components.realtime_collectors:
            binder = getattr(collector, "bind_storage_submitter", None)
            if not callable(binder) and not hasattr(collector, "_storage_submitter"):
                raise TypeError(
                    f"{type(collector).__name__} does not expose a supported storage submitter binding"
                )

    def _inject_collectors(self) -> None:
        assert self._writer is not None
        for collector in self._components.rest_collectors:
            collector._storage_writer = self._writer
        for collector in self._components.realtime_collectors:
            binder = getattr(collector, "bind_storage_submitter", None)
            if callable(binder):
                binder(self._writer.submit)
            else:
                collector._storage_submitter = self._writer.submit

    def _reject_collector_intake(self) -> None:
        for collector in self._components.rest_collectors:
            collector._storage_writer = _RejectingStorageWriter()
        for collector in self._components.realtime_collectors:
            binder = getattr(collector, "bind_storage_submitter", None)
            if callable(binder):
                binder(_reject_storage_submit)
            else:
                collector._storage_submitter = _reject_storage_submit

    async def submit(self, capture: Any):
        async with self._lifecycle_lock:
            if self._state != "RUNNING" or self._writer is None:
                raise StorageError(
                    f"StorageIngestionRuntime does not accept submissions in {self._state}"
                )
            writer = self._writer
        return await writer.submit(capture)

    async def stop(
        self,
        *,
        notes: str | None = None,
        force_crashed: bool = False,
    ) -> None:
        async with self._lifecycle_lock:
            if self._state == "CLOSED":
                return
            if self._state == "NEW":
                self._state = "CLOSED"
                return
            if self._stop_task is None:
                self._state = "STOPPING"
                self._stop_task = asyncio.create_task(
                    self._finish_stop(notes=notes, force_crashed=force_crashed),
                    name="ai-kiwoom-storage-runtime-stop",
                )
            stop_task = self._stop_task

        # Shield the single owner task so cancellation of one caller cannot
        # interrupt shutdown while other callers are awaiting the same result.
        await asyncio.shield(stop_task)

    async def _finish_stop(
        self,
        *,
        notes: str | None,
        force_crashed: bool = False,
    ) -> None:
        errors: list[BaseException] = []
        self._reject_collector_intake()

        try:
            if self._writer is not None:
                await self._writer.stop()
        except BaseException as exc:
            errors.append(exc)

        # Never close a segment if accepted writer work could not be drained.
        writer_stopped = self._writer is None or self._writer.state == "CLOSED"
        if writer_stopped and self._realtime_backend is not None:
            try:
                self._realtime_backend.close_all()
            except BaseException as exc:
                errors.append(exc)
        elif self._realtime_backend is not None:
            errors.append(
                StorageError(
                    "writer did not close cleanly; realtime segments left open"
                )
            )

        if self._session_created and self._store is not None:
            try:
                self._store.finish_session(
                    session_id=self._config.session_id,
                    status="CLOSED" if not errors and not force_crashed else "CRASHED",
                    notes=notes or (
                        "; ".join(type(error).__name__ for error in errors) or None
                    ),
                )
            except BaseException as exc:
                errors.append(exc)

        try:
            if self._storage_resources is not None:
                self._storage_resources.close()
                self._storage_resources = None
            elif self._store is not None:
                self._store.close()
        except BaseException as exc:
            errors.append(exc)

        self._stop_error = errors[0] if errors else None
        self._state = "FAILED" if errors else "CLOSED"
        if errors:
            raise StorageError("StorageIngestionRuntime shutdown failed") from errors[0]

    async def _cleanup_start_failure(self, original: BaseException) -> None:
        errors: list[BaseException] = []
        if self._writer is not None:
            try:
                await self._writer.stop()
            except BaseException as exc:
                errors.append(exc)
        if (
            self._realtime_backend is not None
            and (self._writer is None or self._writer.state == "CLOSED")
        ):
            try:
                self._realtime_backend.close_all()
            except BaseException as exc:
                errors.append(exc)
        if self._session_created and self._store is not None:
            try:
                self._store.finish_session(
                    session_id=self._config.session_id,
                    status="CRASHED",
                    notes=f"startup failed: {type(original).__name__}",
                )
            except BaseException as exc:
                errors.append(exc)
        try:
            if self._storage_resources is not None:
                self._storage_resources.close()
                self._storage_resources = None
            elif self._store is not None:
                self._store.close()
        except BaseException as exc:
            errors.append(exc)
        self._stop_error = errors[0] if errors else original


class _RejectingStorageWriter:
    async def submit(self, capture: Any):
        raise StorageError("StorageIngestionRuntime is stopping")


async def _reject_storage_submit(capture: Any):
    raise StorageError("StorageIngestionRuntime is stopping")
