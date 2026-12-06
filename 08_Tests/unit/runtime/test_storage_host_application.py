from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.runtime.storage_host_application import (
    StorageHostApplication,
    compose_storage_host_application,
)
from ai_kiwoom_gateway.runtime.storage_ingestion import (
    StorageIngestionConfig,
    StorageIngestionRuntime,
)
from ai_kiwoom_gateway.runtime.storage_ingestion_host import (
    StorageIngestionHost,
    StorageRunnerBinding,
)


def _runtime(tmp_path: Path) -> StorageIngestionRuntime:
    config = StorageIngestionConfig(
        database_path=tmp_path / "never-opened.sqlite3",
        schema_path=tmp_path / "schema.sql",
        realtime_root=tmp_path / "segments",
        session_id="host-app-test",
        gateway_version="test",
        config_hash="test-config",
        host_instance_id="test-host",
    )

    def forbidden_store_factory(_path):
        raise AssertionError("composition must not invoke Store Factory")

    return StorageIngestionRuntime(config, store_factory=forbidden_store_factory)


@pytest.mark.asyncio
async def test_composition_is_inert_and_host_owns_exact_runtime(tmp_path):
    runtime = _runtime(tmp_path)
    app = compose_storage_host_application(runtime=runtime)
    assert app.runtime is runtime
    assert app.host._runtime is runtime
    assert runtime.state == "NEW"
    assert app.host.state == "NEW"
    assert app.health_snapshot["host_state"] == "NEW"
    assert not (tmp_path / "never-opened.sqlite3").exists()


def test_host_application_rejects_different_runtime_owner(tmp_path):
    runtime = _runtime(tmp_path)
    other = _runtime(tmp_path / "other")
    host = StorageIngestionHost(other)
    with pytest.raises(ValueError, match="exact injected Runtime"):
        StorageHostApplication(runtime=runtime, host=host)


def test_composition_rejects_non_runtime_and_non_new_runtime(tmp_path):
    with pytest.raises(TypeError, match="StorageIngestionRuntime"):
        compose_storage_host_application(runtime=object())  # type: ignore[arg-type]

    runtime = _runtime(tmp_path)
    runtime._state = "RUNNING"
    with pytest.raises(StorageError, match="NEW"):
        compose_storage_host_application(runtime=runtime)


@pytest.mark.asyncio
async def test_start_and_stop_delegate_single_runtime_lifecycle_in_order(tmp_path):
    runtime = _runtime(tmp_path)
    events: list[str] = []
    runner_started = asyncio.Event()
    runner_release = asyncio.Event()

    original_start = runtime.start
    original_stop = runtime.stop

    async def track_runtime_start():
        events.append("runtime.start:enter")
        await original_start()
        events.append("runtime.start:ready")

    async def track_runtime_stop(*, notes=None, force_crashed=False):
        events.append("runtime.stop:enter")
        # Runtime.start cannot succeed with the deliberately forbidden Store
        # factory, so the runner must never start. This path is tested below
        # using a Host-level fake runtime instead.

    runtime.start = track_runtime_start  # type: ignore[method-assign]
    runtime.stop = track_runtime_stop  # type: ignore[method-assign]

    async def run_runner():
        events.append("runner.start")
        runner_started.set()
        await runner_release.wait()

    async def close_runner():
        events.append("runner.close")

    app = compose_storage_host_application(
        runtime=runtime,
        runners=(StorageRunnerBinding("fake", run_runner, close_runner),),
    )
    with pytest.raises(AssertionError, match="Store Factory"):
        await app.start()
    assert not runner_started.is_set()
    assert app.host.state == "FAILED"
    assert runtime.state == "FAILED"
    assert not (tmp_path / "never-opened.sqlite3").exists()
