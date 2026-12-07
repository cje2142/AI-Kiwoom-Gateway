"""Concrete Windows process and owner-record adapters for the Storage Host supervisor.

The adapters are inert at construction. Win32 calls and file access occur only
from explicit methods. This module does not compose or launch Gateway services.
"""
from __future__ import annotations

import asyncio
import ctypes
import hashlib
import json
import os
import subprocess
import time
from ctypes import wintypes
from pathlib import Path
from typing import Sequence

from ai_kiwoom_gateway.runtime.storage_host_supervisor import (
    OwnerRecordStore,
    ProcessIdentity,
    ProcessOwnerRecord,
    ProcessBackend,
    StorageSupervisorError,
)

if os.name == "nt":
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
else:
    _kernel32 = None

_PROCESS_TERMINATE = 0x0001
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_SYNCHRONIZE = 0x00100000
_WAIT_OBJECT_0 = 0x00000000
_WAIT_TIMEOUT = 0x00000102
_INFINITE = 0xFFFFFFFF
_STILL_ACTIVE = 259
_CREATE_NEW = 1
_OPEN_EXISTING = 3
_OPEN_ALWAYS = 4
_GENERIC_READ = 0x80000000
_GENERIC_WRITE = 0x40000000
_FILE_SHARE_READ = 0x00000001
_FILE_SHARE_WRITE = 0x00000002
_FILE_SHARE_DELETE = 0x00000004
_FILE_ATTRIBUTE_NORMAL = 0x00000080
_FILE_FLAG_WRITE_THROUGH = 0x80000000
_FILE_ATTRIBUTE_REPARSE_POINT = 0x00000400
_FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
_INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
_MOVEFILE_REPLACE_EXISTING = 0x1
_MOVEFILE_WRITE_THROUGH = 0x8
_LOCKFILE_EXCLUSIVE_LOCK = 0x2
_LOCKFILE_FAIL_IMMEDIATELY = 0x1
_ERROR_FILE_EXISTS = 80
_ERROR_ALREADY_EXISTS = 183


class WindowsAdapterUnavailable(StorageSupervisorError):
    pass


def _require_windows() -> None:
    if os.name != "nt" or _kernel32 is None:
        raise WindowsAdapterUnavailable("concrete Storage Host adapters require Windows")


def _win_error(operation: str) -> OSError:
    code = ctypes.get_last_error()
    return ctypes.WinError(code, operation)


def _configure_api() -> None:
    _require_windows()
    assert _kernel32 is not None
    _kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _kernel32.OpenProcess.restype = wintypes.HANDLE
    _kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    _kernel32.CloseHandle.restype = wintypes.BOOL
    _kernel32.GetProcessTimes.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
    ]
    _kernel32.GetProcessTimes.restype = wintypes.BOOL
    _kernel32.GetFileAttributesW.argtypes = [wintypes.LPCWSTR]
    _kernel32.GetFileAttributesW.restype = wintypes.DWORD

    class _BY_HANDLE_FILE_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("dwFileAttributes", wintypes.DWORD),
            ("ftCreationTime", wintypes.FILETIME),
            ("ftLastAccessTime", wintypes.FILETIME),
            ("ftLastWriteTime", wintypes.FILETIME),
            ("dwVolumeSerialNumber", wintypes.DWORD),
            ("nFileSizeHigh", wintypes.DWORD),
            ("nFileSizeLow", wintypes.DWORD),
            ("nNumberOfLinks", wintypes.DWORD),
            ("nFileIndexHigh", wintypes.DWORD),
            ("nFileIndexLow", wintypes.DWORD),
        ]
    _kernel32.GetFileInformationByHandle.argtypes = [
        ctypes.c_void_p, ctypes.POINTER(_BY_HANDLE_FILE_INFORMATION)
    ]
    _kernel32.GetFileInformationByHandle.restype = wintypes.BOOL
    _kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)
    ]
    _kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    _kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    _kernel32.WaitForSingleObject.restype = wintypes.DWORD
    _kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    _kernel32.GetExitCodeProcess.restype = wintypes.BOOL
    _kernel32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
    _kernel32.TerminateProcess.restype = wintypes.BOOL
    _kernel32.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
    ]
    # Explicit pointer-sized return types avoid ctypes default c_int
    # truncation and make INVALID_HANDLE_VALUE comparisons deterministic.
    _kernel32.CreateFileW.restype = ctypes.c_void_p
    _kernel32.LockFileEx.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
        wintypes.DWORD, ctypes.c_void_p,
    ]
    _kernel32.LockFileEx.restype = wintypes.BOOL
    _kernel32.UnlockFileEx.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
    ]
    _kernel32.UnlockFileEx.restype = wintypes.BOOL
    _kernel32.WriteFile.argtypes = [
        wintypes.HANDLE, wintypes.LPCVOID, wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID,
    ]
    _kernel32.WriteFile.restype = wintypes.BOOL
    _kernel32.ReadFile.argtypes = [
        wintypes.HANDLE, wintypes.LPVOID, wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID,
    ]
    _kernel32.ReadFile.restype = wintypes.BOOL
    _kernel32.FlushFileBuffers.argtypes = [wintypes.HANDLE]
    _kernel32.FlushFileBuffers.restype = wintypes.BOOL
    _kernel32.SetFilePointerEx.argtypes = [
        wintypes.HANDLE, ctypes.c_longlong, ctypes.POINTER(ctypes.c_longlong), wintypes.DWORD,
    ]
    _kernel32.SetFilePointerEx.restype = wintypes.BOOL
    _kernel32.SetEndOfFile.argtypes = [wintypes.HANDLE]
    _kernel32.SetEndOfFile.restype = wintypes.BOOL
    _kernel32.MoveFileExW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD]
    _kernel32.MoveFileExW.restype = wintypes.BOOL


def _normalize_handle_value(handle: int | ctypes.c_void_p | None) -> int | None:
    """Normalize ctypes handle returns to an unsigned pointer-sized integer.

    ctypes may expose an all-bits-set HANDLE sentinel as signed -1 on some
    Windows/Python combinations. Convert through c_void_p before comparing
    with INVALID_HANDLE_VALUE so failure detection is architecture-safe.
    """
    value = handle.value if isinstance(handle, ctypes.c_void_p) else handle
    if value is None:
        return None
    return ctypes.c_void_p(int(value)).value


def _close_handle(handle: int | ctypes.c_void_p | None) -> None:
    value = _normalize_handle_value(handle)
    if value and value != _INVALID_HANDLE_VALUE:
        assert _kernel32 is not None
        _kernel32.CloseHandle(ctypes.c_void_p(int(value)))


def _filetime_to_ns(value: wintypes.FILETIME) -> int:
    ticks = (int(value.dwHighDateTime) << 32) | int(value.dwLowDateTime)
    # FILETIME epochs differ from Unix, but only equality/ordering matter.
    return ticks * 100


def _command_fingerprint(argv: Sequence[str], cwd: str) -> str:
    payload = json.dumps(
        {"argv": list(argv), "cwd": cwd},
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


"""Concrete Windows process and owner-record adapters for the Storage Host supervisor.

The adapters are inert at construction. Win32 calls and file access occur only
from explicit methods. This module does not compose or launch Gateway services.
"""
from __future__ import annotations

import asyncio
import ctypes
import hashlib
import json
import os
import subprocess
import time
from ctypes import wintypes
from pathlib import Path
from typing import Sequence

from ai_kiwoom_gateway.runtime.storage_host_supervisor import (
    OwnerRecordStore,
    ProcessIdentity,
    ProcessOwnerRecord,
    ProcessBackend,
    StorageSupervisorError,
)

if os.name == "nt":
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
else:
    _kernel32 = None

_PROCESS_TERMINATE = 0x0001
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_SYNCHRONIZE = 0x00100000
_WAIT_OBJECT_0 = 0x00000000
_WAIT_TIMEOUT = 0x00000102
_INFINITE = 0xFFFFFFFF
_STILL_ACTIVE = 259
_CREATE_NEW = 1
_OPEN_EXISTING = 3
_OPEN_ALWAYS = 4
_GENERIC_READ = 0x80000000
_GENERIC_WRITE = 0x40000000
_FILE_SHARE_READ = 0x00000001
_FILE_SHARE_WRITE = 0x00000002
_FILE_SHARE_DELETE = 0x00000004
_FILE_ATTRIBUTE_NORMAL = 0x00000080
_FILE_FLAG_WRITE_THROUGH = 0x80000000
_FILE_ATTRIBUTE_REPARSE_POINT = 0x00000400
_FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
_INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
_MOVEFILE_REPLACE_EXISTING = 0x1
_MOVEFILE_WRITE_THROUGH = 0x8
_LOCKFILE_EXCLUSIVE_LOCK = 0x2
_LOCKFILE_FAIL_IMMEDIATELY = 0x1
_ERROR_FILE_EXISTS = 80
_ERROR_ALREADY_EXISTS = 183


class WindowsAdapterUnavailable(StorageSupervisorError):
    pass


def _require_windows() -> None:
    if os.name != "nt" or _kernel32 is None:
        raise WindowsAdapterUnavailable("concrete Storage Host adapters require Windows")


def _win_error(operation: str) -> OSError:
    code = ctypes.get_last_error()
    return ctypes.WinError(code, operation)


def _configure_api() -> None:
    _require_windows()
    assert _kernel32 is not None
    _kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _kernel32.OpenProcess.restype = wintypes.HANDLE
    _kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    _kernel32.CloseHandle.restype = wintypes.BOOL
    _kernel32.GetProcessTimes.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
    ]
    _kernel32.GetProcessTimes.restype = wintypes.BOOL
    _kernel32.GetFileAttributesW.argtypes = [wintypes.LPCWSTR]
    _kernel32.GetFileAttributesW.restype = wintypes.DWORD

    class _BY_HANDLE_FILE_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("dwFileAttributes", wintypes.DWORD),
            ("ftCreationTime", wintypes.FILETIME),
            ("ftLastAccessTime", wintypes.FILETIME),
            ("ftLastWriteTime", wintypes.FILETIME),
            ("dwVolumeSerialNumber", wintypes.DWORD),
            ("nFileSizeHigh", wintypes.DWORD),
            ("nFileSizeLow", wintypes.DWORD),
            ("nNumberOfLinks", wintypes.DWORD),
            ("nFileIndexHigh", wintypes.DWORD),
            ("nFileIndexLow", wintypes.DWORD),
        ]
    _kernel32.GetFileInformationByHandle.argtypes = [
        ctypes.c_void_p, ctypes.POINTER(_BY_HANDLE_FILE_INFORMATION)
    ]
    _kernel32.GetFileInformationByHandle.restype = wintypes.BOOL
    _kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)
    ]
    _kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    _kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    _kernel32.WaitForSingleObject.restype = wintypes.DWORD
    _kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    _kernel32.GetExitCodeProcess.restype = wintypes.BOOL
    _kernel32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
    _kernel32.TerminateProcess.restype = wintypes.BOOL
    _kernel32.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
    ]
    # Explicit pointer-sized return types avoid ctypes default c_int
    # truncation and make INVALID_HANDLE_VALUE comparisons deterministic.
    _kernel32.CreateFileW.restype = ctypes.c_void_p
    _kernel32.LockFileEx.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
        wintypes.DWORD, ctypes.c_void_p,
    ]
    _kernel32.LockFileEx.restype = wintypes.BOOL
    _kernel32.UnlockFileEx.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
    ]
    _kernel32.UnlockFileEx.restype = wintypes.BOOL
    _kernel32.WriteFile.argtypes = [
        wintypes.HANDLE, wintypes.LPCVOID, wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID,
    ]
    _kernel32.WriteFile.restype = wintypes.BOOL
    _kernel32.ReadFile.argtypes = [
        wintypes.HANDLE, wintypes.LPVOID, wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID,
    ]
    _kernel32.ReadFile.restype = wintypes.BOOL
    _kernel32.FlushFileBuffers.argtypes = [wintypes.HANDLE]
    _kernel32.FlushFileBuffers.restype = wintypes.BOOL
    _kernel32.SetFilePointerEx.argtypes = [
        wintypes.HANDLE, ctypes.c_longlong, ctypes.POINTER(ctypes.c_longlong), wintypes.DWORD,
    ]
    _kernel32.SetFilePointerEx.restype = wintypes.BOOL
    _kernel32.SetEndOfFile.argtypes = [wintypes.HANDLE]
    _kernel32.SetEndOfFile.restype = wintypes.BOOL
    _kernel32.MoveFileExW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD]
    _kernel32.MoveFileExW.restype = wintypes.BOOL


def _normalize_handle_value(handle: int | ctypes.c_void_p | None) -> int | None:
    """Normalize ctypes handle returns to an unsigned pointer-sized integer.

    ctypes may expose an all-bits-set HANDLE sentinel as signed -1 on some
    Windows/Python combinations. Convert through c_void_p before comparing
    with INVALID_HANDLE_VALUE so failure detection is architecture-safe.
    """
    value = handle.value if isinstance(handle, ctypes.c_void_p) else handle
    if value is None:
        return None
    return ctypes.c_void_p(int(value)).value


def _close_handle(handle: int | ctypes.c_void_p | None) -> None:
    value = _normalize_handle_value(handle)
    if value and value != _INVALID_HANDLE_VALUE:
        assert _kernel32 is not None
        _kernel32.CloseHandle(ctypes.c_void_p(int(value)))


def _filetime_to_ns(value: wintypes.FILETIME) -> int:
    ticks = (int(value.dwHighDateTime) << 32) | int(value.dwLowDateTime)
    # FILETIME epochs differ from Unix, but only equality/ordering matter.
    return ticks * 100


def _command_fingerprint(argv: Sequence[str], cwd: str) -> str:
    payload = json.dumps(
        {"argv": list(argv), "cwd": cwd},
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


class WindowsProcessBackend(ProcessBackend):
    """Windows child-process owner using exact process handles and identities.

    The process is started with an absolute executable path, explicit argv,
    shell=False, a minimal inherited environment and CREATE_NEW_PROCESS_GROUP.
    The returned Popen handle is retained so wait/terminate never reopen by PID.
    """

    def __init__(
        self,
        *,
        executable: str,
        argv: Sequence[str],
        cwd: str,
        env: dict[str, str] | None = None,
        terminate_exit_code: int = 70,
        job_api: "_WindowsJobApi | None" = None,
    ) -> None:
        if os.name != "nt":
            raise WindowsAdapterUnavailable("WindowsProcessBackend requires Windows")
        exe = Path(executable)
        workdir = Path(cwd)
        if not exe.is_absolute() or not workdir.is_absolute():
            raise ValueError("executable and cwd must be absolute paths")
        if not exe.name.lower().endswith(".exe"):
            raise ValueError("Storage Host executable must be a Windows .exe")
        if not argv or any(not isinstance(x, str) or not x for x in argv):
            raise ValueError("argv must contain non-empty strings")
        if any("\x00" in x for x in argv):
            raise ValueError("argv cannot contain NUL")
        self._executable = str(exe.resolve(strict=False))
        self._argv = tuple(argv)
        self._cwd = str(workdir.resolve(strict=False))
        self._env = dict(env) if env is not None else None
        self._terminate_exit_code = int(terminate_exit_code)
        self._job_api = job_api if job_api is not None else _Win32JobApi()
        self._job_handle: int | None = None
        self._job_assigned = False
        self._child: subprocess.Popen[bytes] | None = None
        self._identity: ProcessIdentity | None = None
        self._lock = asyncio.Lock()

    async def launch(self) -> ProcessIdentity:
        _require_windows()
        async with self._lock:
            if self._child is not None and self._child.poll() is None:
                raise StorageSupervisorError("Windows Storage Host child already launched")
            creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
            child = subprocess.Popen(
                [self._executable, *self._argv],
                cwd=self._cwd,
                env=self._env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                shell=False,
                close_fds=True,
                creationflags=creationflags,
            )
            # Retain the just-created Popen handle before inspection so the
            # identity inspector can attach the configured argv/cwd fingerprint
            # only to this exact child. Clear it again on every failed launch.
            self._child = child
            try:
                # Create and assign the child to a kill-on-close Job Object
                # before publishing identity/readiness to the supervisor.
                job_handle = await asyncio.to_thread(self._job_api.create_kill_on_close_job)
                self._job_handle = job_handle
                await asyncio.to_thread(self._job_api.assign_process, job_handle, getattr(child, "_handle", None))
                self._job_assigned = True
                identity = await asyncio.to_thread(self._inspect_exact, child.pid)
                if identity is None:
                    raise StorageSupervisorError("launched Storage Host process identity could not be verified")
                expected_fingerprint = _command_fingerprint(self._argv, self._cwd)
                identity = ProcessIdentity(
                    pid=identity.pid,
                    creation_time_ns=identity.creation_time_ns,
                    executable=identity.executable,
                    command_fingerprint=expected_fingerprint,
                )
                self._validate_launched_identity(identity)
            except BaseException as launch_error:
                cleanup_error: BaseException | None = None
                try:
                    # Closing a kill-on-close job terminates assigned descendants.
                    await asyncio.to_thread(self._close_job)
                except BaseException as exc:
                    cleanup_error = exc
                try:
                    if child.poll() is None:
                        child.terminate()
                    await asyncio.wait_for(asyncio.to_thread(child.wait), timeout=5.0)
                except BaseException as exc:
                    cleanup_error = cleanup_error or exc
                if child.poll() is None:
                    cleanup_error = cleanup_error or StorageSupervisorError(
                        "launch rollback could not confirm child exit"
                    )
                self._child = None
                self._identity = None
                if cleanup_error is not None:
                    raise StorageSupervisorError(
                        "process launch failed and child/job cleanup could not be confirmed"
                    ) from cleanup_error
                raise launch_error
            self._identity = identity
            return identity

    def _validate_launched_identity(self, identity: ProcessIdentity) -> None:
        if os.path.normcase(identity.executable) != os.path.normcase(self._executable):
            raise StorageSupervisorError("launched child executable path mismatch")
        if identity.command_fingerprint != _command_fingerprint(self._argv, self._cwd):
            raise StorageSupervisorError("launched child command fingerprint mismatch")

    def _inspect_exact(self, pid: int) -> ProcessIdentity | None:
        _configure_api()
        assert _kernel32 is not None
        handle = _kernel32.OpenProcess(
            _PROCESS_QUERY_LIMITED_INFORMATION | _SYNCHRONIZE, False, pid
        )
        if not handle:
            code = ctypes.get_last_error()
            if code in (87, 1168):
                return None
            raise ctypes.WinError(code, "OpenProcess")
        try:
            created = wintypes.FILETIME()
            exited = wintypes.FILETIME()
            kernel = wintypes.FILETIME()
            user = wintypes.FILETIME()
            if not _kernel32.GetProcessTimes(
                handle, ctypes.byref(created), ctypes.byref(exited),
                ctypes.byref(kernel), ctypes.byref(user)
            ):
                raise _win_error("GetProcessTimes")
            # Check the process handle's signaled state before querying its
            # image path. Windows may reject QueryFullProcessImageNameW for an
            # exited process even though OpenProcess returned a valid handle.
            state = _kernel32.WaitForSingleObject(handle, 0)
            if state == _WAIT_OBJECT_0:
                return None
            if state != _WAIT_TIMEOUT:
                raise _win_error("WaitForSingleObject")

            path_buffer = ctypes.create_unicode_buffer(32768)
            path_length = wintypes.DWORD(len(path_buffer))
            if not _kernel32.QueryFullProcessImageNameW(
                handle, 0, path_buffer, ctypes.byref(path_length)
            ):
                raise _win_error("QueryFullProcessImageNameW")
            exe = str(Path(path_buffer.value).resolve(strict=False))
            # This Win32 inspection proves PID + creation time + image path.
            # Windows command-line retrieval is deliberately not approximated:
            # foreign processes receive an unavailable fingerprint and cannot
            # be adopted or terminated by this backend.
            return ProcessIdentity(
                pid=int(pid),
                creation_time_ns=_filetime_to_ns(created),
                executable=exe,
                command_fingerprint="sha256:unavailable",
            )
        finally:
            _close_handle(handle)

    async def inspect(self, pid: int) -> ProcessIdentity | None:
        identity = await asyncio.to_thread(self._inspect_exact, pid)
        if identity is None:
            return None
        # Never synthesize command identity for a foreign process. The exact
        # Popen child is known to this instance; compare its PID/executable and
        # attach the configured launch fingerprint only while it is retained.
        child = self._child
        if child is not None and child.pid == pid:
            if os.path.normcase(identity.executable) != os.path.normcase(self._executable):
                return identity
            return ProcessIdentity(
                pid=identity.pid,
                creation_time_ns=identity.creation_time_ns,
                executable=identity.executable,
                command_fingerprint=_command_fingerprint(self._argv, self._cwd),
            )
        return identity

    async def wait_exit(self, identity: ProcessIdentity, timeout_sec: float) -> bool:
        if timeout_sec <= 0:
            raise ValueError("timeout_sec must be positive")
        child = self._child
        if child is not None and self._identity == identity:
            try:
                await asyncio.wait_for(asyncio.to_thread(child.wait), timeout=timeout_sec)
                # The direct child is confirmed exited; closing a Job with
                # KILL_ON_JOB_CLOSE now also reaps any remaining descendants.
                await asyncio.to_thread(self._close_job)
                return True
            except TimeoutError:
                return False
        deadline = time.monotonic() + timeout_sec
        while time.monotonic() < deadline:
            observed = await self.inspect(identity.pid)
            if observed != identity:
                return True
            await asyncio.sleep(min(0.05, max(0.0, deadline - time.monotonic())))
        return False

    async def terminate(self, identity: ProcessIdentity) -> None:
        _require_windows()
        child = self._child
        if child is None or self._identity != identity:
            raise StorageSupervisorError("refusing to terminate a process not owned by this backend instance")
        observed = await self.inspect(identity.pid)
        if observed != identity:
            raise StorageSupervisorError("refusing to terminate unverified or reused PID")
        # Terminate through the exact Win32 process HANDLE validated above.
        # Do not call Popen.terminate(), which may reopen by PID internally.
        # Job termination targets the owned process tree. Closing the Job
        # handle alone is not used during normal Stop; terminate explicitly and
        # then confirm the direct child's exit through the retained Popen handle.
        await asyncio.to_thread(self._job_api.terminate_job, self._job_handle)

    def _close_job(self) -> None:
        handle = self._job_handle
        if handle is None:
            return
        self._job_api.close_job(handle)
        self._job_handle = None
        self._job_assigned = False

    def close_job_after_exit(self) -> None:
        """Close the Job handle only after the caller confirmed child exit."""
        child = self._child
        if child is not None and child.poll() is None:
            raise StorageSupervisorError("refusing to close Job Object while child is running")
        self._close_job()

    def _terminate_exact_handle(self, pid: int) -> None:
        # Use the HANDLE retained by Popen (not a second PID lookup) so PID
        # reuse cannot redirect termination to an unrelated process.
        _configure_api()
        assert _kernel32 is not None
        child = self._child
        identity = self._identity
        if child is None or identity is None or child.pid != pid:
            raise StorageSupervisorError("no exact Popen process handle is retained")
        handle = getattr(child, "_handle", None)
        if handle is None or handle == _INVALID_HANDLE_VALUE:
            raise StorageSupervisorError("retained process handle is unavailable")
        process_handle = wintypes.HANDLE(handle)
        created = wintypes.FILETIME()
        exited = wintypes.FILETIME()
        kernel = wintypes.FILETIME()
        user = wintypes.FILETIME()
        if not _kernel32.GetProcessTimes(
            process_handle, ctypes.byref(created), ctypes.byref(exited),
            ctypes.byref(kernel), ctypes.byref(user)
        ):
            raise _win_error("GetProcessTimes(retained child handle)")
        path_buffer = ctypes.create_unicode_buffer(32768)
        path_length = wintypes.DWORD(len(path_buffer))
        if not _kernel32.QueryFullProcessImageNameW(
            process_handle, 0, path_buffer, ctypes.byref(path_length)
        ):
            raise _win_error("QueryFullProcessImageNameW(retained child handle)")
        observed_creation = _filetime_to_ns(created)
        observed_executable = str(Path(path_buffer.value).resolve(strict=False))
        if (
            observed_creation != identity.creation_time_ns
            or os.path.normcase(observed_executable) != os.path.normcase(identity.executable)
        ):
            raise StorageSupervisorError("retained process handle identity changed")
        state = _kernel32.WaitForSingleObject(process_handle, 0)
        if state != _WAIT_TIMEOUT:
            raise StorageSupervisorError("refusing termination of an exited or unverifiable process")
        if not _kernel32.TerminateProcess(process_handle, self._terminate_exit_code):
            raise _win_error("TerminateProcess(retained exact handle)")


class _WindowsJobApi:
    """Injectable Job Object API contract for the Windows process backend."""

    def create_kill_on_close_job(self) -> int: ...
    def assign_process(self, job_handle: int, process_handle: object) -> None: ...
    def terminate_job(self, job_handle: int | None) -> None: ...
    def close_job(self, job_handle: int) -> None: ...


class _Win32JobApi(_WindowsJobApi):
    """Win32 Job Object implementation; no process is launched by construction."""

    _JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
    _JOB_OBJECT_EXTENDED_LIMIT_INFORMATION_CLASS = 9

    class _IO_COUNTERS(ctypes.Structure):
        _fields_ = [
            ("ReadOperationCount", ctypes.c_ulonglong),
            ("WriteOperationCount", ctypes.c_ulonglong),
            ("OtherOperationCount", ctypes.c_ulonglong),
            ("ReadTransferCount", ctypes.c_ulonglong),
            ("WriteTransferCount", ctypes.c_ulonglong),
            ("OtherTransferCount", ctypes.c_ulonglong),
        ]

    class _BASIC_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_longlong),
            ("PerJobUserTimeLimit", ctypes.c_longlong),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class _EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", _BASIC_LIMIT_INFORMATION),
            ("IoInfo", _IO_COUNTERS),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    def __init__(self) -> None:
        _require_windows()
        assert _kernel32 is not None
        _kernel32.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
        _kernel32.CreateJobObjectW.restype = wintypes.HANDLE
        _kernel32.SetInformationJobObject.argtypes = [
            wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD
        ]
        _kernel32.SetInformationJobObject.restype = wintypes.BOOL
        _kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        _kernel32.AssignProcessToJobObject.restype = wintypes.BOOL
        _kernel32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
        _kernel32.TerminateJobObject.restype = wintypes.BOOL

    def create_kill_on_close_job(self) -> int:
        assert _kernel32 is not None
        handle = _kernel32.CreateJobObjectW(None, None)
        value = _normalize_handle_value(handle)
        if value is None or value == _INVALID_HANDLE_VALUE or value == 0:
            raise _win_error("CreateJobObjectW")
        info = self._EXTENDED_LIMIT_INFORMATION()
        info.BasicLimitInformation.LimitFlags = self._JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not _kernel32.SetInformationJobObject(
            wintypes.HANDLE(value),
            self._JOB_OBJECT_EXTENDED_LIMIT_INFORMATION_CLASS,
            ctypes.byref(info),
            ctypes.sizeof(info),
        ):
            error = _win_error("SetInformationJobObject(KILL_ON_JOB_CLOSE)")
            _close_handle(value)
            raise error
        return int(value)

    def assign_process(self, job_handle: int, process_handle: object) -> None:
        assert _kernel32 is not None
        if process_handle is None:
            raise StorageSupervisorError("Popen process handle is unavailable for Job assignment")
        if not _kernel32.AssignProcessToJobObject(
            wintypes.HANDLE(job_handle), wintypes.HANDLE(process_handle)
        ):
            raise _win_error("AssignProcessToJobObject")

    def terminate_job(self, job_handle: int | None) -> None:
        assert _kernel32 is not None
        if job_handle is None:
            raise StorageSupervisorError("Job Object handle is unavailable")
        if not _kernel32.TerminateJobObject(wintypes.HANDLE(job_handle), 70):
            raise _win_error("TerminateJobObject")

    def close_job(self, job_handle: int) -> None:
        _close_handle(job_handle)


class WindowsOwnerRecordStore(OwnerRecordStore):
    """Atomic, process-coordinated owner record stored in a dedicated directory.

    The owner file is created with CREATE_NEW and never replaced by start().
    An exclusive OS file lock serializes read/remove operations. JSON records are
    schema-checked; stale or malformed records are preserved for manual review.
    The store never deletes on construction or on an unowned/mismatched record.
    """

    _MAX_BYTES = 16_384

    def __init__(self, owner_file: str) -> None:
        if os.name != "nt":
            raise WindowsAdapterUnavailable("WindowsOwnerRecordStore requires Windows")
        path = Path(owner_file)
        if not path.is_absolute():
            raise ValueError("owner_file must be an absolute path")
        if path.suffix.lower() != ".json":
            raise ValueError("owner record file must use .json suffix")
        if not path.parent.is_dir():
            raise ValueError("owner record parent directory must already exist")
        self._path = path
        self._lock_path = path.with_suffix(path.suffix + ".lock")
        import threading
        self._thread_lock = threading.RLock()

    def _open_lock(self) -> int:
        _require_windows()
        assert _kernel32 is not None
        handle = _kernel32.CreateFileW(
            str(self._lock_path), _GENERIC_READ | _GENERIC_WRITE,
            _FILE_SHARE_READ | _FILE_SHARE_WRITE | _FILE_SHARE_DELETE,
            None, _OPEN_ALWAYS, _FILE_ATTRIBUTE_NORMAL, None
        )
        handle_value = _normalize_handle_value(handle)
        if handle_value is None or handle_value == _INVALID_HANDLE_VALUE:
            raise _win_error("open owner lock file")
        return int(handle_value)

    def _lock_file(self, handle: int) -> ctypes.Structure:
        class OVERLAPPED(ctypes.Structure):
            _fields_ = [
                ("Internal", ctypes.c_void_p), ("InternalHigh", ctypes.c_void_p),
                ("Offset", wintypes.DWORD), ("OffsetHigh", wintypes.DWORD),
                ("hEvent", wintypes.HANDLE),
            ]
        overlapped = OVERLAPPED()
        if not _kernel32.LockFileEx(
            handle, _LOCKFILE_EXCLUSIVE_LOCK, 0, 1, 0, ctypes.byref(overlapped)
        ):
            raise _win_error("LockFileEx")
        return overlapped

    def _unlock_file(self, handle: int, overlapped: ctypes.Structure) -> None:
        if not _kernel32.UnlockFileEx(handle, 0, 1, 0, ctypes.byref(overlapped)):
            raise _win_error("UnlockFileEx")

    def _create_record_exclusive(self, payload: bytes) -> bool:
        assert _kernel32 is not None
        handle = _kernel32.CreateFileW(
            str(self._path), _GENERIC_READ | _GENERIC_WRITE,
            0, None, _CREATE_NEW, _FILE_ATTRIBUTE_NORMAL | _FILE_FLAG_WRITE_THROUGH, None
        )
        handle_value = _normalize_handle_value(handle)
        if handle_value is None or handle_value == _INVALID_HANDLE_VALUE:
            code = ctypes.get_last_error()
            if code in (_ERROR_FILE_EXISTS, _ERROR_ALREADY_EXISTS):
                return False
            raise ctypes.WinError(code, "CreateFileW(CREATE_NEW)")
        handle = wintypes.HANDLE(handle_value)
        try:
            written = wintypes.DWORD()
            if not _kernel32.WriteFile(handle, payload, len(payload), ctypes.byref(written), None):
                raise _win_error("WriteFile(owner record)")
            if written.value != len(payload):
                raise StorageSupervisorError("short write while creating owner record")
            if not _kernel32.FlushFileBuffers(handle):
                raise _win_error("FlushFileBuffers(owner record)")
            return True
        except BaseException:
            # The file is deliberately preserved if writing fails: partial or
            # corrupt evidence must never be mistaken for an absent owner.
            raise
        finally:
            _close_handle(handle)

    def _read_record(self) -> ProcessOwnerRecord | None:
        # Open the directory entry itself (not its target), then inspect the
        # opened handle. This avoids a path-check/open race and detects reparse
        # points without following them.
        _require_windows()
        assert _kernel32 is not None
        handle = _kernel32.CreateFileW(
            str(self._path), _GENERIC_READ,
            _FILE_SHARE_READ | _FILE_SHARE_WRITE | _FILE_SHARE_DELETE,
            None, _OPEN_EXISTING, _FILE_ATTRIBUTE_NORMAL | _FILE_FLAG_OPEN_REPARSE_POINT, None
        )
        handle_value = _normalize_handle_value(handle)
        if handle_value is None or handle_value == _INVALID_HANDLE_VALUE:
            code = ctypes.get_last_error()
            if code in (2, 3):
                return None
            raise ctypes.WinError(code, "open owner record")
        handle = ctypes.c_void_p(int(handle_value))
        try:
            class BY_HANDLE_FILE_INFORMATION(ctypes.Structure):
                _fields_ = [
                    ("dwFileAttributes", wintypes.DWORD),
                    ("ftCreationTime", wintypes.FILETIME),
                    ("ftLastAccessTime", wintypes.FILETIME),
                    ("ftLastWriteTime", wintypes.FILETIME),
                    ("dwVolumeSerialNumber", wintypes.DWORD),
                    ("nFileSizeHigh", wintypes.DWORD),
                    ("nFileSizeLow", wintypes.DWORD),
                    ("nNumberOfLinks", wintypes.DWORD),
                    ("nFileIndexHigh", wintypes.DWORD),
                    ("nFileIndexLow", wintypes.DWORD),
                ]
            info = BY_HANDLE_FILE_INFORMATION()
            native_handle = int(handle.value or 0)
            if native_handle == 0 or native_handle == _INVALID_HANDLE_VALUE:
                raise StorageSupervisorError("CreateFileW returned an invalid owner-record handle")
            if not _kernel32.GetFileInformationByHandle(
                ctypes.c_void_p(native_handle), ctypes.byref(info)
            ):
                code = ctypes.get_last_error()
                raise ctypes.WinError(
                    code,
                    f"GetFileInformationByHandle(owner record; handle=0x{native_handle:X})",
                )
            if info.dwFileAttributes & _FILE_ATTRIBUTE_REPARSE_POINT:
                raise StorageSupervisorError("owner record reparse point is forbidden")
            # GetFileSizeEx is used to bound allocation before reading.
            _kernel32.GetFileSizeEx.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_longlong)]
            _kernel32.GetFileSizeEx.restype = wintypes.BOOL
            file_size = ctypes.c_longlong()
            if not _kernel32.GetFileSizeEx(handle, ctypes.byref(file_size)):
                raise _win_error("GetFileSizeEx(owner record)")
            if file_size.value < 0 or file_size.value > self._MAX_BYTES:
                raise StorageSupervisorError("owner record exceeds maximum size")
            if file_size.value == 0:
                raise StorageSupervisorError("owner record is empty; manual reconciliation required")
            buffer = ctypes.create_string_buffer(file_size.value)
            read = wintypes.DWORD()
            if not _kernel32.ReadFile(handle, buffer, file_size.value, ctypes.byref(read), None):
                raise _win_error("ReadFile(owner record)")
            if read.value != file_size.value:
                raise StorageSupervisorError("owner record changed during read; manual reconciliation required")
            raw = buffer.raw[:read.value]
        finally:
            _close_handle(handle)
        try:
            obj = json.loads(raw.decode("utf-8"))
            if not isinstance(obj, dict) or obj.get("schema_version") != "1":
                raise ValueError("schema_version")
            identity_data = obj["identity"]
            if not isinstance(identity_data, dict):
                raise ValueError("identity")
            identity = ProcessIdentity(
                pid=int(identity_data["pid"]),
                creation_time_ns=int(identity_data["creation_time_ns"]),
                executable=str(identity_data["executable"]),
                command_fingerprint=str(identity_data["command_fingerprint"]),
            )
            return ProcessOwnerRecord("1", str(obj["instance_id"]), identity)
        except (ValueError, KeyError, TypeError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise StorageSupervisorError("owner record is malformed; manual reconciliation required") from exc

    def _remove_if_matches(self, record: ProcessOwnerRecord) -> bool:
        existing = self._read_record()
        if existing is None or existing != record:
            return False
        # Rename to a unique tombstone first; unlink only our exact record.
        tombstone = self._path.with_name(
            self._path.name + ".released." + str(os.getpid()) + "." + str(time.time_ns())
        )
        os.replace(self._path, tombstone)
        tombstone.unlink()
        return True

    async def create_exclusive(self, record: ProcessOwnerRecord) -> bool:
        _require_windows()
        payload = json.dumps({
            "schema_version": record.schema_version,
            "instance_id": record.instance_id,
            "identity": {
                "pid": record.identity.pid,
                "creation_time_ns": record.identity.creation_time_ns,
                "executable": record.identity.executable,
                "command_fingerprint": record.identity.command_fingerprint,
            },
        }, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return await asyncio.to_thread(self._create_record_exclusive_locked, payload)

    def _create_record_exclusive_locked(self, payload: bytes) -> bool:
        with self._thread_lock:
            handle = self._open_lock()
            try:
                overlapped = self._lock_file(handle)
                try:
                    return self._create_record_exclusive(payload)
                finally:
                    self._unlock_file(handle, overlapped)
            finally:
                _close_handle(handle)

    async def read(self) -> ProcessOwnerRecord | None:
        _require_windows()
        return await asyncio.to_thread(self._read_record_locked)

    def _read_record_locked(self) -> ProcessOwnerRecord | None:
        with self._thread_lock:
            handle = self._open_lock()
            try:
                overlapped = self._lock_file(handle)
                try:
                    return self._read_record()
                finally:
                    self._unlock_file(handle, overlapped)
            finally:
                _close_handle(handle)

    async def remove_if_matches(self, record: ProcessOwnerRecord) -> bool:
        _require_windows()
        # A stable lock file coordinates removal with other store instances.
        # CREATE_NEW owner acquisition remains the cross-process winner check.
        return await asyncio.to_thread(self._remove_if_matches_locked, record)

    def _remove_if_matches_locked(self, record: ProcessOwnerRecord) -> bool:
        with self._thread_lock:
            handle = self._open_lock()
            try:
                overlapped = self._lock_file(handle)
                try:
                    return self._remove_if_matches(record)
                finally:
                    self._unlock_file(handle, overlapped)
            finally:
                _close_handle(handle)
