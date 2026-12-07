from __future__ import annotations

import ctypes
import json
import os
import sys
from pathlib import Path

import pytest


@pytest.mark.asyncio
async def test_native_job_list_call_boundary_emits_diagnostic_report(tmp_path):
    """Capture Win32 calls at their executing thread, without replacing WinDLL functions."""
    if os.name != "nt":
        pytest.skip("native Win32 call-boundary diagnostic")

    from ai_kiwoom_gateway.runtime import windows_storage_host_adapters as adapter

    adapter._configure_api()
    assert adapter._kernel32 is not None
    kernel32 = adapter._kernel32
    observations: dict[str, object] = {}

    # Do not monkeypatch the ctypes WinDLL object. Instrument the backend's
    # synchronous native-call method, where all ctypes calls occur on the
    # asyncio.to_thread worker and GetLastError remains thread-local.
    original_create_suspended = adapter.WindowsProcessBackend._create_suspended_process
    original_membership = adapter._Win32JobApi.is_process_in_job

    def capture_create_suspended(self):
        original_initialize = kernel32.InitializeProcThreadAttributeList
        original_update = kernel32.UpdateProcThreadAttribute
        original_create = kernel32.CreateProcessW

        def initialize(*args):
            size_ptr = args[3]
            before = int(size_ptr.contents.value)
            result = bool(original_initialize(*args))
            error = int(ctypes.get_last_error())
            observations.setdefault("initialize_calls", []).append({
                "list_null": args[0] is None or args[0] == 0,
                "count": int(args[1]),
                "flags": int(args[2]),
                "size_before": before,
                "size_after": int(size_ptr.contents.value),
                "return": result,
                "last_error": error,
            })
            return result

        def update(*args):
            result = bool(original_update(*args))
            error = int(ctypes.get_last_error())
            observations["update_proc_thread_attribute"] = {
                "attribute_list": int(ctypes.cast(args[0], ctypes.c_void_p).value or 0),
                "flags": int(args[1]),
                "attribute": int(args[2]),
                "value_pointer": int(ctypes.cast(args[3], ctypes.c_void_p).value or 0),
                "size": int(args[4]),
                "return": result,
                "last_error": error,
            }
            return result

        def create(*args):
            startup = ctypes.cast(args[8], ctypes.POINTER(adapter._STARTUPINFOEXW)).contents
            info = ctypes.cast(args[9], ctypes.POINTER(adapter._PROCESS_INFORMATION)).contents
            flags = int(args[5])
            observations["create_process_w"] = {
                "application": str(args[0]),
                "command_line": str(args[1].value) if args[1] else None,
                "b_inherit_handles": bool(args[4]),
                "creation_flags": flags,
                "create_suspended": bool(flags & adapter._CREATE_SUSPENDED),
                "extended_startupinfo_present": bool(flags & adapter._EXTENDED_STARTUPINFO_PRESENT),
                "startupinfoex_cb": int(startup.StartupInfo.cb),
                "startupinfoex_size": ctypes.sizeof(adapter._STARTUPINFOEXW),
                "startupinfow_size": ctypes.sizeof(adapter._STARTUPINFOW),
                "startupinfo_dwflags": int(startup.StartupInfo.dwFlags),
                "attribute_list_pointer": int(startup.lpAttributeList or 0),
                "stdin_handle": int(startup.StartupInfo.hStdInput or 0),
                "stdout_handle": int(startup.StartupInfo.hStdOutput or 0),
                "stderr_handle": int(startup.StartupInfo.hStdError or 0),
                "cwd": str(args[7]) if args[7] else None,
                "environment_supplied": bool(args[6]),
            }
            result = bool(original_create(*args))
            error = int(ctypes.get_last_error())
            observations["create_process_w"].update({
                "return": result,
                "last_error": error,
            })
            if result:
                observations["create_process_w"].update({
                    "process_handle": int(ctypes.cast(info.hProcess, ctypes.c_void_p).value or 0),
                    "thread_handle": int(ctypes.cast(info.hThread, ctypes.c_void_p).value or 0),
                    "pid": int(info.dwProcessId),
                })
            return result

        # Assign these Python callables to the per-call function locals used by
        # the original implementation via a private, temporary API proxy.
        class LocalApi:
            def __getattr__(self, name):
                if name == "InitializeProcThreadAttributeList":
                    return initialize
                if name == "UpdateProcThreadAttribute":
                    return update
                if name == "CreateProcessW":
                    return create
                return getattr(kernel32, name)

        original_kernel = adapter._kernel32
        adapter._kernel32 = LocalApi()
        try:
            return original_create_suspended(self)
        finally:
            adapter._kernel32 = original_kernel

    def capture_membership(self, process_handle, job_handle):
        in_job = adapter.wintypes.BOOL()
        result = bool(kernel32.IsProcessInJob(
            adapter.wintypes.HANDLE(process_handle),
            adapter.wintypes.HANDLE(job_handle),
            ctypes.byref(in_job),
        ))
        error = int(ctypes.get_last_error())
        observations["is_process_in_job"] = {
            "process_handle": int(ctypes.c_void_p(int(process_handle)).value or 0),
            "job_handle": int(ctypes.c_void_p(int(job_handle)).value or 0),
            "return": result,
            "last_error": error,
            "membership_output": bool(in_job.value),
        }
        if not result:
            raise adapter._win_error("IsProcessInJob(diagnostic)")
        return bool(in_job.value)

    adapter.WindowsProcessBackend._create_suspended_process = capture_create_suspended
    adapter._Win32JobApi.is_process_in_job = capture_membership

    backend = adapter.WindowsProcessBackend(
        executable=str(Path(sys.executable).resolve()),
        argv=("-c", "import time; time.sleep(8)"),
        cwd=str(tmp_path.resolve()),
    )
    try:
        try:
            identity = await backend.launch()
            observations["launch_result"] = "SUCCESS"
            observations["pid"] = int(identity.pid)
            await backend.terminate(identity)
            observations["termination_confirmed"] = bool(
                await backend.wait_exit(identity, timeout_sec=5.0)
            )
        except BaseException as exc:
            observations["launch_result"] = "FAIL"
            observations["exception_type"] = type(exc).__name__
            observations["exception"] = str(exc)
            cause = exc.__cause__
            observations["cause_type"] = type(cause).__name__ if cause else None
            observations["cause"] = str(cause) if cause else None
            if isinstance(cause, BaseExceptionGroup):
                observations["sub_exceptions"] = [
                    {"type":type(item).__name__,"message":str(item)}
                    for item in cause.exceptions
                ]
            # launch() rollback is fail-closed; no unverified child is resumed.
    finally:
        adapter.WindowsProcessBackend._create_suspended_process = original_create_suspended
        adapter._Win32JobApi.is_process_in_job = original_membership

    report = tmp_path / "g1_job_list_call_boundary.json"
    report.write_text(json.dumps(observations, indent=2), encoding="utf-8")
    assert "initialize_calls" in observations, json.dumps(observations, sort_keys=True)
    assert "update_proc_thread_attribute" in observations
    print("G1_JOB_LIST_CALL_BOUNDARY_REPORT=" + str(report))
    print(json.dumps(observations, indent=2))
