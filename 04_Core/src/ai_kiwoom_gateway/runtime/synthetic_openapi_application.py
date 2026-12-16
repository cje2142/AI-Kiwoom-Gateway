"""Isolated fake-Adapter composition for OpenAPI Futures Storage tests.

This factory remains synthetic-only. It accepts a caller-supplied fake Adapter
client and a disposable root outside the repository. It never creates a real
Adapter client, ConsumerRuntime, credentials, transports, Ops processes, or
network connections.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from tempfile import gettempdir
from typing import Any, Awaitable, Callable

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
from ai_kiwoom_gateway.runtime.storage_ingestion_host import (
    StorageIngestionHost,
    StorageRunnerBinding,
)
from ai_kiwoom_gateway.runtime.openapi_futures_config import (
    OpenApiFuturesConfigSnapshot,
    StorageActivationEvidence,
    StorageEnvironment,
    authorize_storage_activation,
)
from ai_kiwoom_gateway.runtime.storage_path_policy import validate_storage_target
from ai_kiwoom_gateway.runtime.windows_storage_inspector import create_windows_inspector
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore


_SYNTHETIC_SOURCE_IDENTITY = "synthetic-adapter-source"
_SYNTHETIC_COLLECTOR_ID = "kiwoom-openapi-windows-futures"


@dataclass
class SyntheticOpenApiStorageApplication:
    """One fake-only OpenAPI Runner + Storage Host lifecycle."""

    runtime: StorageIngestionRuntime
    host: StorageIngestionHost
    collector: OpenApiFuturesCollector
    runner: OpenApiFuturesPollingRunner
    _client: Any
    _close_client_callback: Callable[[], Awaitable[None]]

    async def start(self) -> None:
        """Host starts Runtime/Writer and resolves checkpoint before Runner."""
        try:
            await self.host.start()
        except BaseException:
            await self._close_client_callback()
            raise

    async def stop(self) -> None:
        """Stop Host-owned Runner before closing its fake client and Runtime."""
        try:
            await self.host.stop(notes="synthetic OpenAPI Storage application shutdown")
        finally:
            await self._close_client_callback()


def compose_synthetic_openapi_storage_application(
    *,
    disposable_root: str | Path,
    session_id: str,
    fake_adapter_client: Any,
    source_identity: str = _SYNTHETIC_SOURCE_IDENTITY,
    interval_sec: float = 0.01,
    batch_limit: int = 10,
    queue_maxsize: int = 8,
    sequence_range_size: int = 8,
    initial_cursor_checkpoints: dict[str, int] | None = None,
) -> SyntheticOpenApiStorageApplication:
    """Create an inert synthetic app with one explicit source stream identity.

    Optional initial cursors are written only by the synthetic test Store
    Factory while it creates this disposable DB. Runtime refuses an absent
    checkpoint; no zero cursor is inferred. Production paths and a real
    OpenApiWindowsClient are rejected.
    """
    root = Path(disposable_root).expanduser()
    if not root.is_absolute():
        raise ValueError("disposable_root must be absolute")
    root = root.resolve(strict=False)
    if not session_id or not session_id.strip():
        raise ValueError("session_id must not be empty")
    if not isinstance(source_identity, str) or not source_identity.strip():
        raise ValueError("source_identity must not be empty")
    if fake_adapter_client is None or not callable(
        getattr(fake_adapter_client, "events_after", None)
    ):
        raise TypeError("fake_adapter_client must expose events_after()")
    if isinstance(fake_adapter_client, OpenApiWindowsClient):
        raise TypeError("real OpenApiWindowsClient is forbidden in synthetic composition")

    repository_root = Path(__file__).resolve().parents[3].parent.resolve(strict=True)
    if root == repository_root or repository_root in root.parents:
        raise ValueError("disposable_root must be outside the repository")
    if not root.is_dir():
        raise ValueError("disposable_root must already exist; factory never creates directories")
    temp_root = Path(gettempdir()).resolve(strict=True)
    if root == temp_root or not root.is_relative_to(temp_root):
        raise ValueError(
            "disposable_root must be a dedicated child of the operating-system temporary directory"
        )

    schema_path = Path(__file__).resolve().parents[3] / "storage" / "schema_v0.2.sql"
    if not schema_path.is_file():
        raise FileNotFoundError(f"Storage v0.2 schema is missing: {schema_path}")

    database_path = root / "storage_raw.sqlite3"
    realtime_root = root / "raw_segments"
    config = StorageIngestionConfig(
        database_path=database_path,
        schema_path=schema_path,
        realtime_root=realtime_root,
        session_id=session_id,
        gateway_version="0.2-synthetic",
        config_hash=f"synthetic:{session_id}",
        host_instance_id="synthetic-openapi-host",
        queue_maxsize=queue_maxsize,
        sequence_range_size=sequence_range_size,
        schema_version="0.2",
        openapi_source_identity=source_identity,
    )

    async def forbidden_submit(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("OpenAPI Collector submitter must be injected by Storage Runtime")

    collector = OpenApiFuturesCollector(
        client=fake_adapter_client,
        storage_submitter=forbidden_submit,
        session_id=session_id,
        collector_id=_SYNTHETIC_COLLECTOR_ID,
        start_after_sequence=0,
        source_identity=None,
    )
    runner = OpenApiFuturesPollingRunner(
        collector,
        config=OpenApiFuturesPollingConfig(
            interval_sec=interval_sec,
            batch_limit=batch_limit,
        ),
    )

    client_closed = False

    async def close_client() -> None:
        nonlocal client_closed
        if client_closed:
            return
        close = getattr(fake_adapter_client, "aclose", None)
        if callable(close):
            await close()
        client_closed = True

    async def close_binding() -> None:
        await runner.close()
        await close_client()

    binding = StorageRunnerBinding(
        name="synthetic-openapi-futures",
        run=runner.run,
        close=close_binding,
    )
    inspector = create_windows_inspector()
    storage_target = validate_storage_target(
        environment="SYNTHETIC",
        approved_root=str(root),
        repository_root=str(repository_root),
        forbidden_database_paths=(),
        expected_volume_identity=inspector.volume_identity(str(root)),
        inspector=inspector,
    )
    ops_config = OpenApiFuturesConfigSnapshot(
        environment=StorageEnvironment.SYNTHETIC,
        storage_target=storage_target,
        schema_path=str(schema_path),
        schema_version="0.2",
        schema_git_blob_sha="b3875222347ad71d43ffc62a5744a1719940655b",
        source_identity=source_identity,
        collector_id=_SYNTHETIC_COLLECTOR_ID,
        host_instance_id="synthetic-openapi-host",
        release_evidence_id="SYNTHETIC_TEST_ONLY",
        storage_target_id=f"SYNTHETIC:{session_id}",
        config_hash=f"synthetic:{session_id}",
        queue_maxsize=queue_maxsize,
        sequence_range_size=sequence_range_size,
        realtime_max_events=None,
    )
    def create_synthetic_store(path):
        store = SQLiteStore.open(path)
        try:
            store.initialize_schema(schema_path, expected_version="0.2")
            for identity, sequence in (initial_cursor_checkpoints or {}).items():
                store.initialize_source_cursor_checkpoint(
                    source_identity=identity,
                    collector_id=_SYNTHETIC_COLLECTOR_ID,
                    initial_sequence=sequence,
                )
            return store
        except BaseException:
            store.close()
            raise

    capability = authorize_storage_activation(
        config=ops_config,
        evidence=StorageActivationEvidence(
            approval_id="SYNTHETIC_TEST_ONLY",
            storage_target_id=ops_config.storage_target_id,
            volume_identity=storage_target.volume_identity,
            db_creation_authorization_id="SYNTHETIC_TEST_ONLY",
            store_factory_capability_id=f"SYNTHETIC:{session_id}:store",
        ),
        store_factory=create_synthetic_store,
    )
    runtime = StorageIngestionRuntime(
        config,
        components=StorageIngestionComponents(realtime_collectors=(collector,)),
        store_factory=create_synthetic_store,
    )
    runtime.bind_store_factory_capability(capability)
    host = StorageIngestionHost(runtime, runners=(binding,))
    return SyntheticOpenApiStorageApplication(
        runtime=runtime,
        host=host,
        collector=collector,
        runner=runner,
        _client=fake_adapter_client,
        _close_client_callback=close_client,
    )
