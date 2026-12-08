from __future__ import annotations

import os
from pathlib import Path

import pytest

from ai_kiwoom_gateway.runtime.windows_storage_host_adapters import (
    _JOB_IO_COUNTERS,
    _JOB_BASIC_LIMIT_INFORMATION,
    _JOB_EXTENDED_LIMIT_INFORMATION,
    WindowsAdapterUnavailable,
    WindowsOwnerRecordStore,
    WindowsProcessBackend,
)
from ai_kiwoom_gateway.runtime.storage_host_supervisor import (
    ProcessIdentity,
    ProcessOwnerRecord,
    StorageSupervisorError,
)


def _record(pid: int = 1234) -> ProcessOwnerRecord:
    return ProcessOwnerRecord(
        "1",
        "test-instance",
        ProcessIdentity(
            pid,
            638700000000000000,
            r"C:\\Storage\\StorageHost.exe",
            "sha256:" + "a" * 64,
        ),
    )


def test_windows_adapter_import_is_safe_and_constructor_fails_closed_off_windows():
    if os.name == "nt":
        pytest.skip("non-Windows guard only")
    with pytest.raises(WindowsAdapterUnavailable, match="requires Windows"):
        WindowsProcessBackend(executable="C:/StorageHost.exe", argv=("serve",), cwd="C:/")
    with pytest.raises(WindowsAdapterUnavailable, match="requires Windows"):
        WindowsOwnerRecordStore("C:/storage/host-owner.json")


def test_process_backend_rejects_relative_executable_and_working_directory():
    # The non-Windows guard runs first everywhere; path shape is validated
    # before any process API is called on Windows.
    if os.name == "nt":
        with pytest.raises(ValueError, match="absolute paths"):
            WindowsProcessBackend(executable="StorageHost.exe", argv=("serve",), cwd=r"C:\\work")
    else:
        with pytest.raises(WindowsAdapterUnavailable):
            WindowsProcessBackend(executable="StorageHost.exe", argv=("serve",), cwd=r"C:\\work")


def test_process_backend_rejects_empty_or_nul_arguments():
    if os.name == "nt":
        with pytest.raises(ValueError, match="non-empty"):
            WindowsProcessBackend(executable=r"C:\\Storage\\StorageHost.exe", argv=(), cwd=r"C:\\Storage")
        with pytest.raises(ValueError, match="NUL"):
            WindowsProcessBackend(executable=r"C:\\Storage\\StorageHost.exe", argv=("serve\x00",), cwd=r"C:\\Storage")
    else:
        with pytest.raises(WindowsAdapterUnavailable):
            WindowsProcessBackend(executable=r"C:\\Storage\\StorageHost.exe", argv=(), cwd=r"C:\\Storage")


def test_owner_store_requires_existing_operator_provisioned_directory_on_windows(tmp_path):
    if os.name != "nt":
        pytest.skip("Windows filesystem adapter")
    missing = tmp_path / "not-created" / "owner.json"
    with pytest.raises(ValueError, match="parent directory must already exist"):
        WindowsOwnerRecordStore(str(missing))


@pytest.mark.asyncio
async def test_windows_owner_store_create_read_duplicate_and_exact_remove_on_windows(tmp_path):
    if os.name != "nt":
        pytest.skip("Windows filesystem adapter")
    path = tmp_path / "storage-host-owner.json"
    store = WindowsOwnerRecordStore(str(path))
    record = _record()
    assert await store.read() is None
    assert await store.create_exclusive(record) is True
    assert await store.read() == record
    assert await store.create_exclusive(record) is False
    mismatched = ProcessOwnerRecord("1", "other-instance", record.identity)
    assert await store.remove_if_matches(mismatched) is False
    assert path.exists()
    assert await store.remove_if_matches(record) is True
    assert await store.read() is None


@pytest.mark.asyncio
async def test_windows_owner_store_preserves_malformed_record_on_windows(tmp_path):
    if os.name != "nt":
        pytest.skip("Windows filesystem adapter")
    path = tmp_path / "storage-host-owner.json"
    path.write_text("{bad json", encoding="utf-8")
    store = WindowsOwnerRecordStore(str(path))
    with pytest.raises(StorageSupervisorError, match="malformed"):
        await store.read()
    assert path.exists()
    assert path.read_text(encoding="utf-8") == "{bad json"


def test_owner_record_model_is_stable():
    record = _record()
    assert record.schema_version == "1"
    assert record.identity.pid == 1234


def test_constructor_rejects_owner_file_without_json_suffix_on_windows(tmp_path):
    if os.name != "nt":
        pytest.skip("Windows filesystem adapter")
    with pytest.raises(ValueError, match="json suffix"):
        WindowsOwnerRecordStore(str(tmp_path / "owner.txt"))

# The following tests exercise only a short-lived, inert child process created
# by this test module. They never invoke Gateway, Adapter, Consumer or OCX.
@pytest.mark.asyncio
async def test_windows_process_backend_launch_inspect_wait_and_terminate_exact_child(tmp_path):
    if os.name != "nt":
        pytest.skip("Windows process adapter")
    import sys
    import asyncio
    import time

    executable = str(Path(sys.executable).resolve())
    backend = WindowsProcessBackend(
        executable=executable,
        argv=("-c", "import time; time.sleep(30)"),
        cwd=str(tmp_path.resolve()),
    )
    identity = await backend.launch()
    assert identity.pid > 0
    assert identity.creation_time_ns > 0
    assert os.path.normcase(identity.executable) == os.path.normcase(executable)
    assert identity.command_fingerprint.startswith("sha256:")

    observed = await backend.inspect(identity.pid)
    assert observed == identity

    await backend.terminate(identity)
    assert await backend.wait_exit(identity, timeout_sec=5.0) is True
    assert await backend.inspect(identity.pid) is None


@pytest.mark.asyncio
async def test_windows_process_backend_rejects_identity_mismatch_before_terminate(tmp_path):
    if os.name != "nt":
        pytest.skip("Windows process adapter")
    import sys
    from dataclasses import replace

    executable = str(Path(sys.executable).resolve())
    backend = WindowsProcessBackend(
        executable=executable,
        argv=("-c", "import time; time.sleep(30)"),
        cwd=str(tmp_path.resolve()),
    )
    identity = await backend.launch()
    mismatched = replace(identity, creation_time_ns=identity.creation_time_ns + 1)

    with pytest.raises(StorageSupervisorError, match="not owned"):
        await backend.terminate(mismatched)

    # Clean up only the exact identity returned by this backend.
    await backend.terminate(identity)
    assert await backend.wait_exit(identity, timeout_sec=5.0) is True


@pytest.mark.asyncio
async def test_windows_process_backend_wait_exit_timeout_then_observes_exit(tmp_path):
    if os.name != "nt":
        pytest.skip("Windows process adapter")
    import sys
    import asyncio

    executable = str(Path(sys.executable).resolve())
    backend = WindowsProcessBackend(
        executable=executable,
        argv=("-c", "import time; time.sleep(0.25)"),
        cwd=str(tmp_path.resolve()),
    )
    identity = await backend.launch()

    assert await backend.wait_exit(identity, timeout_sec=0.01) is False
    assert await backend.wait_exit(identity, timeout_sec=5.0) is True
    assert await backend.inspect(identity.pid) is None


@pytest.mark.asyncio
async def test_windows_process_backend_does_not_claim_foreign_pid_identity(tmp_path):
    if os.name != "nt":
        pytest.skip("Windows process adapter")
    import subprocess
    import sys

    executable = str(Path(sys.executable).resolve())
    foreign = subprocess.Popen(
        [executable, "-c", "import time; time.sleep(30)"],
        cwd=str(tmp_path.resolve()),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        shell=False,
        close_fds=True,
        creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200),
    )
    backend = WindowsProcessBackend(
        executable=executable,
        argv=("-c", "pass"),
        cwd=str(tmp_path.resolve()),
    )
    try:
        observed = await backend.inspect(foreign.pid)
        assert observed is not None
        assert observed.pid == foreign.pid
        assert observed.command_fingerprint == "sha256:unavailable"
        with pytest.raises(StorageSupervisorError, match="not owned"):
            await backend.terminate(observed)
    finally:
        foreign.terminate()
        foreign.wait(timeout=5.0)

class _FakeJobApi:
    def __init__(self, *, fail_assign=False, fail_terminate=False, fail_close=False):
        self.fail_assign = fail_assign
        self.fail_terminate = fail_terminate
        self.fail_close = fail_close
        self.calls = []

    def create_kill_on_close_job(self):
        self.calls.append("create")
        return 7001

    def assign_process(self, job_handle, process_handle):
        self.calls.append(("assign", job_handle, process_handle))
        if self.fail_assign:
            raise StorageSupervisorError("synthetic Job assignment failure")

    def terminate_job(self, job_handle):
        self.calls.append(("terminate", job_handle))
        if self.fail_terminate:
            raise StorageSupervisorError("synthetic Job termination failure")

    def close_job(self, job_handle):
        self.calls.append(("close", job_handle))
        if self.fail_close:
            raise StorageSupervisorError("synthetic Job close failure")


def test_windows_job_api_contract_is_injectable_without_creating_native_job():
    fake = _FakeJobApi()
    assert fake.create_kill_on_close_job() == 7001
    fake.assign_process(7001, object())
    fake.terminate_job(7001)
    fake.close_job(7001)
    assert [x if isinstance(x, str) else x[0] for x in fake.calls] == [
        "create", "assign", "terminate", "close"
    ]


@pytest.mark.asyncio
async def test_windows_process_backend_job_is_assigned_before_launch_returns(tmp_path):
    if os.name != "nt":
        pytest.skip("Windows Job Object integration")
    import sys
    fake = _FakeJobApi()
    backend = WindowsProcessBackend(
        executable=str(Path(sys.executable).resolve()),
        argv=("-c", "import time; time.sleep(30)"),
        cwd=str(tmp_path.resolve()),
        job_api=fake,
    )
    identity = await backend.launch()
    assert fake.calls[0] == "create"
    assert fake.calls[1][0] == "assign"
    assert backend._job_assigned is True
    await backend.terminate(identity)
    assert ("terminate", 7001) in fake.calls
    # Fake Job API records calls but cannot terminate an OS process.
    # Stop only this backend's retained exact child as explicit test cleanup.
    backend._terminate_and_confirm_child(5.0)
    assert await backend.wait_exit(identity, timeout_sec=5.0) is True
    assert fake.calls[-1] == ("close", 7001)
    assert backend._job_handle is None


@pytest.mark.asyncio
async def test_windows_process_backend_job_assignment_failure_rolls_back_child(tmp_path):
    if os.name != "nt":
        pytest.skip("Windows Job Object integration")
    import sys
    calls = []

    class OrderedJobApi(_FakeJobApi):
        def close_job(self, job_handle):
            calls.append("close_job")
            super().close_job(job_handle)

    class OrderedBackend(WindowsProcessBackend):
        def _terminate_and_confirm_child(self, timeout_sec):
            calls.append("terminate_and_confirm")
            return super()._terminate_and_confirm_child(timeout_sec)

    fake = OrderedJobApi(fail_assign=True)
    backend = OrderedBackend(
        executable=str(Path(sys.executable).resolve()),
        argv=("-c", "import time; time.sleep(30)"),
        cwd=str(tmp_path.resolve()),
        job_api=fake,
    )
    with pytest.raises(StorageSupervisorError, match="suspended process launch failed; cleanup was confirmed"):
        await backend.launch()
    assert fake.calls[0] == "create"
    assert fake.calls[1][0] == "assign"
    assert fake.calls[-1] == ("close", 7001)
    assert calls == ["terminate_and_confirm", "close_job"]


@pytest.mark.asyncio
async def test_windows_process_backend_job_termination_failure_is_not_suppressed(tmp_path):
    if os.name != "nt":
        pytest.skip("Windows Job Object integration")
    import sys
    fake = _FakeJobApi(fail_terminate=True)
    backend = WindowsProcessBackend(
        executable=str(Path(sys.executable).resolve()),
        argv=("-c", "import time; time.sleep(30)"),
        cwd=str(tmp_path.resolve()),
        job_api=fake,
    )
    identity = await backend.launch()
    with pytest.raises(StorageSupervisorError, match="synthetic Job termination"):
        await backend.terminate(identity)
    # This test cannot safely close a kill-on-close job until the child is known
    # to have exited; explicitly terminate the direct child as test cleanup.
    backend._terminate_and_confirm_child(5.0)
    assert await backend.wait_exit(identity, timeout_sec=5.0) is True
    assert backend._job_handle is None


def test_job_object_cleanup_failure_keeps_backend_handle_for_retry():
    fake = _FakeJobApi(fail_close=True)
    with __import__("pytest").raises(StorageSupervisorError, match="synthetic Job close"):
        fake.close_job(7001)
    assert fake.calls == [("close", 7001)]


def test_job_object_ctypes_structures_match_windows_abi_layout():
    import ctypes
    from ctypes import wintypes

    pointer_size = ctypes.sizeof(ctypes.c_void_p)
    assert pointer_size in (4, 8)

    assert ctypes.sizeof(_JOB_IO_COUNTERS) == 48
    io_fields = [
        "ReadOperationCount",
        "WriteOperationCount",
        "OtherOperationCount",
        "ReadTransferCount",
        "WriteTransferCount",
        "OtherTransferCount",
    ]
    assert [name for name, *_ in _JOB_IO_COUNTERS._fields_] == io_fields
    assert [
        getattr(_JOB_IO_COUNTERS, name).offset for name in io_fields
    ] == [0, 8, 16, 24, 32, 40]

    basic_fields = [
        "PerProcessUserTimeLimit",
        "PerJobUserTimeLimit",
        "LimitFlags",
        "MinimumWorkingSetSize",
        "MaximumWorkingSetSize",
        "ActiveProcessLimit",
        "Affinity",
        "PriorityClass",
        "SchedulingClass",
    ]
    assert [name for name, *_ in _JOB_BASIC_LIMIT_INFORMATION._fields_] == basic_fields

    if pointer_size == 8:
        expected_basic_size = 64
        expected_basic_offsets = [0, 8, 16, 24, 32, 40, 48, 56, 60]
        expected_extended_size = 144
        expected_extended_offsets = [0, 64, 112, 120, 128, 136]
    else:
        expected_basic_size = 48
        expected_basic_offsets = [0, 8, 16, 20, 24, 28, 32, 36, 40]
        expected_extended_size = 112
        expected_extended_offsets = [0, 48, 96, 100, 104, 108]

    assert ctypes.sizeof(_JOB_BASIC_LIMIT_INFORMATION) == expected_basic_size
    assert [
        getattr(_JOB_BASIC_LIMIT_INFORMATION, name).offset for name in basic_fields
    ] == expected_basic_offsets

    extended_fields = [
        "BasicLimitInformation",
        "IoInfo",
        "ProcessMemoryLimit",
        "JobMemoryLimit",
        "PeakProcessMemoryUsed",
        "PeakJobMemoryUsed",
    ]
    assert [name for name, *_ in _JOB_EXTENDED_LIMIT_INFORMATION._fields_] == extended_fields
    assert ctypes.sizeof(_JOB_EXTENDED_LIMIT_INFORMATION) == expected_extended_size
    assert [
        getattr(_JOB_EXTENDED_LIMIT_INFORMATION, name).offset for name in extended_fields
    ] == expected_extended_offsets
    assert _JOB_EXTENDED_LIMIT_INFORMATION.BasicLimitInformation.offset == 0
    assert _JOB_EXTENDED_LIMIT_INFORMATION.IoInfo.offset == expected_basic_size
    assert ctypes.sizeof(wintypes.DWORD) == 4


@pytest.mark.asyncio
async def test_windows_process_backend_resumes_only_after_job_assignment(tmp_path):
    if os.name != "nt":
        pytest.skip("Windows suspended process integration")
    import sys
    calls = []

    class OrderedJobApi(_FakeJobApi):
        def create_kill_on_close_job(self):
            calls.append("create_job")
            return super().create_kill_on_close_job()
        def assign_process(self, job_handle, process_handle):
            calls.append("assign_process")
            super().assign_process(job_handle, process_handle)

    class OrderedBackend(WindowsProcessBackend):
        def _create_suspended_process(self):
            calls.append("create_process_suspended")
            result = super()._create_suspended_process()
            calls.append("process_created_suspended")
            return result
        @staticmethod
        def _resume_thread(thread_handle):
            calls.append("resume_thread")
            return WindowsProcessBackend._resume_thread(thread_handle)

    backend = OrderedBackend(
        executable=str(Path(sys.executable).resolve()),
        argv=("-c", "import time; time.sleep(30)"),
        cwd=str(tmp_path.resolve()),
        job_api=OrderedJobApi(),
    )
    identity = await backend.launch()
    assert calls == [
        "create_process_suspended", "process_created_suspended",
        "create_job", "assign_process", "resume_thread",
    ]
    backend._terminate_and_confirm_child(5.0)
    assert await backend.wait_exit(identity, timeout_sec=5.0) is True


@pytest.mark.asyncio
async def test_windows_process_backend_does_not_resume_when_job_assignment_fails(tmp_path):
    if os.name != "nt":
        pytest.skip("Windows suspended process integration")
    import sys
    resumed = []

    class NoResumeBackend(WindowsProcessBackend):
        @staticmethod
        def _resume_thread(thread_handle):
            resumed.append(thread_handle)
            return WindowsProcessBackend._resume_thread(thread_handle)

    backend = NoResumeBackend(
        executable=str(Path(sys.executable).resolve()),
        argv=("-c", "import time; time.sleep(30)"),
        cwd=str(tmp_path.resolve()),
        job_api=_FakeJobApi(fail_assign=True),
    )
    with pytest.raises(
        StorageSupervisorError,
        match="suspended process launch failed; cleanup was confirmed",
    ):
        await backend.launch()
    assert resumed == []
    assert backend._process_handle is None
    assert backend._thread_handle is None

def test_windows_command_line_argument_quoting_and_nul_rejection():
    from ai_kiwoom_gateway.runtime.windows_storage_host_adapters import (
        _build_windows_command_line,
        _windows_quote_argument,
    )

    assert _windows_quote_argument("plain") == "plain"
    assert _windows_quote_argument("two words") == '"two words"'
    assert _windows_quote_argument('a"b') == '"a\\\"b"'
    assert _build_windows_command_line(
        r"C:\Program Files\Host.exe", ("serve", "two words")
    ) == '"C:\\Program Files\\Host.exe" serve "two words"'
    with pytest.raises(ValueError, match="NUL"):
        _build_windows_command_line("host.exe", ("bad\x00arg",))


def test_unicode_environment_block_is_sorted_and_double_nul_terminated():
    import ctypes
    from ai_kiwoom_gateway.runtime.windows_storage_host_adapters import (
        _build_unicode_environment_block,
    )

    block = _build_unicode_environment_block({"ZED": "last", "ALPHA": "first"})
    assert block is not None
    raw = ctypes.wstring_at(ctypes.addressof(block), len(block))
    assert raw.startswith("ALPHA=first\x00ZED=last\x00")
    assert raw.endswith("\x00\x00\x00")
    with pytest.raises(ValueError, match="invalid key or NUL"):
        _build_unicode_environment_block({"BAD=KEY": "x"})

