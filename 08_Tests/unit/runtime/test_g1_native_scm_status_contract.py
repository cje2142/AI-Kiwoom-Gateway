from __future__ import annotations

"""R03: native SCM status mapping tests with all Win32 APIs mocked."""

import asyncio
import ctypes
import threading

import pytest

from ai_kiwoom_gateway.runtime.storage_host_service import (
    ServiceLifecycleError,
    StorageHostApplication,
    run_windows_storage_host_service,
)


class FakeFunction:
    def __init__(self, callback=None, return_value=1):
        self.callback = callback
        self.return_value = return_value
        self.argtypes = None
        self.restype = None

    def __call__(self, *args):
        if self.callback is not None:
            return self.callback(*args)
        return self.return_value


class FakeAdvapi32:
    def __init__(self):
        self.statuses = []
        self.handler = None
        self.service_main = None
        self.RegisterServiceCtrlHandlerExW = FakeFunction(
            callback=lambda *_args: ctypes.c_void_p(1234)
        )
        self.SetServiceStatus = FakeFunction(callback=self._set_status)
        self.StartServiceCtrlDispatcherW = FakeFunction(callback=self._dispatch)

    def _set_status(self, _handle, status_pointer):
        status = ctypes.cast(status_pointer, ctypes.POINTER(_SERVICE_STATUS)).contents
        self.statuses.append({
            "state": int(status.dwCurrentState),
            "win32_exit": int(status.dwWin32ExitCode),
            "service_exit": int(status.dwServiceSpecificExitCode),
            "controls": int(status.dwControlsAccepted),
            "checkpoint": int(status.dwCheckPoint),
            "wait_hint": int(status.dwWaitHint),
        })
        return 1

    def _dispatch(self, table_pointer):
        entry = table_pointer[0]
        self.service_main = entry.lpServiceProc
        self.service_main(0, None)
        return 1


class _SERVICE_STATUS(ctypes.Structure):
    _fields_ = [
        ("dwServiceType", ctypes.c_uint32),
        ("dwCurrentState", ctypes.c_uint32),
        ("dwControlsAccepted", ctypes.c_uint32),
        ("dwWin32ExitCode", ctypes.c_uint32),
        ("dwServiceSpecificExitCode", ctypes.c_uint32),
        ("dwCheckPoint", ctypes.c_uint32),
        ("dwWaitHint", ctypes.c_uint32),
    ]


class FakeApplication:
    def __init__(self, *, stop_error=None):
        self.stop_error = stop_error

    @property
    def health_snapshot(self):
        return {"readiness": "READY", "healthy": True}

    async def start(self):
        return None

    async def stop(self, *, notes=None):
        if self.stop_error:
            raise self.stop_error


def _install_native_fakes(monkeypatch, *, app_factory, stop_request=False, failure_reporter=None):
    import ai_kiwoom_gateway.runtime.storage_host_service as service

    fake = FakeAdvapi32()
    monkeypatch.setattr(service.os, "name", "nt")
    monkeypatch.setattr(ctypes, "WinDLL", lambda *_args, **_kwargs: fake, raising=True)
    monkeypatch.setattr(ctypes, "WINFUNCTYPE", lambda *_args, **_kwargs: FakeFunction)
    monkeypatch.setattr(ctypes, "WinError", lambda code=0: OSError(f"fake winerror {code}"))
    result = {"native": fake, "stop_event": None}

    def factory():
        if stop_request:
            # Request stop from the service-main thread after RUNNING has been published.
            # A timer/thread is unnecessary: set the event immediately after the runtime
            # signals its start transition via the wrapper report below.
            pass
        return app_factory()

    # Replace threading.Event with a deterministic event which is signalled after RUNNING.
    real_event = threading.Event

    class StopAfterRunningEvent:
        def __init__(self):
            self._event = real_event()

        def set(self):
            self._event.set()

        def wait(self, timeout=None):
            self._event.wait(0.02)
            return self._event.is_set()

    if stop_request:
        monkeypatch.setattr(service.threading, "Event", StopAfterRunningEvent)

    run_windows_storage_host_service(
        service_name="AIKiwoomStorageHost",
        application_factory=factory,
        failure_reporter=failure_reporter,
        startup_timeout_sec=0.1,
        shutdown_timeout_sec=0.1,
    )
    return fake


def test_native_scm_success_reports_clean_stopped_exit(monkeypatch):
    fake = _install_native_fakes(
        monkeypatch,
        app_factory=lambda: FakeApplication(),
        stop_request=True,
    )
    # Native status sequence: START_PENDING, RUNNING, STOP_PENDING, STOPPED.
    assert [item["state"] for item in fake.statuses] == [2, 4, 3, 1]
    stopped = fake.statuses[-1]
    assert stopped["win32_exit"] == 0
    assert stopped["service_exit"] == 0


def test_native_scm_failure_reports_service_specific_nonzero_exit(monkeypatch):
    failures = []
    fake = _install_native_fakes(
        monkeypatch,
        app_factory=lambda: FakeApplication(stop_error=RuntimeError("stop failed")),
        stop_request=True,
        failure_reporter=failures.append,
    )
    assert [item["state"] for item in fake.statuses] == [2, 4, 3, 1]
    stopped = fake.statuses[-1]
    assert stopped["win32_exit"] == 1066
    assert stopped["service_exit"] == 1
    assert len(failures) == 1
    assert "stop failed" in str(failures[0])


def test_native_scm_start_failure_is_reported_as_service_specific_error(monkeypatch):
    failures = []
    fake = _install_native_fakes(
        monkeypatch,
        app_factory=lambda: (_ for _ in ()).throw(RuntimeError("factory failed")),
        failure_reporter=failures.append,
    )
    assert fake.statuses[0]["state"] == 2
    assert fake.statuses[-1]["state"] == 1
    assert fake.statuses[-1]["win32_exit"] == 1066
    assert fake.statuses[-1]["service_exit"] == 1
    assert len(failures) == 1
