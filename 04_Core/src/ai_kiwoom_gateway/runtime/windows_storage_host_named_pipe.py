"""Windows-local Named Pipe transport for Storage Host readiness IPC.

This module is deliberately separate from Runtime/Host composition. Import is
safe on every platform; native endpoint construction is Windows-only and
requires an explicit deployment SDDL. No default/broad ACL is synthesized.
"""
from __future__ import annotations

import asyncio
import ctypes
import os
import re
import secrets
from dataclasses import dataclass
from typing import Any, Mapping, Protocol

from ai_kiwoom_gateway.runtime.storage_host_readiness_protocol import (
    MAX_MESSAGE_BYTES,
    REQUEST_TYPES,
    RESPONSE_TYPES,
    ReadinessMessage,
    ReadinessProtocolError,
    decode_message,
    encode_message,
)
from ai_kiwoom_gateway.runtime.storage_host_supervisor import (
    HostReadiness,
    StorageSupervisorError,
)

_PIPE_PREFIX = r"\\.\pipe\AIKiwoom.StorageHost.v0_1."
_INSTANCE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
_PIPE_ACCESS_DUPLEX = 0x00000003
_FILE_FLAG_FIRST_PIPE_INSTANCE = 0x00080000
_PIPE_TYPE_BYTE = 0x00000000
_PIPE_READMODE_BYTE = 0x00000000
_PIPE_WAIT = 0x00000000
_PIPE_REJECT_REMOTE_CLIENTS = 0x00000008
_GENERIC_READ = 0x80000000
_GENERIC_WRITE = 0x40000000
_OPEN_EXISTING = 3
_ERROR_PIPE_BUSY = 231
_ERROR_MORE_DATA = 234
_ERROR_BROKEN_PIPE = 109
_ERROR_NO_DATA = 232
_ERROR_PIPE_NOT_CONNECTED = 233
_ERROR_SEM_TIMEOUT = 121
_ERROR_ACCESS_DENIED = 5


class NamedPipeError(StorageSupervisorError):
    """Raised for bounded local Named Pipe failures."""


class PipeConnection(Protocol):
    async def request(
        self, message: ReadinessMessage, *, timeout_sec: float,
        expected_types: frozenset[str] | None = None,
    ) -> ReadinessMessage: ...
    async def read_terminal(
        self, *, instance_id: str, message_id: str, timeout_sec: float
    ) -> ReadinessMessage: ...
    async def close(self) -> None: ...


class NativePipeServer:
    """Single-instance local pipe endpoint with explicit security descriptor.

    Constructor is inert. start() creates the endpoint. The SDDL is a required
    operator-provisioned deployment value; this class never invents a principal.
    """

    def __init__(
        self,
        *,
        instance_id: str,
        sddl: str,
        max_message_bytes: int = MAX_MESSAGE_BYTES,
    ) -> None:
        _validate_instance_id(instance_id)
        if os.name != "nt":
            raise NamedPipeError("Windows Named Pipe server requires Windows")
        if not isinstance(sddl, str) or not sddl.startswith("D:") or len(sddl) > 2048:
            raise ValueError("an explicit bounded DACL SDDL is required")
        if not isinstance(max_message_bytes, int) or max_message_bytes != MAX_MESSAGE_BYTES:
            raise ValueError("v0.1 pipe message size must be exactly 4 KiB")
        self.instance_id = instance_id
        self.pipe_name = _PIPE_PREFIX + instance_id
        self._sddl = sddl
        self._handle: int | None = None

    def start(self) -> None:
        if self._handle is not None:
            raise NamedPipeError("pipe server already started")
        self._handle = _create_pipe_server(self.pipe_name, self._sddl)

    def close(self) -> None:
        handle, self._handle = self._handle, None
        if handle is not None:
            _disconnect_and_close_pipe(handle)

    def create_listener(self) -> "NativePipeServerListener":
        if self._handle is None:
            raise NamedPipeError("NativePipeServer.start() must be called before create_listener()")
        return NativePipeServerListener(self)


class NativePipeServerConnection:
    """Native server-side connection using overlapped, cancellable Win32 I/O."""

    def __init__(self, handle: int, on_close=None) -> None:
        self._handle: int | None = handle
        self._closed = False
        self._on_close = on_close

    async def _io(self, operation, *args, timeout_sec: float):
        handle = self._require_handle()
        task = asyncio.create_task(asyncio.to_thread(operation, handle, *args))
        try:
            return await asyncio.wait_for(asyncio.shield(task), timeout=timeout_sec)
        except asyncio.TimeoutError:
            await _cancel_io_and_drain(handle, task)
            raise
        except asyncio.CancelledError:
            await _cancel_io_and_drain(handle, task)
            raise

    async def read_frame(self, *, timeout_sec: float) -> bytes:
        if timeout_sec <= 0:
            raise ValueError("timeout_sec must be positive")
        return await self._io(_read_frame_overlapped, timeout_sec=timeout_sec)

    async def write_frame(self, payload: bytes, *, timeout_sec: float) -> None:
        if len(payload) > MAX_MESSAGE_BYTES + 1:
            raise NamedPipeError("Named Pipe frame exceeds 4 KiB")
        await self._io(_write_all_overlapped, payload, timeout_sec=timeout_sec)

    async def client_pid(self) -> int:
        return await asyncio.to_thread(_get_pipe_client_pid, self._require_handle())

    async def close(self) -> None:
        handle, self._handle = self._handle, None
        self._closed = True
        if handle is not None:
            await asyncio.to_thread(_disconnect_and_close_pipe, handle)
            if self._on_close is not None:
                self._on_close(handle)

    def _require_handle(self) -> int:
        if self._handle is None or self._closed:
            raise NamedPipeError("Named Pipe server connection is closed")
        return self._handle


class NativePipeServerListener:
    """Recreating local listener; each accepted client gets a one-shot handle."""

    def __init__(self, server: NativePipeServer) -> None:
        if not isinstance(server, NativePipeServer):
            raise TypeError("server must be NativePipeServer")
        self._server = server
        self._closed = False
        self._active: set[int] = set()
        self._accept_lock = asyncio.Lock()
        self._accept_task: asyncio.Task | None = None

    async def accept(self, *, timeout_sec: float) -> NativePipeServerConnection:
        if timeout_sec <= 0:
            raise ValueError("timeout_sec must be positive")
        async with self._accept_lock:
            if self._closed:
                raise NamedPipeError("Named Pipe listener is closed")
            if self._server._handle is None:
                raise NamedPipeError("NativePipeServer.start() must be called before accept()")
            handle = self._server._handle
            task = asyncio.create_task(asyncio.to_thread(_connect_named_pipe_overlapped, handle))
            self._accept_task = task
            try:
                await asyncio.wait_for(asyncio.shield(task), timeout=timeout_sec)
            except asyncio.TimeoutError:
                await _cancel_io_and_drain(handle, task)
                raise
            except asyncio.CancelledError:
                await _cancel_io_and_drain(handle, task)
                raise
            finally:
                self._accept_task = None
            self._active.add(handle)
            self._server._handle = await asyncio.to_thread(
                _create_pipe_server, self._server.pipe_name, self._server._sddl
            )
            return NativePipeServerConnection(handle, on_close=self._forget)

    def _forget(self, handle: int) -> None:
        self._active.discard(handle)

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        pending, self._server._handle = self._server._handle, None
        if pending is not None and self._accept_task is not None and not self._accept_task.done():
            await _cancel_io_and_drain(pending, self._accept_task)
        handles = list(self._active)
        if pending is not None:
            handles.append(pending)
        await asyncio.gather(
            *(asyncio.to_thread(_disconnect_and_close_pipe, h) for h in handles),
            return_exceptions=False,
        )
        self._active.clear()

    async def serve(
        self,
        *,
        instance_id: str,
        expected_parent_pid: int,
        application: HostApplicationControl,
        io_timeout_sec: float = 1.0,
    ) -> "NamedPipeHostControlServer":
        server = NamedPipeHostControlServer(
            instance_id=instance_id,
            expected_parent_pid=expected_parent_pid,
            application=application,
            listener=self,
            io_timeout_sec=io_timeout_sec,
        )
        server.start()
        return server


class NativePipeConnection:
    """Synchronous Win32 pipe handle exposed through bounded asyncio calls."""

    def __init__(self, handle: int, *, instance_id: str, expected_server_pid: int):
        self._handle = handle
        self._instance_id = instance_id
        self._expected_server_pid = expected_server_pid
        self._message_counter = 0

    @classmethod
    async def connect(
        cls,
        *,
        instance_id: str,
        expected_server_pid: int,
        timeout_sec: float = 1.0,
    ) -> "NativePipeConnection":
        _validate_instance_id(instance_id)
        if os.name != "nt":
            raise NamedPipeError("Windows Named Pipe client requires Windows")
        if isinstance(expected_server_pid, bool) or expected_server_pid <= 0:
            raise ValueError("expected_server_pid must be positive")
        name = _PIPE_PREFIX + instance_id
        handle = await asyncio.wait_for(
            asyncio.to_thread(_connect_pipe, name, expected_server_pid),
            timeout=timeout_sec,
        )
        return cls(handle, instance_id=instance_id, expected_server_pid=expected_server_pid)

    async def request(
        self,
        message: ReadinessMessage,
        *,
        timeout_sec: float,
        expected_types: frozenset[str] | None = None,
    ) -> ReadinessMessage:
        if self._handle is None:
            raise NamedPipeError("pipe connection is closed")
        if message.instance_id != self._instance_id:
            raise NamedPipeError("message instance does not match connected pipe")
        allowed = expected_types or RESPONSE_TYPES
        raw = encode_message(message)
        response = await asyncio.wait_for(
            asyncio.to_thread(
                _write_then_read, self._handle, raw + b"\\n"
            ),
            timeout=timeout_sec,
        )
        decoded = decode_message(
            response,
            expected_instance_id=self._instance_id,
            expected_message_id=message.message_id,
            allowed_types=allowed,
        )
        return decoded

    async def read_terminal(
        self, *, instance_id: str, message_id: str, timeout_sec: float
    ) -> ReadinessMessage:
        if self._handle is None:
            raise NamedPipeError("pipe connection is closed")
        raw = await asyncio.wait_for(
            asyncio.to_thread(_read_frame, self._handle),
            timeout=timeout_sec,
        )
        return decode_message(
            raw,
            expected_instance_id=instance_id,
            expected_message_id=message_id,
            allowed_types=frozenset({"STOPPED", "FAILED", "ERROR"}),
        )

    async def close(self) -> None:
        handle, self._handle = self._handle, None
        if handle is not None:
            await asyncio.to_thread(_close_handle, handle)


class PipeConnector(Protocol):
    async def connect(
        self, *, instance_id: str, expected_server_pid: int, timeout_sec: float
    ) -> PipeConnection: ...


class PipeServerConnection(Protocol):
    async def read_frame(self, *, timeout_sec: float) -> bytes: ...
    async def write_frame(self, payload: bytes, *, timeout_sec: float) -> None: ...
    async def client_pid(self) -> int: ...
    async def close(self) -> None: ...


class PipeServerListener(Protocol):
    async def accept(self, *, timeout_sec: float) -> PipeServerConnection: ...
    async def close(self) -> None: ...


class HostApplicationControl(Protocol):
    @property
    def health_snapshot(self) -> Mapping[str, Any]: ...
    async def stop(self) -> None: ...


class NativePipeConnector:
    async def connect(
        self, *, instance_id: str, expected_server_pid: int, timeout_sec: float
    ) -> NativePipeConnection:
        return await NativePipeConnection.connect(
            instance_id=instance_id,
            expected_server_pid=expected_server_pid,
            timeout_sec=timeout_sec,
        )


@dataclass(frozen=True)
class PipeStatus:
    host_state: str
    readiness: str
    healthy: bool
    runners: Mapping[str, str]


class NamedPipeHostControlServer:
    """Serve one request/response channel for an existing Host application.

    The listener is injected so protocol/control behavior is testable without
    native process or Host activation. Parent peer PID must match the explicit
    PID derived by the authorized process composition; no PID discovery occurs.
    """

    def __init__(
        self,
        *,
        instance_id: str,
        expected_parent_pid: int,
        application: HostApplicationControl,
        listener: PipeServerListener,
        io_timeout_sec: float = 1.0,
    ) -> None:
        _validate_instance_id(instance_id)
        if isinstance(expected_parent_pid, bool) or expected_parent_pid <= 0:
            raise ValueError("expected_parent_pid must be positive")
        if io_timeout_sec <= 0:
            raise ValueError("io_timeout_sec must be positive")
        self._instance_id = instance_id
        self._expected_parent_pid = expected_parent_pid
        self._application = application
        self._listener = listener
        self._io_timeout_sec = io_timeout_sec
        self._stopping = asyncio.Event()
        self._closed = asyncio.Event()
        self._server_task: asyncio.Task[None] | None = None
        self._failure_code: str | None = None

    def start(self) -> None:
        if self._server_task is not None:
            raise NamedPipeError("Host control server already started")
        self._server_task = asyncio.create_task(
            self._serve(), name="storage-host-named-pipe-server"
        )

    @property
    def closed(self) -> bool:
        return self._closed.is_set()

    @property
    def failure_code(self) -> str | None:
        return self._failure_code

    async def wait_closed(self, timeout_sec: float) -> None:
        await asyncio.wait_for(self._closed.wait(), timeout=timeout_sec)

    async def aclose(self) -> None:
        self._stopping.set()
        await self._listener.close()
        if self._server_task is not None:
            try:
                await asyncio.wait_for(self._server_task, timeout=self._io_timeout_sec)
            except asyncio.TimeoutError:
                self._server_task.cancel()
                await asyncio.gather(self._server_task, return_exceptions=True)
            self._server_task = None
        self._closed.set()

    async def _serve(self) -> None:
        try:
            while not self._stopping.is_set():
                connection = await self._listener.accept(
                    timeout_sec=self._io_timeout_sec
                )
                try:
                    await self._serve_connection(connection)
                except asyncio.CancelledError:
                    raise
                except BaseException:
                    # A malformed/unauthorized client is disconnected. It does
                    # not affect Host lifecycle or authorize another process.
                    continue
                finally:
                    await connection.close()
        except asyncio.CancelledError:
            raise
        except BaseException:
            self._failure_code = "PIPE_SERVER_FAILED"
            raise
        finally:
            self._closed.set()

    async def _serve_connection(self, connection: PipeServerConnection) -> None:
        peer_pid = await connection.client_pid()
        if peer_pid != self._expected_parent_pid:
            raise NamedPipeError("Named Pipe client PID does not match expected parent")

        while not self._stopping.is_set():
            raw = await connection.read_frame(timeout_sec=self._io_timeout_sec)
            request = decode_message(
                raw,
                expected_instance_id=self._instance_id,
                allowed_types=REQUEST_TYPES,
            )
            if request.type == "STOP":
                accepted = self._response(
                    request, "STOP_ACCEPTED", {"host_state": "STOPPING"}
                )
                await connection.write_frame(
                    encode_message(accepted) + b"\\n",
                    timeout_sec=self._io_timeout_sec,
                )
                await self._application.stop()
                stopped = self._response(
                    request, "STOPPED", {"host_state": "CLOSED"}
                )
                await connection.write_frame(
                    encode_message(stopped) + b"\\n",
                    timeout_sec=self._io_timeout_sec,
                )
                self._stopping.set()
                await self._listener.close()
                return

            response = await self._dispatch(request)
            await connection.write_frame(
                encode_message(response) + b"\\n",
                timeout_sec=self._io_timeout_sec,
            )

    async def _dispatch(self, request: ReadinessMessage) -> ReadinessMessage:
        if request.type == "PING":
            snapshot = dict(self._application.health_snapshot)
            state = _map_host_state(snapshot)
            return self._response(
                request, "PONG",
                {"host_state": state, "readiness": str(snapshot.get("readiness", "NOT_READY"))},
            )
        if request.type == "GET_STATUS":
            snapshot = dict(self._application.health_snapshot)
            return self._response(request, "STATUS", _sanitize_status(snapshot))
        return self._response(
            request, "ERROR", {"code": "UNKNOWN_REQUEST", "retryable": False}
        )

    def _response(self, request, message_type, payload):
        return ReadinessMessage(
            protocol_version=1,
            instance_id=self._instance_id,
            message_id=request.message_id,
            type=message_type,
            payload=payload,
        )


def _map_host_state(snapshot: Mapping[str, Any]) -> str:
    state = str(snapshot.get("host_state", "NOT_READY"))
    if state in {"NEW", "NOT_READY"}:
        return "NOT_READY"
    if state in {"STARTING", "RUNNERS_STARTING"}:
        return "STARTING"
    if state in {"RUNNING", "READY"}:
        return "READY" if snapshot.get("healthy") is True else "STARTING"
    if state == "FAILED":
        return "FAILED"
    if state in {"STOPPING", "CLOSING"}:
        return "STOPPING"
    if state == "CLOSED":
        return "CLOSED"
    return "NOT_READY"


def _sanitize_status(snapshot: Mapping[str, Any]) -> dict[str, Any]:
    state = _map_host_state(snapshot)
    readiness = str(snapshot.get("readiness", state))
    if readiness not in {"NOT_READY", "STARTING", "READY", "FAILED", "STOPPING", "CLOSED"}:
        readiness = "NOT_READY"
    raw_runners = snapshot.get("runners", {})
    runners = {}
    if isinstance(raw_runners, Mapping):
        for name, runner_state in list(raw_runners.items())[:32]:
            if not isinstance(name, str) or not name or len(name) > 64:
                continue
            if runner_state not in {"STARTING", "RUNNING", "FAILED", "DONE", "CANCELLED"}:
                runner_state = "FAILED"
            runners[name] = runner_state
    return {
        "host_state": state,
        "readiness": readiness,
        "healthy": snapshot.get("healthy") is True and state == "READY" and readiness == "READY",
        "runners": runners,
    }


class NamedPipeHostReadiness(HostReadiness):
    """Supervisor HostReadiness implementation using an injected Pipe connector."""

    def __init__(
        self,
        *,
        instance_id: str,
        expected_server_pid: int,
        connector: PipeConnector,
        io_timeout_sec: float = 1.0,
    ) -> None:
        _validate_instance_id(instance_id)
        if isinstance(expected_server_pid, bool) or expected_server_pid <= 0:
            raise ValueError("expected_server_pid must be positive")
        if io_timeout_sec <= 0:
            raise ValueError("io_timeout_sec must be positive")
        self._instance_id = instance_id
        self._expected_server_pid = expected_server_pid
        self._connector = connector
        self._io_timeout_sec = io_timeout_sec
        self._connection: PipeConnection | None = None
        self._counter = 0
        self._last_status: PipeStatus | None = None
        self._failure: str | None = None

    def _next_message(self, message_type: str, payload: Mapping[str, Any] | None = None):
        self._counter += 1
        return ReadinessMessage(
            protocol_version=1,
            instance_id=self._instance_id,
            message_id=f"parent-{self._counter}",
            type=message_type,
            payload={} if payload is None else payload,
        )

    async def _ensure_connection(self) -> PipeConnection:
        if self._connection is None:
            self._connection = await self._connector.connect(
                instance_id=self._instance_id,
                expected_server_pid=self._expected_server_pid,
                timeout_sec=self._io_timeout_sec,
            )
        return self._connection

    async def _exchange(self, message_type: str, payload=None, *, expected_types=None):
        connection = await self._ensure_connection()
        request = self._next_message(message_type, payload)
        return await connection.request(
            request,
            timeout_sec=self._io_timeout_sec,
            expected_types=expected_types,
        )

    async def _read_status(self) -> PipeStatus:
        response = await self._exchange(
            "GET_STATUS", expected_types=frozenset({"STATUS", "FAILED", "ERROR"})
        )
        if response.type == "FAILED":
            self._failure = str(response.payload.get("error_code", "CHILD_FAILED"))
            raise NamedPipeError("child Host reported FAILED")
        if response.type == "ERROR":
            self._failure = str(response.payload.get("code", "IPC_ERROR"))
            raise NamedPipeError("child Host rejected status request")
        payload = response.payload
        status = PipeStatus(
            host_state=str(payload["host_state"]),
            readiness=str(payload["readiness"]),
            healthy=bool(payload["healthy"]),
            runners=dict(payload["runners"]),
        )
        self._last_status = status
        return status

    async def wait_ready(self, timeout_sec: float) -> None:
        deadline = asyncio.get_running_loop().time() + timeout_sec
        last_error: BaseException | None = None
        while True:
            remaining = deadline - asyncio.get_running_loop().time()
            if remaining <= 0:
                raise TimeoutError("Named Pipe Host readiness deadline expired") from last_error
            try:
                status = await asyncio.wait_for(
                    self._read_status(), timeout=min(self._io_timeout_sec, remaining)
                )
                if (
                    status.host_state in {"RUNNING", "READY"}
                    and status.readiness == "READY"
                    and status.healthy
                    and all(state == "RUNNING" for state in status.runners.values())
                ):
                    return
                if status.host_state == "FAILED" or status.readiness == "FAILED":
                    raise NamedPipeError("child Host readiness is FAILED")
            except asyncio.CancelledError:
                raise
            except NamedPipeError:
                raise
            except (TimeoutError, OSError) as exc:
                last_error = exc
            except Exception as exc:
                last_error = exc
            await asyncio.sleep(min(0.05, max(0.0, deadline - asyncio.get_running_loop().time())))

    async def wait_failed(self, timeout_sec: float) -> bool:
        deadline = asyncio.get_running_loop().time() + timeout_sec
        while asyncio.get_running_loop().time() < deadline:
            try:
                status = await asyncio.wait_for(
                    self._read_status(), timeout=self._io_timeout_sec
                )
                if status.host_state == "FAILED" or status.readiness == "FAILED":
                    self._failure = "CHILD_FAILED"
                    return True
            except asyncio.CancelledError:
                raise
            except Exception:
                self._failure = "IPC_UNAVAILABLE"
                return True
            await asyncio.sleep(min(0.1, max(0.0, deadline - asyncio.get_running_loop().time())))
        return False

    async def stop(self) -> None:
        connection = self._connection
        if connection is None:
            # No channel means no graceful child-stop proof. Force policy stays
            # with StorageHostSupervisor and the exact retained process handle.
            raise NamedPipeError("cannot request graceful stop without a pipe connection")
        request = self._next_message("STOP", {"reason": "supervisor shutdown"})
        accepted = await connection.request(
            request,
            timeout_sec=self._io_timeout_sec,
            expected_types=frozenset({"STOP_ACCEPTED", "ERROR"}),
        )
        if accepted.type == "ERROR":
            raise NamedPipeError("child Host rejected STOP")
        # The same request may yield STOP_ACCEPTED followed by STOPPED. The
        # server flushes each frame separately; STOPPED is not an OS exit proof.
        stopped = await connection.read_terminal(
            instance_id=self._instance_id,
            message_id=request.message_id,
            timeout_sec=self._io_timeout_sec,
        )
        if stopped.type != "STOPPED" or stopped.payload.get("host_state") != "CLOSED":
            raise NamedPipeError("Host did not confirm STOPPED/CLOSED after STOP")
        await connection.close()
        self._connection = None


def _validate_instance_id(instance_id: str) -> None:
    if not isinstance(instance_id, str) or not _INSTANCE_RE.fullmatch(instance_id):
        raise ValueError("instance_id contains unsupported characters")


def _windows_dll():
    if os.name != "nt":
        raise NamedPipeError("Windows Named Pipe API requires Windows")
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    return kernel32, advapi32


def _create_pipe_server(name: str, sddl: str) -> int:
    kernel32, advapi32 = _windows_dll()
    from ctypes import wintypes

    class SECURITY_ATTRIBUTES(ctypes.Structure):
        _fields_ = [
            ("nLength", wintypes.DWORD),
            ("lpSecurityDescriptor", ctypes.c_void_p),
            ("bInheritHandle", wintypes.BOOL),
        ]

    descriptor = ctypes.c_void_p()
    advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p),
        ctypes.POINTER(wintypes.DWORD),
    ]
    advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW.restype = wintypes.BOOL
    if not advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW(
        sddl, 1, ctypes.byref(descriptor), None
    ):
        raise ctypes.WinError(ctypes.get_last_error())
    attrs = SECURITY_ATTRIBUTES(ctypes.sizeof(SECURITY_ATTRIBUTES), descriptor, False)
    kernel32.CreateNamedPipeW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
        wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
        ctypes.POINTER(SECURITY_ATTRIBUTES),
    ]
    kernel32.CreateNamedPipeW.restype = ctypes.c_void_p
    try:
        handle = kernel32.CreateNamedPipeW(
            name,
            _PIPE_ACCESS_DUPLEX | _FILE_FLAG_FIRST_PIPE_INSTANCE,
            _PIPE_TYPE_BYTE | _PIPE_READMODE_BYTE | _PIPE_WAIT | _PIPE_REJECT_REMOTE_CLIENTS,
            1,
            MAX_MESSAGE_BYTES,
            MAX_MESSAGE_BYTES,
            1000,
            ctypes.byref(attrs),
        )
        value = ctypes.cast(handle, ctypes.c_void_p).value
        if value in (None, _INVALID_HANDLE_VALUE):
            raise ctypes.WinError(ctypes.get_last_error())
        return int(value)
    finally:
        kernel32.LocalFree.argtypes = [ctypes.c_void_p]
        kernel32.LocalFree.restype = ctypes.c_void_p
        kernel32.LocalFree(descriptor)


def _new_overlapped():
    from ctypes import wintypes

    class OVERLAPPED(ctypes.Structure):
        _fields_ = [
            ("Internal", ctypes.c_size_t),
            ("InternalHigh", ctypes.c_size_t),
            ("Offset", wintypes.DWORD),
            ("OffsetHigh", wintypes.DWORD),
            ("hEvent", wintypes.HANDLE),
        ]

    kernel32, _ = _windows_dll()
    kernel32.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
    kernel32.CreateEventW.restype = wintypes.HANDLE
    event = kernel32.CreateEventW(None, True, False, None)
    if not event:
        raise ctypes.WinError(ctypes.get_last_error())
    ov = OVERLAPPED()
    ov.hEvent = event
    return kernel32, ov, event


def _wait_overlapped(handle: int, overlapped, event, timeout_ms: int = 0xFFFFFFFF) -> int:
    from ctypes import wintypes
    kernel32, _ = _windows_dll()
    wait = kernel32.WaitForSingleObject
    wait.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    wait.restype = wintypes.DWORD
    result = wait(event, timeout_ms)
    if result == 0x00000102:
        raise TimeoutError("overlapped Named Pipe I/O timed out")
    if result != 0:
        raise ctypes.WinError(ctypes.get_last_error())
    transferred = wintypes.DWORD()
    kernel32.GetOverlappedResult.argtypes = [
        wintypes.HANDLE, ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD), wintypes.BOOL
    ]
    kernel32.GetOverlappedResult.restype = wintypes.BOOL
    if not kernel32.GetOverlappedResult(handle, ctypes.byref(overlapped), ctypes.byref(transferred), False):
        code = ctypes.get_last_error()
        if code not in (_ERROR_MORE_DATA,):
            raise ctypes.WinError(code)
    return int(transferred.value)


def _connect_named_pipe_overlapped(handle: int) -> None:
    from ctypes import wintypes
    kernel32, ov, event = _new_overlapped()
    kernel32.ConnectNamedPipe.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    kernel32.ConnectNamedPipe.restype = wintypes.BOOL
    connected = False
    try:
        ok = kernel32.ConnectNamedPipe(wintypes.HANDLE(handle), ctypes.byref(ov))
        if ok:
            connected = True
            return
        code = ctypes.get_last_error()
        if code == 535:  # ERROR_PIPE_CONNECTED: client connected before accept
            connected = True
            return
        if code != 997:  # ERROR_IO_PENDING
            raise ctypes.WinError(code)
        _wait_overlapped(handle, ov, event)
        connected = True
    finally:
        kernel32.CloseHandle(event)
        if not connected:
            kernel32.DisconnectNamedPipe.argtypes = [wintypes.HANDLE]
            kernel32.DisconnectNamedPipe.restype = wintypes.BOOL
            kernel32.DisconnectNamedPipe(wintypes.HANDLE(handle))


def _read_once_overlapped(handle: int, size: int) -> bytes:
    from ctypes import wintypes
    kernel32, ov, event = _new_overlapped()
    buffer = ctypes.create_string_buffer(size)
    kernel32.ReadFile.argtypes = [
        wintypes.HANDLE, wintypes.LPVOID, wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p,
    ]
    kernel32.ReadFile.restype = wintypes.BOOL
    transferred = wintypes.DWORD()
    try:
        ok = kernel32.ReadFile(
            wintypes.HANDLE(handle), buffer, size, ctypes.byref(transferred), ctypes.byref(ov)
        )
        if not ok:
            code = ctypes.get_last_error()
            if code == _ERROR_MORE_DATA:
                return buffer.raw[:transferred.value]
            if code != 997:
                raise ctypes.WinError(code)
            transferred.value = _wait_overlapped(handle, ov, event)
        return buffer.raw[:transferred.value]
    finally:
        kernel32.CloseHandle(event)


def _write_all_overlapped(handle: int, payload: bytes) -> None:
    from ctypes import wintypes
    kernel32, ov, event = _new_overlapped()
    buffer = ctypes.create_string_buffer(payload)
    kernel32.WriteFile.argtypes = [
        wintypes.HANDLE, wintypes.LPCVOID, wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p,
    ]
    kernel32.WriteFile.restype = wintypes.BOOL
    transferred = wintypes.DWORD()
    try:
        ok = kernel32.WriteFile(
            wintypes.HANDLE(handle), buffer, len(payload),
            ctypes.byref(transferred), ctypes.byref(ov),
        )
        if not ok:
            code = ctypes.get_last_error()
            if code != 997:
                raise ctypes.WinError(code)
            transferred.value = _wait_overlapped(handle, ov, event)
        if transferred.value != len(payload):
            raise NamedPipeError("short overlapped Named Pipe write")
    finally:
        kernel32.CloseHandle(event)


def _read_frame_overlapped(handle: int) -> bytes:
    chunks = bytearray()
    while len(chunks) <= MAX_MESSAGE_BYTES:
        part = _read_once_overlapped(handle, min(1024, MAX_MESSAGE_BYTES + 1 - len(chunks)))
        if not part:
            break
        chunks.extend(part)
        if b"\n" in chunks:
            frame, _, _ = chunks.partition(b"\n")
            if len(frame) > MAX_MESSAGE_BYTES:
                raise NamedPipeError("Named Pipe request exceeds 4 KiB")
            return bytes(frame)
    raise NamedPipeError("Named Pipe request was incomplete or oversized")


async def _cancel_io_and_drain(handle: int, task: asyncio.Task) -> None:
    from ctypes import wintypes
    kernel32, _ = _windows_dll()
    def cancel():
        kernel32.CancelIoEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
        kernel32.CancelIoEx.restype = wintypes.BOOL
        if not kernel32.CancelIoEx(wintypes.HANDLE(handle), None):
            code = ctypes.get_last_error()
            # ERROR_NOT_FOUND means the I/O already completed.
            if code != 1168:
                raise ctypes.WinError(code)
    await asyncio.to_thread(cancel)
    # Do not release/reuse the handle until its owning worker has drained.
    await asyncio.gather(task, return_exceptions=True)


def _get_pipe_client_pid(handle: int) -> int:
    from ctypes import wintypes
    kernel32, _ = _windows_dll()
    fn = kernel32.GetNamedPipeClientProcessId
    fn.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.ULONG)]
    fn.restype = wintypes.BOOL
    pid = wintypes.ULONG()
    if not fn(wintypes.HANDLE(handle), ctypes.byref(pid)):
        raise ctypes.WinError(ctypes.get_last_error())
    return int(pid.value)


def _disconnect_and_close_pipe(handle: int) -> None:
    from ctypes import wintypes
    kernel32, _ = _windows_dll()
    kernel32.DisconnectNamedPipe.argtypes = [wintypes.HANDLE]
    kernel32.DisconnectNamedPipe.restype = wintypes.BOOL
    kernel32.DisconnectNamedPipe(wintypes.HANDLE(handle))
    _close_handle(handle)


def _connect_pipe(name: str, expected_server_pid: int) -> int:
    kernel32, _ = _windows_dll()
    from ctypes import wintypes

    kernel32.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
        ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
    ]
    kernel32.CreateFileW.restype = ctypes.c_void_p
    handle = kernel32.CreateFileW(
        name, _GENERIC_READ | _GENERIC_WRITE, 0, None,
        _OPEN_EXISTING, 0, None,
    )
    value = ctypes.cast(handle, ctypes.c_void_p).value
    if value in (None, _INVALID_HANDLE_VALUE):
        code = ctypes.get_last_error()
        if code == _ERROR_PIPE_BUSY:
            raise NamedPipeError("Named Pipe is busy")
        if code == _ERROR_ACCESS_DENIED:
            raise NamedPipeError("Named Pipe access denied")
        raise ctypes.WinError(code)
    peer_pid = _get_pipe_server_pid(kernel32, value)
    if peer_pid != expected_server_pid:
        kernel32.CloseHandle(wintypes.HANDLE(value))
        raise NamedPipeError("Named Pipe server PID does not match retained child identity")
    return int(value)


def _get_pipe_server_pid(kernel32, handle: int) -> int:
    from ctypes import wintypes

    kernel32.GetNamedPipeServerProcessId.argtypes = [
        wintypes.HANDLE, ctypes.POINTER(wintypes.ULONG)
    ]
    kernel32.GetNamedPipeServerProcessId.restype = wintypes.BOOL
    pid = wintypes.ULONG()
    if not kernel32.GetNamedPipeServerProcessId(wintypes.HANDLE(handle), ctypes.byref(pid)):
        raise ctypes.WinError(ctypes.get_last_error())
    return int(pid.value)


def _write_then_read(handle: int, payload: bytes) -> bytes:
    kernel32, _ = _windows_dll()
    from ctypes import wintypes

    def write_all(data: bytes) -> None:
        kernel32.WriteFile.argtypes = [
            wintypes.HANDLE, wintypes.LPCVOID, wintypes.DWORD,
            ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p,
        ]
        kernel32.WriteFile.restype = wintypes.BOOL
        buffer = ctypes.create_string_buffer(data)
        written = wintypes.DWORD()
        if not kernel32.WriteFile(
            wintypes.HANDLE(handle), buffer, len(data), ctypes.byref(written), None
        ):
            raise ctypes.WinError(ctypes.get_last_error())
        if written.value != len(data):
            raise NamedPipeError("short Named Pipe write")

    def read_once(size: int) -> bytes:
        kernel32.ReadFile.argtypes = [
            wintypes.HANDLE, wintypes.LPVOID, wintypes.DWORD,
            ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p,
        ]
        kernel32.ReadFile.restype = wintypes.BOOL
        buffer = ctypes.create_string_buffer(size)
        read = wintypes.DWORD()
        ok = kernel32.ReadFile(
            wintypes.HANDLE(handle), buffer, size, ctypes.byref(read), None
        )
        if not ok:
            code = ctypes.get_last_error()
            if code not in (_ERROR_MORE_DATA,):
                raise ctypes.WinError(code)
        return buffer.raw[:read.value]

    write_all(payload)
    return _read_frame(handle)


def _read_frame(handle: int) -> bytes:
    kernel32, _ = _windows_dll()
    from ctypes import wintypes

    def read_once(size: int) -> bytes:
        kernel32.ReadFile.argtypes = [
            wintypes.HANDLE, wintypes.LPVOID, wintypes.DWORD,
            ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p,
        ]
        kernel32.ReadFile.restype = wintypes.BOOL
        buffer = ctypes.create_string_buffer(size)
        read = wintypes.DWORD()
        ok = kernel32.ReadFile(
            wintypes.HANDLE(handle), buffer, size, ctypes.byref(read), None
        )
        if not ok:
            code = ctypes.get_last_error()
            if code not in (_ERROR_MORE_DATA,):
                raise ctypes.WinError(code)
        return buffer.raw[:read.value]

    chunks = bytearray()
    while len(chunks) <= MAX_MESSAGE_BYTES:
        part = read_once(min(1024, MAX_MESSAGE_BYTES + 1 - len(chunks)))
        if not part:
            break
        chunks.extend(part)
        # Byte-mode pipe has no message boundary. The endpoint uses one JSON
        # frame per request/response; newline is the frame terminator.
        if b"\n" in chunks:
            frame, _, _ = chunks.partition(b"\n")
            if len(frame) > MAX_MESSAGE_BYTES:
                raise NamedPipeError("Named Pipe response exceeds 4 KiB")
            return bytes(frame)
    raise NamedPipeError("Named Pipe response was incomplete or oversized")


def _close_handle(handle: int) -> None:
    kernel32, _ = _windows_dll()
    from ctypes import wintypes

    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    if not kernel32.CloseHandle(wintypes.HANDLE(handle)):
        raise ctypes.WinError(ctypes.get_last_error())
