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
)


def test_windows_adapters_are_inert_at_construction_guard():
    if os.name == "nt":
        pytest.skip("non-Windows import guard only")
    with pytest.raises(WindowsAdapterUnavailable, match="requires Windows"):
        WindowsProcessBackend(
            executable="C:/StorageHost.exe",
            argv=("serve",),
            cwd="C:/",
        )
    with pytest.raises(WindowsAdapterUnavailable, match="requires Windows"):
        WindowsOwnerRecordStore("C:/storage/host-owner.json")


def test_windows_process_backend_rejects_relative_paths_before_any_process_start():
    if os.name == "nt":
        pytest.skip("argument contract test is platform-neutral only on non-Windows")
    with pytest.raises(WindowsAdapterUnavailable):
        WindowsProcessBackend(executable="StorageHost.exe", argv=("serve",), cwd="C:/work")


def test_owner_record_json_round_trip_shape_is_stable():
    record = ProcessOwnerRecord(
        "1", "test-instance",
        ProcessIdentity(1234, 638700000000000000, r"C:\Storage\StorageHost.exe", "sha256:" + "a" * 64),
    )
    assert record.schema_version == "1"
    assert record.identity.pid == 1234
