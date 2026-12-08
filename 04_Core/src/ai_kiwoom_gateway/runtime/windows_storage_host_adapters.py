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

_CREATE_SUSPENDED = 0x00000004
_CREATE_NEW_PROCESS_GROUP = 0x00000200
_CREATE_UNICODE_ENVIRONMENT = 0x00000400
_EXTENDED_STARTUPINFO_PRESENT = 0x00080000
_PROC_THREAD_ATTRIBUTE_JOB_LIST = 0x0002000D
_PROC_THREAD_ATTRIBUTE_LIST_CAPACITY = 1
_STARTF_USESTDHANDLES = 0x00000100
_ERROR_INSUFFICIENT_BUFFER = 122
_JOB_OBJECT_BASIC_ACCOUNTING_INFORMATION_CLASS = 1
_GENERIC_READ = 0x80000000
_GENERIC_WRITE = 0x40000000
_OPEN_EXISTING = 3
_FILE_ATTRIBUTE_NORMAL = 0x00000080


class _SECURITY_ATTRIBUTES(ctypes.Structure):
    _fields_ = [
        ("nLength", wintypes.DWORD),
        ("lpSecurityDescriptor", wintypes.LPVOID),
        ("bInheritHandle", wintypes.BOOL),
    ]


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
    _kernel32.CreateProcessW.argtypes = [
        wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.LPVOID, wintypes.LPVOID,
        wintypes.BOOL, wintypes.DWORD, wintypes.LPVOID, wintypes.LPCWSTR,
        ctypes.c_void_p, ctypes.c_void_p,
    ]
    _kernel32.CreateProcessW.restype = wintypes.BOOL
    _kernel32.InitializeProcThreadAttributeList.argtypes = [
        ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD,
        ctypes.POINTER(ctypes.c_size_t),
    ]
    _kernel32.InitializeProcThreadAttributeList.restype = wintypes.BOOL
    _kernel32.UpdateProcThreadAttribute.argtypes = [
        ctypes.c_void_p, wintypes.DWORD, ctypes.c_size_t, ctypes.c_void_p,
        ctypes.c_size_t, ctypes.c_void_p, ctypes.c_void_p,
    ]
    _kernel32.UpdateProcThreadAttribute.restype = wintypes.BOOL
    _kernel32.DeleteProcThreadAttributeList.argtypes = [ctypes.c_void_p]
    _kernel32.DeleteProcThreadAttributeList.restype = None
    _kernel32.IsProcessInJob.argtypes = [
        wintypes.HANDLE, wintypes.HANDLE, ctypes.POINTER(wintypes.BOOL),
    ]
    _kernel32.IsProcessInJob.restype = wintypes.BOOL
    _kernel32.QueryInformationJobObject.argtypes = [
        wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
    ]
    _kernel32.QueryInformationJobObject.restype = wintypes.BOOL
    _kernel32.ResumeThread.argtypes = [wintypes.HANDLE]
    _kernel32.ResumeThread.restype = wintypes.DWORD
    _kernel32.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
    ]
    _kernel32.CreateFileW.restype = ctypes.c_void_p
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


class _STARTUPINFOW(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("lpReserved", wintypes.LPWSTR),
        ("lpDesktop", wintypes.LPWSTR),
        ("lpTitle", wintypes.LPWSTR),
        ("dwX", wintypes.DWORD),
        ("dwY", wintypes.DWORD),
        ("dwXSize", wintypes.DWORD),
        ("dwYSize", wintypes.DWORD),
        ("dwXCountChars", wintypes.DWORD),
        ("dwYCountChars", wintypes.DWORD),
        ("dwFillAttribute", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("wShowWindow", wintypes.WORD),
        ("cbReserved2", wintypes.WORD),
        ("lpReserved2", ctypes.POINTER(ctypes.c_ubyte)),
        ("hStdInput", wintypes.HANDLE),
        ("hStdOutput", wintypes.HANDLE),
        ("hStdError", wintypes.HANDLE),
    ]


class _STARTUPINFOEXW(ctypes.Structure):
    _fields_ = [
        ("StartupInfo", _STARTUPINFOW),
        ("lpAttributeList", ctypes.c_void_p),
    ]


class _PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("hProcess", wintypes.HANDLE),
        ("hThread", wintypes.HANDLE),
        ("dwProcessId", wintypes.DWORD),
        ("dwThreadId", wintypes.DWORD),
    ]


def _windows_quote_argument(value: str) -> str:
    """Quote one argument using Microsoft command-line backslash rules."""
    if value and " " not in value and "\t" not in value and "\n" not in value and "\v" not in value and "\f" not in value and "\r" not in value and chr(34) not in value:
        return value
    output = ['"']
    slashes = 0
    for char in value:
        if char == "\\":
            slashes += 1
        elif char == '"':
            output.append("\\" * (slashes * 2 + 1))
            output.append('"')
            slashes = 0
        else:
            if slashes:
                output.append("\\" * slashes)
                slashes = 0
            output.append(char)
    if slashes:
        output.append("\\" * (slashes * 2))
    output.append('"')
    return "".join(output)


def _build_windows_command_line(executable: str, argv: Sequence[str]) -> str:
    if any("\x00" in item for item in (executable, *argv)):
        raise ValueError("Windows command line cannot contain NUL")
    return " ".join(_windows_quote_argument(item) for item in (executable, *argv))


def _build_unicode_environment_block(env: dict[str, str] | None):
    if env is None:
        return None
    pairs: list[str] = []
    for key, value in env.items():
        if not isinstance(key, str) or not isinstance(value, str):
            raise ValueError("environment keys and values must be strings")
        if not key or "=" in key or "\x00" in key or "\x00" in value:
            raise ValueError("environment contains an invalid key or NUL")
        pairs.append(f"{key}={value}")
    pairs.sort(key=str.casefold)
    return ctypes.create_unicode_buffer("\x00".join(pairs) + "\x00\x00")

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
    """Return a stable fingerprint for the exact configured argv and cwd."""
    payload = json.dumps(
        {"argv": list(argv), "cwd": cwd},
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


class WindowsProcessBackend(ProcessBackend):
    """Windows child owner using suspended CreateProcessW and Job-first resume."""

    # PROC_THREAD_ATTRIBUTE_JOB_LIST requests creation-time Job membership, and
    # the child stays suspended until membership is verified. However, Win32
    # does not document atomic rollback if this caller is forcibly terminated
    # while CreateProcessW is in flight. Keep supervisor launch fail-closed.
    parent_crash_containment_proven = False

    def __init__(
        self, *, executable: str, argv: Sequence[str], cwd: str,
        env: dict[str, str] | None = None, terminate_exit_code: int = 70,
        job_api: "_WindowsJobApi | None" = None,
    ) -> None:
        if os.name != "nt":
            raise WindowsAdapterUnavailable("WindowsProcessBackend requires Windows")
        exe, workdir = Path(executable), Path(cwd)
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
        self._process_handle: int | None = None
        self._thread_handle: int | None = None
        self._pid: int | None = None
        self._identity: ProcessIdentity | None = None
        self._lock = asyncio.Lock()

    async def launch(self) -> ProcessIdentity:
        if self.parent_crash_containment_proven is not True:
            raise StorageSupervisorError(
                "Windows Storage Host launch blocked: parent-crash containment is unproven"
            )
        return await self._launch_impl()

    async def _launch_impl(self) -> ProcessIdentity:
        """Native launch implementation; public launch requires proven containment."""
        _require_windows()
        async with self._lock:
            if self._process_handle is not None and self._process_state() == _WAIT_TIMEOUT:
                raise StorageSupervisorError("Windows Storage Host child already launched")
            # A previous failed cleanup retains handles and ownership for retry.
            if self._job_handle is not None or self._process_handle is not None:
                raise StorageSupervisorError(
                    "previous process/job cleanup is unresolved; refusing a replacement launch"
                )
            self._reset_exited_process_handles()
            try:
                # Create the kill-on-close Job before CreateProcessW. The child is
                # associated through PROC_THREAD_ATTRIBUTE_JOB_LIST as part of
                # process creation, not assigned afterward.
                self._job_handle = await asyncio.to_thread(
                    self._job_api.create_kill_on_close_job
                )
                info = await asyncio.to_thread(self._create_suspended_process)
                self._process_handle = int(info.hProcess)
                self._thread_handle = int(info.hThread)
                self._pid = int(info.dwProcessId)

                if not await asyncio.to_thread(
                    self._job_api.is_process_in_job, self._process_handle, self._job_handle
                ):
                    raise StorageSupervisorError(
                        "CreateProcessW child is not confirmed in its kill-on-close Job"
                    )
                self._job_assigned = True

                raw_identity = await asyncio.to_thread(self._inspect_exact, self._pid)
                if raw_identity is None:
                    raise StorageSupervisorError("suspended child identity could not be verified")
                identity = ProcessIdentity(
                    pid=raw_identity.pid,
                    creation_time_ns=raw_identity.creation_time_ns,
                    executable=raw_identity.executable,
                    command_fingerprint=_command_fingerprint(self._argv, self._cwd),
                )
                self._validate_launched_identity(identity)

                thread_handle = self._thread_handle
                if thread_handle is None:
                    raise StorageSupervisorError("primary thread handle is unavailable")
                prior_count = await asyncio.to_thread(self._resume_thread, thread_handle)
                if prior_count == 0xFFFFFFFF:
                    raise _win_error("ResumeThread")
                _close_handle(thread_handle)
                self._thread_handle = None
                self._identity = identity
                return identity
            except BaseException as launch_error:
                try:
                    await asyncio.to_thread(self._rollback_created_job, 5.0)
                except BaseException as cleanup_error:
                    # Do not discard retained process/thread/job handles when
                    # exit or Job emptiness cannot be positively confirmed.
                    failure = StorageSupervisorError(
                        "process launch failed and Job cleanup remains unresolved"
                    )
                    raise failure from BaseExceptionGroup(
                        "launch and cleanup failures", [launch_error, cleanup_error]
                    )
                self._close_process_handles()
                self._identity = None
                raise StorageSupervisorError(
                    "suspended process launch failed; Job cleanup was confirmed"
                ) from launch_error

    def _create_suspended_process(self) -> _PROCESS_INFORMATION:
        _configure_api()
        assert _kernel32 is not None
        if self._job_handle is None:
            raise StorageSupervisorError("Job Object must exist before process creation")
        # STARTF_USESTDHANDLES requires inheritable standard handles.
        # Reuse this one NUL handle for stdin/stdout/stderr.
        nul_security = _SECURITY_ATTRIBUTES(
            ctypes.sizeof(_SECURITY_ATTRIBUTES), None, True
        )
        nul_handle = _kernel32.CreateFileW(
            "NUL",
            _GENERIC_READ | _GENERIC_WRITE,
            0x00000001 | 0x00000002,
            ctypes.byref(nul_security),
            _OPEN_EXISTING,
            _FILE_ATTRIBUTE_NORMAL,
            None,
        )
        normalized_nul = _normalize_handle_value(nul_handle)
        if normalized_nul is None or normalized_nul == _INVALID_HANDLE_VALUE:
            raise _win_error("CreateFileW(NUL standard handles)")

        attribute_size = ctypes.c_size_t()
        if _kernel32.InitializeProcThreadAttributeList(
            None, _PROC_THREAD_ATTRIBUTE_LIST_CAPACITY, 0, ctypes.byref(attribute_size)
        ):
            raise StorageSupervisorError(
                "InitializeProcThreadAttributeList unexpectedly succeeded for size query"
            )
        error = ctypes.get_last_error()
        if error != _ERROR_INSUFFICIENT_BUFFER or attribute_size.value <= 0:
            _close_handle(normalized_nul)
            raise ctypes.WinError(error, "InitializeProcThreadAttributeList(size query)")

        attribute_buffer = ctypes.create_string_buffer(attribute_size.value)
        attribute_list = ctypes.cast(attribute_buffer, ctypes.c_void_p)
        initialized = False
        job_handles = (wintypes.HANDLE * 1)(wintypes.HANDLE(self._job_handle))
        startup_ex = _STARTUPINFOEXW()
        try:
            if not _kernel32.InitializeProcThreadAttributeList(
                attribute_list, _PROC_THREAD_ATTRIBUTE_LIST_CAPACITY, 0,
                ctypes.byref(attribute_size)
            ):
                raise _win_error("InitializeProcThreadAttributeList")
            initialized = True
            if not _kernel32.UpdateProcThreadAttribute(
                attribute_list, 0, _PROC_THREAD_ATTRIBUTE_JOB_LIST,
                ctypes.cast(job_handles, ctypes.c_void_p), ctypes.sizeof(job_handles),
                None, None
            ):
                raise _win_error("UpdateProcThreadAttribute(JOB_LIST)")

            startup = startup_ex.StartupInfo
            startup.cb = ctypes.sizeof(_STARTUPINFOEXW)
            startup.dwFlags = _STARTF_USESTDHANDLES
            startup.hStdInput = wintypes.HANDLE(normalized_nul)
            startup.hStdOutput = wintypes.HANDLE(normalized_nul)
            startup.hStdError = wintypes.HANDLE(normalized_nul)
            startup_ex.lpAttributeList = attribute_list.value
            info = _PROCESS_INFORMATION()
            command = ctypes.create_unicode_buffer(
                _build_windows_command_line(self._executable, self._argv)
            )
            environment = _build_unicode_environment_block(self._env)
            flags = (
                _CREATE_SUSPENDED | _CREATE_NEW_PROCESS_GROUP
                | _EXTENDED_STARTUPINFO_PRESENT
            )
            if environment is not None:
                flags |= _CREATE_UNICODE_ENVIRONMENT
            env_ptr = ctypes.cast(environment, wintypes.LPVOID) if environment is not None else None
            ok = _kernel32.CreateProcessW(
                self._executable, command, None, None, True, flags, env_ptr,
                self._cwd, ctypes.byref(startup_ex), ctypes.byref(info)
            )
            if not ok:
                raise _win_error("CreateProcessW(CREATE_SUSPENDED | JOB_LIST)")
            if not info.hProcess or not info.hThread:
                if info.hProcess:
                    _close_handle(info.hProcess)
                if info.hThread:
                    _close_handle(info.hThread)
                raise StorageSupervisorError(
                    "CreateProcessW returned incomplete process information"
                )
            return info
        finally:
            if initialized:
                _kernel32.DeleteProcThreadAttributeList(attribute_list)
            # The attribute list and JOB_LIST handle array remain alive until
            # DeleteProcThreadAttributeList has completed.
            _close_handle(normalized_nul)

    @staticmethod
    def _resume_thread(thread_handle: int) -> int:
        _configure_api()
        assert _kernel32 is not None
        return int(_kernel32.ResumeThread(wintypes.HANDLE(thread_handle)))

    def _process_state(self) -> int:
        _configure_api()
        assert _kernel32 is not None
        if self._process_handle is None:
            return _WAIT_OBJECT_0
        return int(_kernel32.WaitForSingleObject(wintypes.HANDLE(self._process_handle), 0))

    def _reset_exited_process_handles(self) -> None:
        if self._process_handle is not None and self._process_state() == _WAIT_TIMEOUT:
            raise StorageSupervisorError("cannot replace a running Storage Host child")
        self._close_process_handles()
        self._close_job()

    def _close_process_handles(self) -> None:
        if self._thread_handle is not None:
            _close_handle(self._thread_handle)
            self._thread_handle = None
        if self._process_handle is not None:
            _close_handle(self._process_handle)
            self._process_handle = None
        self._pid = None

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
            created, exited, kernel, user = (
                wintypes.FILETIME(), wintypes.FILETIME(),
                wintypes.FILETIME(), wintypes.FILETIME()
            )
            if not _kernel32.GetProcessTimes(
                handle, ctypes.byref(created), ctypes.byref(exited),
                ctypes.byref(kernel), ctypes.byref(user)
            ):
                raise _win_error("GetProcessTimes")
            state = _kernel32.WaitForSingleObject(handle, 0)
            if state == _WAIT_OBJECT_0:
                return None
            if state != _WAIT_TIMEOUT:
                raise _win_error("WaitForSingleObject")
            buffer = ctypes.create_unicode_buffer(32768)
            length = wintypes.DWORD(len(buffer))
            if not _kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(length)):
                raise _win_error("QueryFullProcessImageNameW")
            return ProcessIdentity(
                pid=int(pid),
                creation_time_ns=_filetime_to_ns(created),
                executable=str(Path(buffer.value).resolve(strict=False)),
                command_fingerprint="sha256:unavailable",
            )
        finally:
            _close_handle(handle)

    async def inspect(self, pid: int) -> ProcessIdentity | None:
        raw = await asyncio.to_thread(self._inspect_exact, pid)
        if raw is None:
            return None
        if self._pid == pid and self._identity is not None:
            return ProcessIdentity(
                pid=raw.pid, creation_time_ns=raw.creation_time_ns,
                executable=raw.executable,
                command_fingerprint=self._identity.command_fingerprint,
            )
        return raw

    async def wait_exit(self, identity: ProcessIdentity, timeout_sec: float) -> bool:
        if timeout_sec <= 0:
            raise ValueError("timeout_sec must be positive")
        if self._pid == identity.pid and self._identity == identity:
            return await asyncio.to_thread(
                self._wait_for_child_and_job_empty, timeout_sec
            )
        deadline = time.monotonic() + timeout_sec
        while time.monotonic() < deadline:
            if await self.inspect(identity.pid) != identity:
                return True
            await asyncio.sleep(min(0.05, max(0.0, deadline - time.monotonic())))
        return False

    def _wait_for_child_and_job_empty(self, timeout_sec: float) -> bool:
        deadline = time.monotonic() + timeout_sec
        while True:
            process_state = self._process_state()
            if process_state not in (_WAIT_OBJECT_0, _WAIT_TIMEOUT):
                raise _win_error("WaitForSingleObject(child process)")
            job_empty = self._job_handle is None or self._job_api.active_processes(
                self._job_handle
            ) == 0
            if process_state == _WAIT_OBJECT_0 and job_empty:
                # Only release the Job handle after both the direct child and
                # every process counted in the Job have exited.
                self._close_job()
                return True
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return False
            time.sleep(min(0.025, remaining))

    def _rollback_created_job(self, timeout_sec: float) -> None:
        job = self._job_handle
        process = self._process_handle
        if job is not None and (self._job_assigned or process is None):
            # A confirmed Job member (or a partially returned CreateProcess
            # result without a retained process handle) is terminated as a tree.
            self._job_api.terminate_job(job)
        elif process is not None:
            # Membership was not confirmed. The primary thread is still
            # suspended, so terminate only the exact retained child handle;
            # no child code has run and it cannot yet have created descendants.
            self._terminate_and_confirm_child(timeout_sec)
        if not self._wait_for_child_and_job_empty(timeout_sec):
            raise StorageSupervisorError(
                "launch rollback deadline expired before child and Job became empty"
            )

    async def terminate(self, identity: ProcessIdentity) -> None:
        _require_windows()
        if self._process_handle is None or self._identity != identity:
            raise StorageSupervisorError("refusing to terminate a process not owned by this backend")
        if await self.inspect(identity.pid) != identity:
            raise StorageSupervisorError("refusing to terminate unverified or reused PID")
        await asyncio.to_thread(self._job_api.terminate_job, self._job_handle)

    def _close_job(self) -> None:
        handle = self._job_handle
        if handle is None:
            return
        self._job_api.close_job(handle)
        self._job_handle = None
        self._job_assigned = False

    def close_job_after_exit(self) -> None:
        if self._process_handle is not None and self._process_state() == _WAIT_TIMEOUT:
            raise StorageSupervisorError("refusing to close Job Object while child is running")
        self._close_job()

    def _terminate_and_confirm_child(self, timeout_sec: float) -> None:
        handle = self._process_handle
        if handle is None:
            return
        _configure_api()
        assert _kernel32 is not None
        native = wintypes.HANDLE(handle)
        state = _kernel32.WaitForSingleObject(native, 0)
        if state == _WAIT_TIMEOUT:
            if not _kernel32.TerminateProcess(native, self._terminate_exit_code):
                raise _win_error("TerminateProcess(exact child handle)")
        elif state != _WAIT_OBJECT_0:
            raise _win_error("WaitForSingleObject(child before rollback)")
        state = _kernel32.WaitForSingleObject(native, max(1, int(timeout_sec * 1000)))
        if state != _WAIT_OBJECT_0:
            if state == _WAIT_TIMEOUT:
                raise StorageSupervisorError("child did not exit within rollback deadline")
            raise _win_error("WaitForSingleObject(child rollback)")




class _JOB_IO_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("ReadOperationCount", ctypes.c_ulonglong),
        ("WriteOperationCount", ctypes.c_ulonglong),
        ("OtherOperationCount", ctypes.c_ulonglong),
        ("ReadTransferCount", ctypes.c_ulonglong),
        ("WriteTransferCount", ctypes.c_ulonglong),
        ("OtherTransferCount", ctypes.c_ulonglong),
    ]


class _JOB_BASIC_LIMIT_INFORMATION(ctypes.Structure):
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


class _JOB_BASIC_ACCOUNTING_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("TotalUserTime", ctypes.c_longlong),
        ("TotalKernelTime", ctypes.c_longlong),
        ("ThisPeriodTotalUserTime", ctypes.c_longlong),
        ("ThisPeriodTotalKernelTime", ctypes.c_longlong),
        ("TotalPageFaultCount", wintypes.DWORD),
        ("TotalProcesses", wintypes.DWORD),
        ("ActiveProcesses", wintypes.DWORD),
        ("TotalTerminatedProcesses", wintypes.DWORD),
    ]


class _JOB_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _JOB_BASIC_LIMIT_INFORMATION),
        ("IoInfo", _JOB_IO_COUNTERS),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


class _WindowsJobApi:
    """Injectable Job Object API contract for the Windows process backend."""

    def create_kill_on_close_job(self) -> int: ...
    def is_process_in_job(self, process_handle: object, job_handle: int) -> bool: ...
    def terminate_job(self, job_handle: int | None) -> None: ...
    def active_processes(self, job_handle: int) -> int: ...
    def close_job(self, job_handle: int) -> None: ...


class _Win32JobApi(_WindowsJobApi):
    """Win32 Job Object implementation; no process is launched by construction."""

    _JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
    _JOB_OBJECT_EXTENDED_LIMIT_INFORMATION_CLASS = 9

    def __init__(self) -> None:
        _require_windows()
        assert _kernel32 is not None
        _kernel32.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
        _kernel32.CreateJobObjectW.restype = wintypes.HANDLE
        _kernel32.SetInformationJobObject.argtypes = [
            wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD
        ]
        _kernel32.SetInformationJobObject.restype = wintypes.BOOL
        _kernel32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
        _kernel32.TerminateJobObject.restype = wintypes.BOOL

    def create_kill_on_close_job(self) -> int:
        assert _kernel32 is not None
        handle = _kernel32.CreateJobObjectW(None, None)
        value = _normalize_handle_value(handle)
        if value is None or value == _INVALID_HANDLE_VALUE or value == 0:
            raise _win_error("CreateJobObjectW")
        info = _JOB_EXTENDED_LIMIT_INFORMATION()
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

    def is_process_in_job(self, process_handle: object, job_handle: int) -> bool:
        assert _kernel32 is not None
        if process_handle is None:
            raise StorageSupervisorError("process handle is unavailable for Job membership verification")
        in_job = wintypes.BOOL()
        if not _kernel32.IsProcessInJob(
            wintypes.HANDLE(process_handle), wintypes.HANDLE(job_handle), ctypes.byref(in_job)
        ):
            raise _win_error("IsProcessInJob")
        return bool(in_job.value)

    def active_processes(self, job_handle: int) -> int:
        assert _kernel32 is not None
        info = _JOB_BASIC_ACCOUNTING_INFORMATION()
        returned = wintypes.DWORD()
        if not _kernel32.QueryInformationJobObject(
            wintypes.HANDLE(job_handle),
            _JOB_OBJECT_BASIC_ACCOUNTING_INFORMATION_CLASS,
            ctypes.byref(info),
            ctypes.sizeof(info),
            ctypes.byref(returned),
        ):
            raise _win_error("QueryInformationJobObject(BasicAccountingInformation)")
        return int(info.ActiveProcesses)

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
