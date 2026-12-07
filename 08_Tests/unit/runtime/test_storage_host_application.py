from __future__ import annotations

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
from ai_kiwoom_gateway.runtime.storage_ingestion_host import StorageIngestionHost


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


def test_composition_is_inert_and_host_owns_exact_runtime(tmp_path):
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
async def test_in_process_readiness_bridge_starts_and_reports_existing_host(tmp_path):
    from ai_kiwoom_gateway.runtime.storage_host_application import InProcessHostReadiness

    app = compose_storage_host_application(runtime=_runtime(tmp_path))
    bridge = InProcessHostReadiness(app)
    assert bridge.health_snapshot["readiness"] == "NOT_READY"
    await bridge.start()
    await bridge.wait_ready(1.0)
    assert bridge.health_snapshot["readiness"] == "READY"
    assert await bridge.wait_failed(1.0) is False
    await bridge.stop()
    assert bridge.health_snapshot["readiness"] == "NOT_READY"
