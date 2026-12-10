"""Inert operational OpenAPI Futures application composition.

This deliberately does not create Runtime, Store, Provider, Adapter Client,
Collector, Runner, directories, database files, or processes. It composes one
inert existing Host around already-constructed dependencies and one immutable
validated config snapshot.
"""
from __future__ import annotations

from dataclasses import dataclass
import ntpath
from typing import Any, Callable

from ai_kiwoom_gateway.runtime.openapi_futures_config import (
    AuthorizedStoreFactoryCapability,
    OpenApiFuturesConfigSnapshot,
)
from ai_kiwoom_gateway.collectors.openapi_futures import OpenApiFuturesCollector
from ai_kiwoom_gateway.openapi_windows.client import OpenApiWindowsClient
from ai_kiwoom_gateway.runtime.openapi_futures_runner import (
    OpenApiFuturesPollingConfig,
    OpenApiFuturesPollingRunner,
)
from ai_kiwoom_gateway.runtime.storage_ingestion import (
    StorageIngestionComponents,
    StorageIngestionConfig,
    StorageIngestionRuntime,
)
from ai_kiwoom_gateway.runtime.storage_ingestion_host import StorageRunnerBinding
from ai_kiwoom_gateway.runtime.storage_host_application import (
    StorageHostApplication,
    compose_storage_host_application,
)
from ai_kiwoom_gateway.runtime.storage_host_service import (
    run_windows_storage_host_service,
)


class OpenApiFuturesCompositionError(ValueError):
    """Raised when preconstructed operational dependencies do not match config."""


def build_openapi_futures_storage_application(
    *,
    config: OpenApiFuturesConfigSnapshot,
    store_factory_capability: AuthorizedStoreFactoryCapability,
    session_id: str,
    adapter_client: Any | None = None,
    runner_failure_reporter: Callable[[dict[str, object]], None] | None = None,
    poll_interval_sec: float = 1.0,
    batch_limit: int = 500,
) -> "OpenApiFuturesStorageApplication":
    """Build one inert Ops application around already-approved inputs.

    Construction creates no DB, directory, socket, or process. The existing
    Runtime owns the authorized Store Factory, and the Host owns the polling
    runner. Missing Gate B cursor state still fails closed when started.
    """
    if not isinstance(config, OpenApiFuturesConfigSnapshot):
        raise TypeError("config must be a validated OpenApiFuturesConfigSnapshot")
    if not isinstance(store_factory_capability, AuthorizedStoreFactoryCapability):
        raise TypeError("an authorized Store Factory capability is required")
    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError("session_id must be a non-empty string")
    client = adapter_client if adapter_client is not None else OpenApiWindowsClient()

    async def unavailable_submitter(_capture: object) -> Any:
        raise RuntimeError("Storage Runtime has not bound its Writer submitter")

    collector = OpenApiFuturesCollector(
        client=client,
        storage_submitter=unavailable_submitter,
        session_id=session_id,
        collector_id=config.collector_id,
    )
    runner = OpenApiFuturesPollingRunner(
        collector,
        config=OpenApiFuturesPollingConfig(
            interval_sec=poll_interval_sec,
            batch_limit=batch_limit,
        ),
        failure_reporter=runner_failure_reporter,
    )
    runtime_config = StorageIngestionConfig(
        database_path=config.storage_target.database_path,
        schema_path=config.schema_path,
        realtime_root=config.storage_target.realtime_root,
        session_id=session_id,
        gateway_version="0.1",
        config_hash=config.config_hash,
        host_instance_id=config.host_instance_id,
        queue_maxsize=config.queue_maxsize,
        sequence_range_size=config.sequence_range_size,
        realtime_max_events=config.realtime_max_events,
        schema_version=config.schema_version,
        openapi_source_identity=config.source_identity,
    )
    runtime = StorageIngestionRuntime(
        runtime_config,
        components=StorageIngestionComponents(realtime_collectors=(collector,)),
        store_factory=store_factory_capability.factory,
    )

    client_closed = False

    async def close_client() -> None:
        nonlocal client_closed
        if client_closed:
            return
        close = getattr(client, "aclose", None)
        if callable(close):
            await close()
        client_closed = True

    async def close_runner_binding() -> None:
        await runner.close()
        await close_client()

    binding = StorageRunnerBinding(
        name="openapi-futures-polling",
        run=runner.run,
        close=close_runner_binding,
        wait_ready=runner.wait_ready,
    )
    return compose_openapi_futures_storage_application(
        config=config,
        runtime=runtime,
        adapter_client=client,
        collector=collector,
        runner=runner,
        runner_binding=binding,
        store_factory_capability=store_factory_capability,
    )


def run_openapi_futures_storage_service(
    *,
    service_name: str,
    config: OpenApiFuturesConfigSnapshot,
    store_factory_capability: AuthorizedStoreFactoryCapability,
    session_id: str,
    adapter_client_factory: Any | None = None,
    runner_failure_reporter: Callable[[dict[str, object]], None] | None = None,
    failure_reporter: Callable[[BaseException], None] | None = None,
    startup_timeout_sec: float = 30.0,
    shutdown_timeout_sec: float = 30.0,
) -> None:
    """Register the inert application builder with the SCM dispatcher.

    This is an executable service entrypoint, not an installer or controller.
    The application is composed only after SCM invokes the service main callback.
    """
    if not isinstance(config, OpenApiFuturesConfigSnapshot):
        raise TypeError("config must be a validated OpenApiFuturesConfigSnapshot")
    if not isinstance(store_factory_capability, AuthorizedStoreFactoryCapability):
        raise TypeError("an authorized Store Factory capability is required")
    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError("session_id must be a non-empty string")
    if adapter_client_factory is not None and not callable(adapter_client_factory):
        raise TypeError("adapter_client_factory must be callable")

    def application_factory() -> OpenApiFuturesStorageApplication:
        client = adapter_client_factory() if adapter_client_factory else None
        return build_openapi_futures_storage_application(
            config=config,
            store_factory_capability=store_factory_capability,
            session_id=session_id,
            adapter_client=client,
            runner_failure_reporter=runner_failure_reporter,
        )

    run_windows_storage_host_service(
        service_name=service_name,
        application_factory=application_factory,
        failure_reporter=failure_reporter,
        startup_timeout_sec=startup_timeout_sec,
        shutdown_timeout_sec=shutdown_timeout_sec,
    )


@dataclass(frozen=True)
class OpenApiFuturesStorageApplication:
    """Inert hand-off of validated config and preconstructed dependencies."""

    config: OpenApiFuturesConfigSnapshot
    runtime: StorageIngestionRuntime
    adapter_client: Any
    collector: Any
    runner: Any
    runner_binding: StorageRunnerBinding
    host_application: StorageHostApplication

    async def start(self) -> None:
        """Delegate SCM lifecycle start to the one composed Storage Host."""
        await self.host_application.start()

    async def stop(self, *, notes: str | None = None) -> None:
        """Delegate SCM lifecycle stop to the same composed Storage Host."""
        await self.host_application.stop(notes=notes)

    @property
    def host_instance_id(self) -> str:
        return self.config.host_instance_id

    @property
    def health_snapshot(self) -> dict[str, Any]:
        """Expose Host readiness using the service runner's health contract."""
        host_snapshot = self.host_application.health_snapshot
        return {
            "composition_state": "COMPOSED_INERT",
            "ready_to_start": False,
            "host_instance_id": self.config.host_instance_id,
            "readiness": host_snapshot.get("readiness", "NOT_READY"),
            "healthy": host_snapshot.get("healthy") is True,
            "host": host_snapshot,
        }


def compose_openapi_futures_storage_application(
    *,
    config: OpenApiFuturesConfigSnapshot,
    runtime: StorageIngestionRuntime,
    adapter_client: Any,
    collector: Any,
    runner: Any,
    runner_binding: StorageRunnerBinding,
    store_factory_capability: AuthorizedStoreFactoryCapability | None = None,
) -> OpenApiFuturesStorageApplication:
    """Validate and bind already-built dependencies; perform no lifecycle action."""
    if not isinstance(config, OpenApiFuturesConfigSnapshot):
        raise TypeError("config must be a validated OpenApiFuturesConfigSnapshot")
    if not isinstance(runtime, StorageIngestionRuntime):
        raise TypeError("runtime must be an already-constructed StorageIngestionRuntime")
    if runtime.state != "NEW":
        raise OpenApiFuturesCompositionError("Runtime must remain NEW during composition")

    if store_factory_capability is None:
        raise OpenApiFuturesCompositionError(
            "an explicit authorized Store Factory capability is required"
        )
    if not isinstance(store_factory_capability, AuthorizedStoreFactoryCapability):
        raise TypeError("store_factory_capability must be an AuthorizedStoreFactoryCapability")
    # Complete all pure composition checks before mutating Runtime's inert
    # capability binding, so a more specific configuration error is preserved.
    if runtime._storage_resources_factory is not None:
        raise OpenApiFuturesCompositionError(
            "a separate Storage Resources Factory cannot coexist with the Store Factory capability"
        )
    if store_factory_capability.target != config.storage_target:
        raise OpenApiFuturesCompositionError(
            "Store Factory capability target does not match validated StorageTargetPaths"
        )
    if runtime._store_factory is not store_factory_capability.factory:
        raise OpenApiFuturesCompositionError(
            "Runtime must own the exact Store Factory granted by the capability"
        )
    runtime_config_for_target = getattr(runtime, "_config", None)
    if runtime_config_for_target is None:
        raise OpenApiFuturesCompositionError("Runtime config is unavailable")
    if not _same_windows_path(
        runtime_config_for_target.database_path,
        config.storage_target.database_path,
    ):
        raise OpenApiFuturesCompositionError(
            "Runtime database path does not match validated StorageTargetPaths"
        )
    if not _same_windows_path(
        runtime_config_for_target.realtime_root,
        store_factory_capability.target.realtime_root,
    ):
        raise OpenApiFuturesCompositionError(
            "Runtime segment path does not match the capability target"
        )
    if not _same_windows_path(
        runtime_config_for_target.schema_path,
        config.schema_path,
    ):
        raise OpenApiFuturesCompositionError(
            "Runtime schema path does not match validated config"
        )
    if runtime_config_for_target.schema_version != config.schema_version:
        raise OpenApiFuturesCompositionError(
            "Runtime schema version does not match validated config"
        )
    if runtime_config_for_target.openapi_source_identity != config.source_identity:
        raise OpenApiFuturesCompositionError(
            "Runtime SourceIdentity does not match validated config"
        )
    if runtime_config_for_target.queue_maxsize != config.queue_maxsize:
        raise OpenApiFuturesCompositionError(
            "Runtime queue_maxsize does not match validated config"
        )
    if runtime_config_for_target.sequence_range_size != config.sequence_range_size:
        raise OpenApiFuturesCompositionError(
            "Runtime sequence_range_size does not match validated config"
        )
    if runtime_config_for_target.realtime_max_events != config.realtime_max_events:
        raise OpenApiFuturesCompositionError(
            "Runtime realtime_max_events does not match validated config"
        )
    if runtime_config_for_target.config_hash != config.config_hash:
        raise OpenApiFuturesCompositionError(
            "Runtime config_hash does not match validated config"
        )
    if runtime_config_for_target.host_instance_id != config.host_instance_id:
        raise OpenApiFuturesCompositionError(
            "Runtime host_instance_id does not match validated config"
        )
    try:
        runtime.bind_store_factory_capability(store_factory_capability)
    except Exception as exc:
        raise OpenApiFuturesCompositionError(
            f"Runtime rejected the Store Factory capability binding: {exc}"
        ) from exc
    if adapter_client is None or not callable(getattr(adapter_client, "events_after", None)):
        raise OpenApiFuturesCompositionError("adapter_client must be preconstructed and expose events_after")
    if collector is None:
        raise OpenApiFuturesCompositionError("collector is required")
    if runner is None or not callable(getattr(runner, "run", None)):
        raise OpenApiFuturesCompositionError("runner must be preconstructed and expose run")
    if not isinstance(runner_binding, StorageRunnerBinding):
        raise TypeError("runner_binding must be an existing StorageRunnerBinding")

    runner_function = getattr(runner, "run")
    if runner_binding.run != runner_function:
        raise OpenApiFuturesCompositionError("runner binding must target the injected Runner")

    collector_client = getattr(collector, "_client", None)
    if collector_client is not adapter_client:
        raise OpenApiFuturesCompositionError("Collector must use the injected Adapter client")
    collector_id = getattr(collector, "collector_id", getattr(collector, "_collector_id", None))
    if callable(collector_id):
        collector_id = collector_id()
    if collector_id != config.collector_id:
        raise OpenApiFuturesCompositionError("Collector ID does not match the immutable config")
    collector_identity = getattr(
        collector, "source_identity", getattr(collector, "_source_identity", None)
    )
    if callable(collector_identity):
        collector_identity = collector_identity()
    if collector_identity not in (None, config.source_identity):
        raise OpenApiFuturesCompositionError("Collector SourceIdentity does not match the immutable config")

    runtime_config = getattr(runtime, "_config", None)
    if runtime_config is None:
        raise OpenApiFuturesCompositionError("Runtime config is unavailable for pure identity comparison")
    if not _same_windows_path(runtime_config.database_path, config.storage_target.database_path):
        raise OpenApiFuturesCompositionError("Runtime database path does not match validated StorageTargetPaths")
    if not _same_windows_path(runtime_config.realtime_root, config.storage_target.realtime_root):
        raise OpenApiFuturesCompositionError("Runtime segment path does not match validated StorageTargetPaths")
    if not _same_windows_path(runtime_config.schema_path, config.schema_path):
        raise OpenApiFuturesCompositionError("Runtime schema path does not match validated config")
    if runtime_config.schema_version != config.schema_version:
        raise OpenApiFuturesCompositionError("Runtime schema version does not match validated config")
    if runtime_config.openapi_source_identity != config.source_identity:
        raise OpenApiFuturesCompositionError("Runtime SourceIdentity does not match validated config")
    if runtime_config.queue_maxsize != config.queue_maxsize:
        raise OpenApiFuturesCompositionError("Runtime queue_maxsize does not match validated config")
    if runtime_config.sequence_range_size != config.sequence_range_size:
        raise OpenApiFuturesCompositionError("Runtime sequence_range_size does not match validated config")
    if runtime_config.realtime_max_events != config.realtime_max_events:
        raise OpenApiFuturesCompositionError("Runtime realtime_max_events does not match validated config")
    if runtime_config.config_hash != config.config_hash:
        raise OpenApiFuturesCompositionError("Runtime config_hash does not match validated config")
    if runtime_config.host_instance_id != config.host_instance_id:
        raise OpenApiFuturesCompositionError("Runtime host_instance_id does not match validated config")

    components = getattr(runtime, "_components", None)
    realtime_collectors = getattr(components, "realtime_collectors", ())
    if sum(item is collector for item in realtime_collectors) != 1:
        raise OpenApiFuturesCompositionError(
            "Collector must be injected exactly once into Runtime realtime dependencies"
        )

    # Reuse the existing Host/Application boundary as the sole lifecycle owner.
    # Construction is inert: Host.start() is never called here.
    host_application = compose_storage_host_application(
        runtime=runtime,
        runners=(runner_binding,),
    )
    if host_application.runtime is not runtime or host_application.host._runtime is not runtime:
        raise OpenApiFuturesCompositionError("Storage Host must own the exact injected Runtime")
    if host_application.host._runners != (runner_binding,):
        raise OpenApiFuturesCompositionError("Storage Host must own exactly the injected RunnerBinding")

    return OpenApiFuturesStorageApplication(
        config=config,
        runtime=runtime,
        adapter_client=adapter_client,
        collector=collector,
        runner=runner,
        runner_binding=runner_binding,
        host_application=host_application,
    )


def _same_windows_path(left: Any, right: Any) -> bool:
    """Compare absolute Windows paths by normalized path identity, not spelling."""
    try:
        return ntpath.normcase(ntpath.normpath(str(left))) == ntpath.normcase(
            ntpath.normpath(str(right))
        )
    except (TypeError, ValueError):
        return False
