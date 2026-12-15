"""SCM-owned, in-process Storage Host lifecycle.

This is an alternative to Gateway-owned child-process supervision: the
Storage Host application runs inside the SCM-started service process. This
module never creates a child process. A composition root supplies an inert
StorageHostApplication factory when it wires the service entrypoint.
"""
from __future__ import annotations

import asyncio
import inspect
import ctypes
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import Enum
import os
import threading
from typing import Awaitable, Protocol


class ServiceLifecycleError(RuntimeError):
    """Raised when the service cannot reach or leave a safe Host state."""


class ServiceLifecycleState(str, Enum):
    START_PENDING = "START_PENDING"
    RUNNING = "RUNNING"
    STOP_PENDING = "STOP_PENDING"
    STOPPED = "STOPPED"
    FAILED = "FAILED"


@dataclass(frozen=True)
class ServiceStatusUpdate:
    state: ServiceLifecycleState
    controls_accepted: bool
    wait_hint_ms: int
    exit_code: int = 0


class StorageHostApplication(Protocol):
    @property
    def health_snapshot(self) -> Mapping[str, object]: ...

    async def start(self) -> None: ...

    async def stop(self, *, notes: str | None = None) -> None: ...


class StorageHostServiceRuntime:
    """Run one already-composed Host inside the current service process."""

    def __init__(
        self,
        *,
        application_factory: Callable[[], StorageHostApplication | Awaitable[StorageHostApplication]],
        report_status: Callable[[ServiceStatusUpdate], None],
        stop_requested: threading.Event,
        failure_reporter: Callable[[BaseException], None] | None = None,
        startup_timeout_sec: float = 30.0,
        shutdown_timeout_sec: float = 30.0,
    ) -> None:
        if not callable(application_factory):
            raise TypeError("application_factory must be callable")
        if not callable(report_status):
            raise TypeError("report_status must be callable")
        if failure_reporter is not None and not callable(failure_reporter):
            raise TypeError("failure_reporter must be callable")
        if not callable(getattr(stop_requested, "wait", None)) or not callable(
            getattr(stop_requested, "set", None)
        ):
            raise TypeError("stop_requested must provide wait() and set()")
        for name, value in (
            ("startup_timeout_sec", startup_timeout_sec),
            ("shutdown_timeout_sec", shutdown_timeout_sec),
        ):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
                raise ValueError(f"{name} must be positive")
        self._application_factory = application_factory
        self._report_status = report_status
        self._failure_reporter = failure_reporter
        self._stop_requested = stop_requested
        self._startup_timeout_sec = float(startup_timeout_sec)
        self._shutdown_timeout_sec = float(shutdown_timeout_sec)
        self._state = ServiceLifecycleState.STOPPED

    @property
    def state(self) -> ServiceLifecycleState:
        return self._state

    def request_stop(self) -> None:
        """Signal the service loop from an SCM control-handler thread."""
        self._stop_requested.set()

    def _publish(
        self,
        state: ServiceLifecycleState,
        *,
        exit_code: int = 0,
    ) -> None:
        self._state = state
        self._report_status(
            ServiceStatusUpdate(
                state=state,
                controls_accepted=state is ServiceLifecycleState.RUNNING,
                wait_hint_ms=(
                    int(self._startup_timeout_sec * 1000)
                    if state is ServiceLifecycleState.START_PENDING
                    else int(self._shutdown_timeout_sec * 1000)
                    if state is ServiceLifecycleState.STOP_PENDING
                    else 0
                ),
                exit_code=exit_code,
            )
        )

    async def run(self) -> None:
        """Start only after composition; report RUNNING only when Host is ready."""
        application: StorageHostApplication | None = None
        stop_attempted = False
        self._publish(ServiceLifecycleState.START_PENDING)
        try:
            application = self._application_factory()
            if inspect.isawaitable(application):
                application = await application
            if not callable(getattr(application, "start", None)) or not callable(
                getattr(application, "stop", None)
            ):
                raise ServiceLifecycleError(
                    "application factory did not return a Host application"
                )
            await asyncio.wait_for(
                application.start(),
                timeout=self._startup_timeout_sec,
            )
            snapshot = application.health_snapshot
            if not isinstance(snapshot, Mapping):
                raise ServiceLifecycleError("Host health snapshot is not a mapping")
            if snapshot.get("readiness") != "READY" or snapshot.get("healthy") is not True:
                raise ServiceLifecycleError(
                    "Host did not report healthy READY after startup"
                )
            self._publish(ServiceLifecycleState.RUNNING)
            await asyncio.to_thread(self._stop_requested.wait)
            self._publish(ServiceLifecycleState.STOP_PENDING)
            stop_attempted = True
            await asyncio.wait_for(
                application.stop(notes="Windows service stop"),
                timeout=self._shutdown_timeout_sec,
            )
            self._publish(ServiceLifecycleState.STOPPED)
        except BaseException as exc:
            if self._failure_reporter is not None:
                try:
                    # Persist the root startup exception before telling SCM
                    # that the service has stopped; SCM may return to the
                    # controller as soon as STOPPED is reported.
                    self._failure_reporter(exc)
                except BaseException:
                    pass
            cleanup_error: BaseException | None = None
            if application is not None and not stop_attempted:
                try:
                    await asyncio.wait_for(
                        application.stop(notes=f"service startup failed: {type(exc).__name__}"),
                        timeout=self._shutdown_timeout_sec,
                    )
                except BaseException as cleanup_exc:
                    cleanup_error = cleanup_exc
            self._publish(ServiceLifecycleState.FAILED, exit_code=1)
            if isinstance(exc, (KeyboardInterrupt, SystemExit, asyncio.CancelledError)):
                raise
            if cleanup_error is not None:
                raise ServiceLifecycleError(
                    f"service lifecycle failed ({exc}); Host cleanup failed ({cleanup_error})"
                ) from cleanup_error
            raise ServiceLifecycleError(f"service lifecycle failed: {exc}") from exc


def run_windows_storage_host_service(
    *,
    service_name: str,
    application_factory: Callable[[], StorageHostApplication | Awaitable[StorageHostApplication]],
    failure_reporter: Callable[[BaseException], None] | None = None,
    startup_timeout_sec: float = 30.0,
    shutdown_timeout_sec: float = 30.0,
) -> None:
    """Connect an in-process Host runtime to the Windows Service Control Manager.

    This function does not install, start, or stop a service. The SCM must
    already have started this executable and registered the supplied name.
    """
    if os.name != "nt":
        raise OSError("Windows Service Control Manager is only available on Windows")
    if not isinstance(service_name, str) or not service_name.strip():
        raise ValueError("service_name must be non-empty")
    if not callable(application_factory):
        raise TypeError("application_factory must be callable")
    if failure_reporter is not None and not callable(failure_reporter):
        raise TypeError("failure_reporter must be callable")

    from ctypes import wintypes

    SERVICE_WIN32_OWN_PROCESS = 0x00000010
    SERVICE_STOPPED = 0x00000001
    SERVICE_START_PENDING = 0x00000002
    SERVICE_STOP_PENDING = 0x00000003
    SERVICE_RUNNING = 0x00000004
    SERVICE_ACCEPT_STOP = 0x00000001
    SERVICE_ACCEPT_SHUTDOWN = 0x00000004
    SERVICE_CONTROL_STOP = 0x00000001
    SERVICE_CONTROL_SHUTDOWN = 0x00000005
    ERROR_CALL_NOT_IMPLEMENTED = 120
    ERROR_SERVICE_SPECIFIC_ERROR = 1066

    class _ServiceStatus(ctypes.Structure):
        _fields_ = [
            ("dwServiceType", wintypes.DWORD),
            ("dwCurrentState", wintypes.DWORD),
            ("dwControlsAccepted", wintypes.DWORD),
            ("dwWin32ExitCode", wintypes.DWORD),
            ("dwServiceSpecificExitCode", wintypes.DWORD),
            ("dwCheckPoint", wintypes.DWORD),
            ("dwWaitHint", wintypes.DWORD),
        ]

    SERVICE_STATUS_HANDLE = wintypes.HANDLE
    SERVICE_MAIN = ctypes.WINFUNCTYPE(
        None, wintypes.DWORD, ctypes.POINTER(wintypes.LPWSTR)
    )
    HANDLER_EX = ctypes.WINFUNCTYPE(
        wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.LPVOID
    )

    class _ServiceTableEntry(ctypes.Structure):
        _fields_ = [
            ("lpServiceName", wintypes.LPWSTR),
            ("lpServiceProc", SERVICE_MAIN),
        ]

    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    advapi32.RegisterServiceCtrlHandlerExW.argtypes = [
        wintypes.LPCWSTR,
        HANDLER_EX,
        wintypes.LPVOID,
    ]
    advapi32.RegisterServiceCtrlHandlerExW.restype = SERVICE_STATUS_HANDLE
    advapi32.SetServiceStatus.argtypes = [
        SERVICE_STATUS_HANDLE,
        ctypes.POINTER(_ServiceStatus),
    ]
    advapi32.SetServiceStatus.restype = wintypes.BOOL
    advapi32.StartServiceCtrlDispatcherW.argtypes = [
        ctypes.POINTER(_ServiceTableEntry)
    ]
    advapi32.StartServiceCtrlDispatcherW.restype = wintypes.BOOL

    stop_requested = threading.Event()
    status_handle: SERVICE_STATUS_HANDLE | None = None
    checkpoint = 0
    failure_reported = False

    def report_failure_before_stop(exc: BaseException) -> None:
        nonlocal failure_reported
        if failure_reporter is not None:
            failure_reporter(exc)
            failure_reported = True

    def report(update: ServiceStatusUpdate) -> None:
        nonlocal checkpoint
        state_map = {
            ServiceLifecycleState.START_PENDING: SERVICE_START_PENDING,
            ServiceLifecycleState.RUNNING: SERVICE_RUNNING,
            ServiceLifecycleState.STOP_PENDING: SERVICE_STOP_PENDING,
            ServiceLifecycleState.STOPPED: SERVICE_STOPPED,
            ServiceLifecycleState.FAILED: SERVICE_STOPPED,
        }
        current_state = state_map[update.state]
        if current_state in (SERVICE_START_PENDING, SERVICE_STOP_PENDING):
            checkpoint += 1
        else:
            checkpoint = 0
        native_status = _ServiceStatus(
            dwServiceType=SERVICE_WIN32_OWN_PROCESS,
            dwCurrentState=current_state,
            dwControlsAccepted=(
                SERVICE_ACCEPT_STOP | SERVICE_ACCEPT_SHUTDOWN
                if update.controls_accepted
                else 0
            ),
            dwWin32ExitCode=(
                ERROR_SERVICE_SPECIFIC_ERROR if update.exit_code else 0
            ),
            dwServiceSpecificExitCode=update.exit_code,
            dwCheckPoint=checkpoint,
            dwWaitHint=update.wait_hint_ms,
        )
        if status_handle is None or not advapi32.SetServiceStatus(
            status_handle, ctypes.byref(native_status)
        ):
            raise ctypes.WinError(ctypes.get_last_error())

    def handler(control, _event_type, _event_data, _context):
        if control in (SERVICE_CONTROL_STOP, SERVICE_CONTROL_SHUTDOWN):
            stop_requested.set()
            return 0
        return ERROR_CALL_NOT_IMPLEMENTED

    handler_callback = HANDLER_EX(handler)

    def service_main(_argc, _argv) -> None:
        nonlocal status_handle
        status_handle = advapi32.RegisterServiceCtrlHandlerExW(
            service_name, handler_callback, None
        )
        if not status_handle:
            return
        runtime = StorageHostServiceRuntime(
            application_factory=application_factory,
            report_status=report,
            stop_requested=stop_requested,
            failure_reporter=report_failure_before_stop,
            startup_timeout_sec=startup_timeout_sec,
            shutdown_timeout_sec=shutdown_timeout_sec,
        )
        try:
            asyncio.run(runtime.run())
        except BaseException as exc:
            # Runtime has already reported FAILED where possible. Do not allow
            # a Python exception to escape across the native service callback.
            if failure_reporter is not None and not failure_reported:
                try:
                    failure_reporter(exc)
                except BaseException:
                    # Diagnostics must never mask SCM lifecycle failure.
                    pass
            return

    service_main_callback = SERVICE_MAIN(service_main)
    service_name_buffer = ctypes.create_unicode_buffer(service_name)
    service_table = (_ServiceTableEntry * 2)()
    service_table[0] = _ServiceTableEntry(
        ctypes.cast(service_name_buffer, wintypes.LPWSTR),
        service_main_callback,
    )
    # The second entry remains all-zero as required by the SCM table contract.
    if not advapi32.StartServiceCtrlDispatcherW(service_table):
        raise ctypes.WinError(ctypes.get_last_error())
