from __future__ import annotations

import os
from pathlib import Path

import pytest

from ai_kiwoom_gateway.runtime.windows_storage_host_adapters import (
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
