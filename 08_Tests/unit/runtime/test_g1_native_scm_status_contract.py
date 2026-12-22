from __future__ import annotations

"""R03: native SCM status mapping tests with all Win32 APIs mocked.

The fake dispatcher invokes the captured service-main callback synchronously.
No real Win32 DLL, SCM, service, process, Adapter or database is used.
"""

import ctypes
import threading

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


class FakeAdvapi32:
    def __init__(self):
        self.statuses = []
        self.service_main = None
        self.RegisterServiceCtrlHandlerExW = FakeFunction(
            callback=lambda *_args: ctypes.c_void_p(1234)
        )
        self.SetServiceStatus = FakeFunction(callback=self._set_status)
        self.StartServiceCtrlDispatcherW = FakeFunction(callback=self._dispatch)

    def _set_status(self, _handle, status_pointer):
        status = ctypes.cast(status_pointer, ctypes.POINTER(service.run_windows_storage_host_service.__globals__["_unused"])).contents
        return 1

    def _dispatch(self, table_pointer):
        entry = table_pointer[0]
        self.service_main = entry.lpServiceProc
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


def _run_native(monkeypatch, *, app_factory, stop_after_running, failure_reporter=None):
    fake = FakeAdvapi32()
    monkeypatch.setattr(service.os, "name", "nt")
    monkeypatch.setattr(ctypes, "WinDLL", lambda *_args, **_kwargs: fake, raising=True)
    monkeypatch.setattr(ctypes, "WinError", lambda code=0: OSError(f"fake WinError {code}"))

    # Patch the ctypes status constructor's native writer boundary by wrapping
    # SetServiceStatus. The pointer layout is asserted against the module's
    # private native structure, captured from the call's pointee type.
    native_status_type = None
    original_winfunc = ctypes.WINFUNCTYPE if hasattr(ctypes, "WINFUNCTYPE") else None
    monkeypatch.setattr(ctypes, "WINFUNCTYPE", lambda *_args, **_kwargs: FakeFunction)
    
    def read_status(_handle, pointer):
        nonlocal native_status_type
        pointee_type = ctypes.cast(pointer, ctypes.POINTER(ctypes.Structure))._type_
        native_status_type = pointee_type
        status = ctypes.cast(pointer, ctypes.POINTER(pointee_type)).contents
        fake.statuses.append({
            "state": int(status.dwCurrentState),
            "win32_exit": int(status.dwWin32ExitCode),
            "service_exit": int(status.dwServiceSpecificExitCode),
            "controls": int(status.dwControlsAccepted),
            "checkpoint": int(status.dwCheckPoint),
            "wait_hint": int(status.dwWaitHint),
        })
        if stop_after_running and int(status.dwCurrentState) == 4:
            # The runtime waits on this Event on a worker thread. Signalling
            # from the SetServiceStatus call makes the test deterministic.
            stop_event.set()
        return 1

    fake.SetServiceStatus = FakeFunction(callback=read_status)
    real_event = threading.Event
    stop_event = real_event()

    class ControlledEvent:
        def set(self):
            stop_event.set()

        def wait(self, timeout=None):
            return stop_event.wait(timeout)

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
        stop_after_running=True,
    )
    assert [item["state"] for item in fake.statuses] == [2, 4, 3, 1]
    assert fake.statuses[-1]["win32_exit"] == 0
    assert fake.statuses[-1]["service_exit"] == 0


def test_native_scm_stop_failure_reports_service_specific_nonzero_exit(monkeypatch):
    failures = []
    fake = _run_native(
        monkeypatch,
        app_factory=lambda: FakeApplication(stop_error=RuntimeError("stop failed")),
        stop_after_running=True,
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
        stop_after_running=False,
        failure_reporter=failures.append,
    )
    assert fake.statuses[0]["state"] == 2
    assert fake.statuses[-1]["state"] == 1
    assert fake.statuses[-1]["win32_exit"] == 1066
    assert fake.statuses[-1]["service_exit"] == 1
    assert len(failures) == 1
