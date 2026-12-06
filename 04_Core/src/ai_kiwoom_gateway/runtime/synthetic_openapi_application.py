"""Isolated fake-Adapter composition for OpenAPI Futures Storage tests.

This factory is deliberately synthetic-only. It accepts a caller-supplied fake
Adapter client and a disposable root outside the repository. It never creates
OpenApiWindowsClient, ConsumerRuntime, credentials, transports, Ops processes,
or opens SQLite / network connections during composition. It only validates path and schema-file metadata.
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
            # Host.stop() from NEW does not invoke binding callbacks.
            await self._close_client_callback()


def compose_synthetic_openapi_storage_application(
    *,
    disposable_root: str | Path,
    session_id: str,
    fake_adapter_client: Any,
    interval_sec: float = 0.01,
    batch_limit: int = 10,
    queue_maxsize: int = 8,
    sequence_range_size: int = 8,
) -> SyntheticOpenApiStorageApplication:
    """Create an inert synthetic application; open no database or network connection.

    The caller must explicitly seed the checkpoint in a disposable SQLite DB
    before calling start(). Runtime startup deliberately refuses an absent
    checkpoint. Production paths and a real OpenApiWindowsClient are rejected.
    """
    root = Path(disposable_root).expanduser()
    if not root.is_absolute():
        raise ValueError("disposable_root must be absolute")
    root = root.resolve(strict=False)
    if not session_id or not session_id.strip():
        raise ValueError("session_id must not be empty")
    if fake_adapter_client is None or not callable(
        getattr(fake_adapter_client, "events_after", None)
    ):
        raise TypeError("fake_adapter_client must expose events_after()")
    if isinstance(fake_adapter_client, OpenApiWindowsClient):
        raise TypeError("real OpenApiWindowsClient is forbidden in synthetic composition")

    # Keep temporary data outside the checkout so this composition cannot be
    # pointed accidentally at runtime_data or another repository DB.
    repository_root = Path(__file__).resolve().parents[3].parent.resolve(strict=True)
    if root == repository_root or repository_root in root.parents:
        raise ValueError("disposable_root must be outside the repository")
    if not root.is_dir():
        raise ValueError("disposable_root must already exist; factory never creates directories")
    temp_root = Path(gettempdir()).resolve(strict=True)
    if root == temp_root or not root.is_relative_to(temp_root):
        raise ValueError("disposable_root must be a dedicated child of the operating-system temporary directory")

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
        openapi_source_identity=_SYNTHETIC_SOURCE_IDENTITY,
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
    runtime = StorageIngestionRuntime(
        config,
        components=StorageIngestionComponents(
            realtime_collectors=(collector,),
        ),
    )
    host = StorageIngestionHost(runtime, runners=(binding,))
    return SyntheticOpenApiStorageApplication(
        runtime=runtime,
        host=host,
        collector=collector,
        runner=runner,
        _client=fake_adapter_client,
        _close_client_callback=close_client,
    )
