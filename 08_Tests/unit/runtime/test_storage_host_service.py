import asyncio
import threading

import pytest

from ai_kiwoom_gateway.runtime.storage_host_service import (
    ServiceLifecycleError,
    ServiceLifecycleState,
    StorageHostServiceRuntime,
    run_windows_storage_host_service,
)


class FakeStorageHostApplication:
    def __init__(self, *, snapshot=None, start_error=None, stop_error=None):
        self._snapshot = snapshot or {"readiness": "READY", "healthy": True}
        self.start_error = start_error
        self.stop_error = stop_error
        self.start_calls = 0
        self.stop_calls = 0

    @property
    def health_snapshot(self):
        return self._snapshot

    async def start(self):
        self.start_calls += 1
        if self.start_error is not None:
            raise self.start_error

    async def stop(self, *, notes=None):
        self.stop_calls += 1
        if self.stop_error is not None:
            raise self.stop_error


async def _wait_for_state(updates, state):
    for _ in range(100):
        if any(update.state is state for update in updates):
            return
        await asyncio.sleep(0.01)
    raise AssertionError(f"service did not report {state.value}")


@pytest.mark.asyncio
async def test_service_reports_running_only_after_ready_then_stops_in_order():
    stop_requested = threading.Event()
    updates = []
    app = FakeStorageHostApplication()
    runtime = StorageHostServiceRuntime(
        application_factory=lambda: app,
        report_status=updates.append,
        stop_requested=stop_requested,
    )

    task = asyncio.create_task(runtime.run())
    await _wait_for_state(updates, ServiceLifecycleState.RUNNING)
    assert [item.state for item in updates] == [
        ServiceLifecycleState.START_PENDING,
        ServiceLifecycleState.RUNNING,
    ]

    runtime.request_stop()
    await asyncio.wait_for(task, timeout=1.0)

    assert [item.state for item in updates] == [
        ServiceLifecycleState.START_PENDING,
        ServiceLifecycleState.RUNNING,
        ServiceLifecycleState.STOP_PENDING,
        ServiceLifecycleState.STOPPED,
    ]
    assert updates[1].controls_accepted is True
    assert updates[2].controls_accepted is False
    assert app.start_calls == 1
    assert app.stop_calls == 1


@pytest.mark.asyncio
async def test_service_awaits_async_application_factory():
    stop_requested = threading.Event()
    updates = []
    app = FakeStorageHostApplication()
    factory_calls = []

    async def application_factory():
        factory_calls.append("called")
        await asyncio.sleep(0)
        return app

    runtime = StorageHostServiceRuntime(
        application_factory=application_factory,
        report_status=updates.append,
        stop_requested=stop_requested,
    )

    task = asyncio.create_task(runtime.run())
    await _wait_for_state(updates, ServiceLifecycleState.RUNNING)
    runtime.request_stop()
    await asyncio.wait_for(task, timeout=1.0)

    assert factory_calls == ["called"]
    assert app.start_calls == 1
    assert app.stop_calls == 1
    assert updates[-1].state is ServiceLifecycleState.STOPPED


@pytest.mark.asyncio
async def test_service_fails_closed_when_host_is_not_ready():
    updates = []
    app = FakeStorageHostApplication(
        snapshot={"readiness": "STARTING", "healthy": False}
    )
    runtime = StorageHostServiceRuntime(
        application_factory=lambda: app,
        report_status=updates.append,
        stop_requested=threading.Event(),
    )

    with pytest.raises(ServiceLifecycleError, match="healthy READY"):
        await runtime.run()

    assert ServiceLifecycleState.RUNNING not in [item.state for item in updates]
    assert updates[-1].state is ServiceLifecycleState.FAILED
    assert updates[-1].exit_code != 0
    assert app.stop_calls == 1


@pytest.mark.asyncio
async def test_service_cleans_host_after_start_failure():
    updates = []
    failures = []
    events = []
    app = FakeStorageHostApplication(start_error=RuntimeError("host start failed"))

    def report_status(update):
        updates.append(update)
        events.append(update.state)

    def report_failure(exc):
        failures.append(exc)
        events.append("DIAGNOSTIC")

    runtime = StorageHostServiceRuntime(
        application_factory=lambda: app,
        report_status=report_status,
        stop_requested=threading.Event(),
        failure_reporter=report_failure,
    )

    with pytest.raises(ServiceLifecycleError, match="host start failed"):
        await runtime.run()

    assert updates[-1].state is ServiceLifecycleState.FAILED
    assert len(failures) == 1
    assert str(failures[0]) == "host start failed"
    assert events.index("DIAGNOSTIC") < events.index(ServiceLifecycleState.FAILED)
    assert app.start_calls == 1
    assert app.stop_calls == 1


@pytest.mark.asyncio
async def test_service_reports_failure_if_graceful_host_stop_fails():
    stop_requested = threading.Event()
    updates = []
    app = FakeStorageHostApplication(stop_error=RuntimeError("host stop failed"))
    runtime = StorageHostServiceRuntime(
        application_factory=lambda: app,
        report_status=updates.append,
        stop_requested=stop_requested,
    )

    task = asyncio.create_task(runtime.run())
    await _wait_for_state(updates, ServiceLifecycleState.RUNNING)
    runtime.request_stop()

    with pytest.raises(ServiceLifecycleError, match="host stop failed"):
        await asyncio.wait_for(task, timeout=1.0)

    assert updates[-1].state is ServiceLifecycleState.FAILED
    assert app.stop_calls == 1


def test_scm_dispatch_is_rejected_off_windows_without_composing_host(monkeypatch):
    import ai_kiwoom_gateway.runtime.storage_host_service as service_module

    factory_calls = []
    monkeypatch.setattr(service_module.os, "name", "posix")

    with pytest.raises(OSError, match="only available on Windows"):
        run_windows_storage_host_service(
            service_name="AIKiwoomStorageHost",
            application_factory=lambda: factory_calls.append(True),
        )

    assert factory_calls == []
