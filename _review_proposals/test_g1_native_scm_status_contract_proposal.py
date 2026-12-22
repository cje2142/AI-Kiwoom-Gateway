from __future__ import annotations

"""R03: isolated native SCM status mapping tests.

All Win32 APIs are replaced with Python fakes. The fake SCM dispatcher invokes
the real service-main callback created by storage_host_service, and the fake
control handler receives a STOP event from a separate thread after RUNNING is
published. No real SCM, service, process, Adapter, network endpoint or database
is accessed.
"""

import ctypes
import threading
import time
from types import SimpleNamespace
from typing import Callable

import pytest

import ai_kiwoom_gateway.runtime.storage_host_service as service


# SERVICE_STATUS values used by the production adapter.
SERVICE_STOPPED = 1
SERVICE_START_PENDING = 2
SERVICE_STOP_PENDING = 3
SERVICE_RUNNING = 4
SERVICE_CONTROL_STOP = 1
ERROR_SERVICE_SPECIFIC_ERROR = 1066


class FakeFunction:
    """Callable stand-in for one exported advapi32 function."""

    def __init__(self, callback: Callable | None = None, return_value: int = 1):
        self.callback = callback
        self.return_value = return_value
        self.argtypes = None
        self.restype = None

    def __call__(self, *args):
        if self.callback is not None:
            return self.callback(*args)
        return self.return_value


class FakeServiceStatus(ctypes.Structure):
    """Native SERVICE_STATUS memory layout: seven DWORD fields."""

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
    """Capture the registered service callbacks and published status values."""

    def __init__(self):
        self.statuses: list[dict[str, int]] = []
        self.timeline: list[str] = []
        self.control_handler = None
        self.service_main = None
        self.status_condition = threading.Condition()
        self.handler_registered = threading.Event()
        self.dispatch_completed = threading.Event()

        self.RegisterServiceCtrlHandlerExW = FakeFunction(
            callback=self._register_handler
        )
        self.SetServiceStatus = FakeFunction(callback=self._set_status)
        self.StartServiceCtrlDispatcherW = FakeFunction(callback=self._dispatch)

    def _register_handler(self, _service_name, handler, _context):
        # Retain the exact ctypes callback object so it remains alive and callable.
        self.control_handler = handler
        self.handler_registered.set()
        return ctypes.c_void_p(1234)

    def _set_status(self, _handle, status_pointer):
        status = ctypes.cast(
            status_pointer, ctypes.POINTER(FakeServiceStatus)
        ).contents
        snapshot = {
            "state": int(status.dwCurrentState),
            "win32_exit": int(status.dwWin32ExitCode),
            "service_exit": int(status.dwServiceSpecificExitCode),
            "controls": int(status.dwControlsAccepted),
            "checkpoint": int(status.dwCheckPoint),
            "wait_hint": int(status.dwWaitHint),
        }
        with self.status_condition:
            self.statuses.append(snapshot)
            self.timeline.append(f"status:{snapshot['state']}")
            self.status_condition.notify_all()
        return 1

    def _dispatch(self, table_pointer):
        try:
            self.service_main = table_pointer[0].lpServiceProc
            # This is the actual SERVICE_MAIN callback passed by production code.
            self.service_main(0, None)
            return 1
        finally:
            self.dispatch_completed.set()

    def states(self) -> list[int]:
        with self.status_condition:
            return [item["state"] for item in self.statuses]

    def wait_for_state(self, state: int, timeout: float = 1.0) -> bool:
        deadline = time.monotonic() + timeout
        with self.status_condition:
            while not any(item["state"] == state for item in self.statuses):
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return False
                self.status_condition.wait(remaining)
        return True

    def send_stop(self) -> int:
        if not self.handler_registered.wait(1.0):
            raise AssertionError("SCM_HANDLER_NOT_REGISTERED")
        handler = self.control_handler
        if handler is None:
            raise AssertionError("SCM_CONTROL_HANDLER_MISSING")
        # SERVICE_CONTROL_STOP is delivered via the retained native callback.
        return int(handler(SERVICE_CONTROL_STOP, 0, None, None))


class FakeApplication:
    """Small Host fake whose start/stop do not access external resources."""

    def __init__(
        self,
        *,
        start_error: BaseException | None = None,
        stop_error: BaseException | None = None,
    ):
        self.start_error = start_error
        self.stop_error = stop_error
        self.started = False
        self.stopped = False

    @property
    def health_snapshot(self):
        return {"readiness": "READY", "healthy": True}

    async def start(self):
        if self.start_error is not None:
            raise self.start_error
        self.started = True

    async def stop(self, *, notes=None):
        self.stopped = True
        if self.stop_error is not None:
            raise self.stop_error


def _run_native(
    monkeypatch,
    *,
    app_factory: Callable,
    failure_reporter: Callable | None = None,
    send_stop: bool = True,
):
    """Run the production native adapter with mocked DLL exports only."""
    fake = FakeAdvapi32()
    real_event = threading.Event

    class ControlledEvent:
        """Preserve real Event semantics for the service runtime wait."""

        def __init__(self):
            self._event = real_event()

        def set(self):
            self._event.set()

        def wait(self, timeout=None):
            # The native handler thread sets this event after RUNNING appears.
            return self._event.wait(timeout)

    # Isolate all native bindings. No real DLL can be loaded by this test.
    monkeypatch.setattr(service.os, "name", "nt")
    monkeypatch.setattr(
        ctypes, "WinDLL", lambda *_args, **_kwargs: fake, raising=False
    )
    monkeypatch.setattr(
        ctypes,
        "WinError",
        lambda code=0: OSError(f"fake WinError {code}"),
        raising=False,
    )
    monkeypatch.setattr(ctypes, "get_last_error", lambda: 0, raising=False)
    monkeypatch.setattr(
        ctypes,
        "WINFUNCTYPE",
        lambda restype, *argtypes: ctypes.CFUNDCTIPTYPE(restype, *argtypes),
        raising=False,
    )
    # limit change to module-local threading reference only
    monkeypatch.setattr(service, "threading", SimpleNamespace(Event=ControlledEvent))

    sender_errors: list[BaseException] = []
    sender = None

    if send_stop:
        def deliver_stop():
            try:
                if not fake.wait_for_state(SERVICE_RUNNING, timeout=1.0):
                    raise AssertionError("SERVICE_NEVER_REACHED_RUNNING")
                result = fake.send_stop()
                if result != 0:
                    raise AssertionError(f"SCM_STOP_HANDLER_RESULT={result}")
            except BaseException as exc:
                sender_errors.append(exc)

        sender = threading.Thread(
            target=deliver_stop,
            name="fake-scm-stop-controller",
            daemon=True,
        )
        sender.start()

    observed_failure_reporter = None
    if failure_reporter is not None:
        def observed_failure_reporter(exc):
            fake.timeline.append("failure_reported")
            failure_reporter(exc)

    try:
        service.run_windows_storage_host_service(
            service_name="AIKiwoomStorageHost",
            application_factory=app_factory,
            failure_reporter=observed_failure_reporter,
            startup_timeout_sec=0.5,
            shutdown_timeout_sec=0.5,
        )
    finally:
        if sender is not None:
            sender.join(timeout=1.5)

    if sender is not None:
        assert not sender.is_alive(), "SCM_STOP_SENDER_DID_NOT_FINISH"
    assert not sender_errors, f"SCM_STOP_SENDER_ERRORS={sender_errors!r}"
    assert fake.dispatch_completed.is_set(), "SCM_DISPATCH_DID_NOT_COMPLETE"
    return fake


def test_native_scm_success_reports_full_stop_transition(monkeypatch):
    app = FakeApplication()
    fake = _run_native(monkeypatch, app_factory=lambda: app)

    assert fake.states() == [
        SERVICE_START_PENDING,
        SERVICE_RUNNING,
        SERVICE_STOP_PENDING,
        SERVICE_STOPPED,
    ]
    assert app.started is True
    assert app.stopped is True
    assert fake.statuses[-1]["win32_exit"] == 0
    assert fake.statuses[-1]["service_exit"] == 0


def test_native_scm_stop_failure_reports_nonzero_service_exit(monkeypatch):
    failures: list[BaseException] = []
    app = FakeApplication(stop_error=RuntimeError("stop failed"))
    fake = _run_native(
        monkeypatch,
        app_factory=lambda: app,
        failure_reporter=failures.append,
    )

    assert fake.states() == [
        SERVICE_START_PENDING,
        SERVICE_RUNNING,
        SERVICE_STOP_PENDING,
        SERVICE_STOPPED,
    ]
    assert app.stopped is True
    assert fake.statuses[-1]["win32_exit"] == ERROR_SERVICE_SPECIFIC_ERROR
    assert fake.statuses[-1]["service_exit"] == 1
    assert len(failures) == 1
    assert "stop failed" in str(failures[0])
    assert fake.timeline.index("failure_reported") < fake.timeline.index(
        f"status:{SERVICE_STOPPED}"
    )


def test_native_scm_start_failure_reports_nonzero_exit_without_running(monkeypatch):
    failures: list[BaseException] = []
    app = FakeApplication(start_error=RuntimeError("start failed"))
    fake = _run_native(
        monkeypatch,
        app_factory=lambda: app,
        failure_reporter=failures.append,
        send_stop=False,
    )

    assert fake.states() == [SERVICE_START_PENDING, SERVICE_STOPPED]
    assert app.started is False
    # Startup failure triggers best-effort Host cleanup.
    assert app.stopped is True
    assert fake.statuses[-1]["win32_exit"] == ERROR_SERVICE_SPECIFIC_ERROR
    assert fake.statuses[-1]["service_exit"] == 1
    assert len(failures) == 1
    assert "start failed" in str(failures[0])
    assert fake.timeline.index("failure_reported") < fake.timeline.index(
        f"status:{SERVICE_STOPPED}"
    )

