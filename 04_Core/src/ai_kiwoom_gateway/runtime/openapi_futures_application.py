"""Inert operational OpenAPI Futures application composition.

This deliberately does not create Runtime, Store, Provider, Adapter Client,
Collector, Runner, Host, directories, database files, or processes. It binds
already-constructed dependencies and one immutable validated config snapshot.
"""
from __future__ import annotations

from dataclasses import dataclass
import ntpath
from typing import Any

from ai_kiwoom_gateway.runtime.openapi_futures_config import (
    OpenApiFuturesConfigSnapshot,
)
from ai_kiwoom_gateway.runtime.storage_ingestion import StorageIngestionRuntime
from ai_kiwoom_gateway.runtime.storage_ingestion_host import StorageRunnerBinding


class OpenApiFuturesCompositionError(ValueError):
    """Raised when preconstructed operational dependencies do not match config."""


@dataclass(frozen=True)
class OpenApiFuturesStorageApplication:
    """Inert hand-off of validated config and preconstructed dependencies."""

    config: OpenApiFuturesConfigSnapshot
    runtime: StorageIngestionRuntime
    adapter_client: Any
    collector: Any
    runner: Any
    runner_binding: StorageRunnerBinding

    @property
    def host_instance_id(self) -> str:
        return self.config.host_instance_id

    @property
    def health_snapshot(self) -> dict[str, str | bool]:
        """Sanitized composition state; no paths or provider data are exposed."""
        return {
            "composition_state": "COMPOSED_INERT",
            "ready_to_start": False,
            "host_instance_id": self.config.host_instance_id,
        }


def compose_openapi_futures_storage_application(
    *,
    config: OpenApiFuturesConfigSnapshot,
    runtime: StorageIngestionRuntime,
    adapter_client: Any,
    collector: Any,
    runner: Any,
    runner_binding: StorageRunnerBinding,
) -> OpenApiFuturesStorageApplication:
    """Validate and bind already-built dependencies; perform no lifecycle action."""
    if not isinstance(config, OpenApiFuturesConfigSnapshot):
        raise TypeError("config must be a validated OpenApiFuturesConfigSnapshot")
    if not isinstance(runtime, StorageIngestionRuntime):
        raise TypeError("runtime must be an already-constructed StorageIngestionRuntime")
    if runtime.state != "NEW":
        raise OpenApiFuturesCompositionError("Runtime must remain NEW during composition")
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
    if runtime_config.openapi_source_identity not in (None, config.source_identity):
        raise OpenApiFuturesCompositionError("Runtime SourceIdentity conflicts with validated config")

    components = getattr(runtime, "_components", None)
    realtime_collectors = getattr(components, "realtime_collectors", ())
    if not any(item is collector for item in realtime_collectors):
        raise OpenApiFuturesCompositionError("Collector must be an already-injected Runtime realtime dependency")

    return OpenApiFuturesStorageApplication(
        config=config,
        runtime=runtime,
        adapter_client=adapter_client,
        collector=collector,
        runner=runner,
        runner_binding=runner_binding,
    )


def _same_windows_path(left: Any, right: Any) -> bool:
    """Compare absolute Windows paths by normalized path identity, not spelling."""
    try:
        return ntpath.normcase(ntpath.normpath(str(left))) == ntpath.normcase(
            ntpath.normpath(str(right))
        )
    except (TypeError, ValueError):
        return False
