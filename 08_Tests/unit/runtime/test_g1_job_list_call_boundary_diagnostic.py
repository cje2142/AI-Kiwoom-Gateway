from __future__ import annotations

import os
from pathlib import Path

import pytest


def test_native_job_list_call_boundary_harness_source_is_available():
    """Static contract only; execution is performed as a standalone C++ process."""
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
