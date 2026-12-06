from __future__ import annotations

import asyncio

import pytest

from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.runtime.storage_host_application import (
    StorageHostApplication,
    compose_storage_host_application,
)
from ai_kiwoom_gateway.runtime.storage_ingestion import StorageIngestionRuntime
from ai_kiwoom_gateway.runtime.storage_ingestion_host import StorageRunnerBinding


class FakeRuntime:
    def __init__(self):
        self.state = "NEW"
        self.events: list[str] = []

    @property
    def health_snapshot(self):
        return {"runtime_state": self.state, "healthy": self.state == "RUNNING"}

    async def start(self):
        self.events.append("runtime.start")
        self.state = "RUNNING"

    async def stop(self, *, notes=None, force_crashed=False):
        self.events.append("runtime.stop")
        self.state = "CLOSED"


@pytest.mark.asyncio
async def test_composition_is_inert_and_host_owns_exact_runtime():
    runtime = StorageIngestionRuntime.__new__(StorageIngestionRuntime)
    runtime._state = "NEW"
    # The wrapper uses state and Host constructor stores the injected object;
    # no Runtime.start, Store factory, path, or SQLite operation is invoked.
    app = compose_storage_host_application(runtime=runtime)
    assert app.runtime is runtime
    assert app.host._runtime is runtime
    assert runtime.state == "NEW"
    assert app.host.state == "NEW"
    assert app.health_snapshot["host_state"] == "NEW"


def test_host_application_rejects_different_runtime_owner():
    runtime = StorageIngestionRuntime.__new__(StorageIngestionRuntime)
    runtime._state = "NEW"
    other = StorageIngestionRuntime.__new__(StorageIngestionRuntime)
    other._state = "NEW"
    from ai_kiwoom_gateway.runtime.storage_ingestion_host import StorageIngestionHost
    host = StorageIngestionHost(other)
    with pytest.raises(ValueError, match="exact injected Runtime"):
        StorageHostApplication(runtime=runtime, host=host)


def test_composition_rejects_non_runtime_and_non_new_runtime():
    with pytest.raises(TypeError, match="StorageIngestionRuntime"):
        compose_storage_host_application(runtime=object())  # type: ignore[arg-type]

    runtime = StorageIngestionRuntime.__new__(StorageIngestionRuntime)
    runtime._state = "RUNNING"
    with pytest.raises(StorageError, match="NEW"):
        compose_storage_host_application(runtime=runtime)


@pytest.mark.asyncio
async def test_start_and_stop_delegate_single_runtime_lifecycle_in_order():
    events: list[str] = []
    runtime = StorageIngestionRuntime.__new__(StorageIngestionRuntime)
    runtime._state = "NEW"
    runtime.health_snapshot = {"healthy": False}

    async def start_runtime():
        events.append("runtime.start")
        runtime._state = "RUNNING"

    async def stop_runtime(*, notes=None, force_crashed=False):
        events.append("runtime.stop")
        runtime._state = "CLOSED"

    runtime.start = start_runtime
    runtime.stop = stop_runtime

    runner_started = asyncio.Event()
    runner_release = asyncio.Event()

    async def run_runner():
        assert runtime.state == "RUNNING"
        events.append("runner.start")
        runner_started.set()
        await runner_release.wait()

    async def close_runner():
        events.append("runner.close")

    app = compose_storage_host_application(
        runtime=runtime,
        runners=(StorageRunnerBinding("fake", run_runner, close_runner),),
    )

    await app.start()
    await runner_started.wait()
    assert events[:2] == ["runtime.start", "runner.start"]
    assert app.health_snapshot["host_state"] == "RUNNING"

    stopping = asyncio.create_task(app.stop(notes="test"))
    for _ in range(100):
        if app.host.state == "STOPPING":
            break
        await asyncio.sleep(0)
    runner_release.set()
    await stopping

    assert events == [
        "runtime.start",
        "runner.start",
        "runner.close",
        "runtime.stop",
    ]
    assert app.host.state == "CLOSED"
    assert runtime.state == "CLOSED"
