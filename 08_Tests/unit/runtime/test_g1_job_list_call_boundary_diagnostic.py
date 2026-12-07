from __future__ import annotations

import ctypes
import json
import os
import sys
from pathlib import Path

import pytest


@pytest.mark.asyncio
async def test_native_job_list_call_boundary_emits_diagnostic_report(tmp_path):
    """Diagnostic-only: record exact native API boundaries for Job List launch."""
    if os.name != "nt":
        pytest.skip("native Win32 call-boundary diagnostic")

    from ctypes import wintypes
    from ai_kiwoom_gateway.runtime import windows_storage_host_adapters as adapter

    _configure = adapter._configure_api
    _configure()
    assert adapter._kernel32 is not None
    kernel32 = adapter._kernel32

    observations: dict[str, object] = {}
    original_initialize = kernel32.InitializeProcThreadAttributeList
    original_update = kernel32.UpdateProcThreadAttribute
    original_create = kernel32.CreateProcessW
    original_is_in_job = kernel32.IsProcessInJob

    # ctypes function wrappers are patched only within this isolated test.
    def initialize(attribute_list, count, flags, size_ptr):
        before = int(size_ptr.contents.value)
        result = bool(original_initialize(attribute_list, count, flags, size_ptr))
        observations.setdefault("initialize_calls", []).append({
            "list_null": attribute_list is None or attribute_list == 0,
            "count": int(count),
            "flags": int(flags),
            "size_before": before,
            "size_after": int(size_ptr.contents.value),
            "return": result,
            "last_error": int(ctypes.get_last_error()),
        })
        return result

    def update(attribute_list, flags, attribute, value, size, previous, returned):
        result = bool(original_update(attribute_list, flags, attribute, value, size, previous, returned))
        observations["update_proc_thread_attribute"] = {
            "attribute_list": int(ctypes.cast(attribute_list, ctypes.c_void_p).value or 0),
            "flags": int(flags),
            "attribute": int(attribute),
            "value_pointer": int(ctypes.cast(value, ctypes.c_void_p).value or 0),
            "size": int(size),
            "return": result,
            "last_error": int(ctypes.get_last_error()),
        }
        return result

    def create(application, command, process_sa, thread_sa, inherit, flags,
               environment, cwd, startup_ptr, process_info_ptr):
        startup = ctypes.cast(startup_ptr, ctypes.POINTER(adapter._STARTUPINFOEXW)).contents
        info = ctypes.cast(process_info_ptr, ctypes.POINTER(adapter._PROCESS_INFORMATION)).contents
        observations["create_process_w"] = {
            "application": str(application),
            "command_line": str(command.value) if command else None,
            "b_inherit_handles": bool(inherit),
            "creation_flags": int(flags),
            "create_suspended": bool(int(flags) & adapter._CREATE_SUSPENDED),
            "extended_startupinfo_present": bool(int(flags) & adapter._EXTENDED_STARTUPINFO_PRESENT),
            "startupinfoex_cb": int(startup.StartupInfo.cb),
            "startupinfoex_size": ctypes.sizeof(adapter._STARTUPINFOEXW),
            "startupinfow_size": ctypes.sizeof(adapter._STARTUPINFOW),
            "startupinfo_dwflags": int(startup.StartupInfo.dwFlags),
            "attribute_list_pointer": int(startup.lpAttributeList or 0),
            "stdin_handle": int(startup.StartupInfo.hStdInput or 0),
            "stdout_handle": int(startup.StartupInfo.hStdOutput or 0),
            "stderr_handle": int(startup.StartupInfo.hStdError or 0),
            "cwd": str(cwd) if cwd else None,
            "environment_supplied": bool(environment),
        }
        result = bool(original_create(
            application, command, process_sa, thread_sa, inherit, flags,
            environment, cwd, startup_ptr, process_info_ptr
        ))
        observations["create_process_w"]["return"] = result
        observations["create_process_w"]["last_error"] = int(ctypes.get_last_error())
        if result:
            observations["create_process_w"]["process_handle"] = int(ctypes.cast(info.hProcess, ctypes.c_void_p).value or 0)
            observations["create_process_w"]["thread_handle"] = int(ctypes.cast(info.hThread, ctypes.c_void_p).value or 0)
            observations["create_process_w"]["pid"] = int(info.dwProcessId)
        return result

    def is_in_job(process, job, output):
        result = bool(original_is_in_job(process, job, output))
        observations["is_process_in_job"] = {
            "process_handle": int(ctypes.cast(process, ctypes.c_void_p).value or 0),
            "job_handle": int(ctypes.cast(job, ctypes.c_void_p).value or 0),
            "return": result,
            "last_error": int(ctypes.get_last_error()),
            "membership_output": bool(output.contents.value),
        }
        return result

    # Replace callables on this private WinDLL instance for this test only.
    kernel32.InitializeProcThreadAttributeList = initialize
    kernel32.UpdateProcThreadAttribute = update
    kernel32.CreateProcessW = create
    kernel32.IsProcessInJob = is_in_job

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
            # Do not leave a diagnostic child running.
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
            # Preserve a strict fail-closed boundary. launch() rolls back its
            # Job on failure; never attempt to resume an unverified child.
    finally:
        kernel32.InitializeProcThreadAttributeList = original_initialize
        kernel32.UpdateProcThreadAttribute = original_update
        kernel32.CreateProcessW = original_create
        kernel32.IsProcessInJob = original_is_in_job

    report = tmp_path / "g1_job_list_call_boundary.json"
    report.write_text(json.dumps(observations, indent=2), encoding="utf-8")
    assert "initialize_calls" in observations
    assert "update_proc_thread_attribute" in observations or "launch_result" in observations
    print("G1_JOB_LIST_CALL_BOUNDARY_REPORT=" + str(report))
    print(json.dumps(observations, indent=2))
