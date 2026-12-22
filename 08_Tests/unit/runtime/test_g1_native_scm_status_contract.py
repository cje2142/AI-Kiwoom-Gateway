from __future__ import annotations

"""R03: native SCM status mapping tests with all Win32 APIs mocked.

The fake dispatcher invokes the captured service-main callback synchronously.
No real Win32 DLL, SCM, service, process, Adapter or database is used.
"""

import ctypes
import threading

import pytest

import ai_kiwoom_gateway.runtime.storage_host_service as service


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


class FakeServiceStatus(ctypes.Structure):
    # Windows SERVICE_STATUS is exactly seven DWORD fields.
    _fields_ = [
        ("dwServiceType", ctypes.c_uint32),
        ("dwCurrentState", ctypes.c_uint32),
        ("dwControlsAccepted", ctypes.c_uint32),
        ("dwWin32ExitCode", ctypes.c_uint32),
        ("dwServiceSpecificExitCode", ctypes.c_uint32),
        ("dwCheckPoint", ctypes.c_uint32),
        ("dwWaitHint", ctypes.c_uint32),
    ]


class FakeAdvapi32:
    def __init__(self):
        self.statuses = []
        self.control_handler = None
        self.RegisterServiceCtrlHandlerExW = FakeFunction(
            callback=self._register_handler
        )
        self.SetServiceStatus = FakeFunction(callback=self._set_status)
        self.StartServiceCtrlDispatcherW = FakeFunction(callback=self._dispatch)
        self.service_main = None

    def _register_handler(self, _name, handler, _context):
        self.control_handler = handler
        return ctypes.c_void_p(1234)

    def _set_status(self, _handle, status_pointer):
        status = ctypes.cast(
            status_pointer, ctypes.POINTER(FakeServiceStatus)
        ).contents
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
        self.service_main = table_pointer[0].lpServiceProc
        self.service_main(0, None)
        return 1


class FakeApplication:
    def __init__(self, *, stop_error=None):
        self.stop_error = stop_error

    @property
    def health_snapshot(self):
        return {"readiness": "READY", "healthy": True}

    async def start(self):
        return None

    async def stop(self, *, notes=None):
        if self.stop_error is not None:
            raise self.stop_error


def _run_native(monkeypatch, *, app_factory, failure_reporter=None):
    fake = FakeAdvapi32()
    real_event = threading.Event

    class ControlledEvent:
        def __init__(self):
            self._event = real_event()

        def set(self):
            self._event.set()

        def wait(self, timeout=None):
            # asyncio.to_thread runs this in a worker thread. The callback is
            # deliberately invoked only when the service runtime has entered
            # its stop wait, so RUNNING is reported before STOP_PENDING.
            if fake.control_handler is not None:
                fake.control_handler(1, 0, None, None)
            self._event.set()
            return self._event.wait(0.05)

    monkeypatch.setattr(service.os, "name", "nt")
    monkeypatch.setattr(ctypes, "WinDLL", lambda *_args, **_kwargs: fake, raising=False)
    monkeypatch.setattr(ctypes, "WinError", lambda code=0: OSError(f"fake WinError {code}"), raising=False)
    monkeypatch.setattr(
        ctypes,
        "WINFUNCTYPE",
        lambda restype, *argtypes: ctypes.CFUNCTYPE(restype, *argtypes),
        raising=False,
    )
    monkeypatch.setattr(service.threading, "Event", ControlledEvent)

    service.run_windows_storage_host_service(
        service_name="AIKiwoomStorageHost",
        application_factory=app_factory,
        failure_reporter=failure_reporter,
        startup_timeout_sec=0.5,
        shutdown_timeout_sec=0.5,
    )
    return fake


def test_native_scm_success_reports_clean_stopped_exit(monkeypatch):
    fake = _run_native(
        monkeypatch,
        app_factory=lambda: FakeApplication(),
    )
    assert [item["state"] for item in fake.statuses] == [2, 4, 3, 1]
    assert fake.statuses[-1]["win32_exit"] == 0
    assert fake.statuses[-1]["service_exit"] == 0


def test_native_scm_stop_failure_reports_service_specific_nonzero_exit(monkeypatch):
    failures = []
    fake = _run_native(
        monkeypatch,
        app_factory=lambda: FakeApplication(stop_error=RuntimeError("stop failed")),
        failure_reporter=failures.append,
    )
    assert [item["state"] for item in fake.statuses] == [2, 4, 3, 1]
    assert fake.statuses[-1]["win32_exit"] == 1066
    assert fake.statuses[-1]["service_exit"] == 1
    assert len(failures) == 1
    assert "stop failed" in str(failures[0])


def test_native_scm_start_failure_reports_service_specific_nonzero_exit(monkeypatch):
    failures = []
    fake = _run_native(
        monkeypatch,
        app_factory=lambda: (_ for _ in ()).throw(RuntimeError("factory failed")),
        failure_reporter=failures.append,
    )
    assert fake.statuses[0]["state"] == 2
    assert fake.statuses[-1]["state"] == 1
    assert fake.statuses[-1]["win32_exit"] == 1066
    assert fake.statuses[-1]["service_exit"] == 1
    assert len(failures) == 1
