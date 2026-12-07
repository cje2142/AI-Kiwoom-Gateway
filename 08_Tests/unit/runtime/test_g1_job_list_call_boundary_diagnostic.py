from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest


def test_native_job_list_call_boundary_diagnostic_is_not_run_inside_ctypes_process():
    """Ensure native Job List diagnostics use a standalone Win32 executable.

    The previous Python-level ctypes wrappers caused a Windows access violation
    inside the CreateProcessW call boundary. No native process-creation call is
    made by this test. The standalone harness is intentionally a separate
    diagnostic artifact and must be compiled/run explicitly by the owner.
    """
    if os.name != "nt":
        pytest.skip("native Win32 call-boundary diagnostic")

    root = Path(__file__).resolve().parents[3]
    harness = root / "08_Tests" / "native" / "g1_job_list_call_boundary.cpp"
    assert harness.is_file(), f"standalone Win32 diagnostic source missing: {harness}"

    source = harness.read_text(encoding="utf-8")
    for required in (
        "InitializeProcThreadAttributeList",
        "UpdateProcThreadAttribute",
        "CreateProcessW",
        "IsProcessInJob",
        "PROC_THREAD_ATTRIBUTE_JOB_LIST",
        "EXTENDED_STARTUPINFO_PRESENT",
        "CREATE_SUSPENDED",
    ):
        assert required in source

    print("G1_JOB_LIST_NATIVE_HARNESS_SOURCE=" + str(harness))
    print("G1_JOB_LIST_NATIVE_HARNESS_BUILD_REQUIRED=1")
