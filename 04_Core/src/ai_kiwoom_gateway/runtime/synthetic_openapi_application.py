"""Isolated fake-Adapter composition for OpenAPI Futures Storage tests.

This factory is deliberately synthetic-only. It accepts a caller-supplied fake
Adapter client and a disposable root outside the repository. It never creates
OpenApiWindowsClient, ConsumerRuntime, credentials, transports, Ops processes,
or performs a request during composition.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ai_kiwoom_gateway.collectors.openapi_futures import OpenApiFuturesCollector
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
    _client_closed: bool = False

    async def start(self) -> None:
        """Host starts Runtime/Writer and resolves checkpoint before Runner."""
        try:
            await self.host.start()
        except BaseException:
            await self._close_client()
            raise

    async def stop(self) -> None:
        """Stop Host-owned Runner before closing its fake client and Runtime."""
        await self.host.stop(notes="synthetic OpenAPI Storage application shutdown")

    async def _close_client(self) -> None:
        if self._client_closed:
            return
        close = getattr(self._client, "aclose", None)
        if callable(close):
            await close()
        self._client_closed = True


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
    """Create an inert synthetic application; perform no filesystem/network I/O.

    The caller must explicitly seed the checkpoint in a disposable SQLite DB
    before calling start(). Runtime startup deliberately refuses an absent
    checkpoint. Production paths and a real OpenApiWindowsClient are rejected.
    """
    root = Path(disposable_root)
    if not root.is_absolute():
        raise ValueError("disposable_root must be absolute")
    if not session_id or not session_id.strip():
        raise ValueError("session_id must not be empty")
    if fake_adapter_client is None or not callable(
        getattr(fake_adapter_client, "events_after", None)
    ):
        raise TypeError("fake_adapter_client must expose events_after()")
    if type(fake_adapter_client).__module__ == "ai_kiwoom_gateway.openapi_windows.client":
        raise TypeError("real OpenApiWindowsClient is forbidden in synthetic composition")

    # Keep temporary data outside the checkout so this composition cannot be
    # pointed accidentally at runtime_data or another repository DB.
    repository_root = Path(__file__).resolve().parents[3]
    repository_root = repository_root.parent.parent
    try:
        root.relative_to(repository_root)
    except ValueError:
        pass
    else:
        raise ValueError("disposable_root must be outside the repository")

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

    async def close_binding() -> None:
        await runner.close()
        close = getattr(fake_adapter_client, "aclose", None)
        if callable(close):
            await close()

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
    )
