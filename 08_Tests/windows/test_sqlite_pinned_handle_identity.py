"""Windows-only proof tests for pinned CREATE_NEW + sqlite3 pathname open.

These tests are intentionally not a production Store Factory. They verify the
Windows sharing-lock premise needed by a candidate same-object strategy:
while the CREATE_NEW handle remains open without FILE_SHARE_DELETE, the target
directory entry cannot be renamed/deleted, and sqlite3 can open the same path.

The stdlib sqlite3 API does not expose SQLite's underlying Win32 HANDLE. Thus
file-ID equality here compares the pinned HANDLE with a separately opened
HANDLE for the still-pinned pathname; it is not a direct inspection of
SQLite's private handle. Windows runtime execution is mandatory before this
strategy can be accepted.
"""
from __future__ import annotations

import ctypes
import os
import sqlite3
from ctypes import wintypes
from pathlib import Path
from tempfile import gettempdir
from uuid import uuid4

import pytest

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows file-handle proof only")

_GENERIC_READ = 0x80000000
_GENERIC_WRITE = 0x40000000
_FILE_READ_ATTRIBUTES = 0x0080
_CREATE_NEW = 1
_OPEN_EXISTING = 3
_FILE_ATTRIBUTE_NORMAL = 0x80
_FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
_FILE_SHARE_READ = 0x00000001
_FILE_SHARE_WRITE = 0x00000002
_FILE_SHARE_DELETE = 0x00000004
_INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value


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


@pytest.fixture
def kernel32():
    dll = ctypes.WinDLL("kernel32", use_last_error=True)
    dll.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
    ]
    dll.CreateFileW.restype = wintypes.HANDLE
    dll.GetFileInformationByHandle.argtypes = [
        wintypes.HANDLE, ctypes.POINTER(_BY_HANDLE_FILE_INFORMATION)
    ]
    dll.GetFileInformationByHandle.restype = wintypes.BOOL
    dll.CloseHandle.argtypes = [wintypes.HANDLE]
    dll.CloseHandle.restype = wintypes.BOOL
    return dll


def _handle_id(kernel32, handle) -> tuple[int, int]:
    info = _BY_HANDLE_FILE_INFORMATION()
    if not kernel32.GetFileInformationByHandle(handle, ctypes.byref(info)):
        raise ctypes.WinError(ctypes.get_last_error())
    index = (int(info.nFileIndexHigh) << 32) | int(info.nFileIndexLow)
    return int(info.dwVolumeSerialNumber), index


def _create(kernel32, path: Path, *, disposition: int, share: int, access: int):
    handle = kernel32.CreateFileW(
        str(path), access, share, None, disposition,
        _FILE_ATTRIBUTE_NORMAL | _FILE_FLAG_OPEN_REPARSE_POINT, None,
    )
    if handle == _INVALID_HANDLE_VALUE:
        raise ctypes.WinError(ctypes.get_last_error())
    return handle


def test_pinned_create_new_blocks_rename_delete_and_sqlite_opens_same_path(kernel32, tmp_path):
    target = Path(tmp_path) / f"pinned-{uuid4().hex}.sqlite3"
    renamed = target.with_name(target.name + ".renamed")

    # CREATE_NEW: exclusive creation, with delete sharing deliberately denied.
    pin = _create(
        kernel32, target, disposition=_CREATE_NEW,
        share=_FILE_SHARE_READ | _FILE_SHARE_WRITE,
        access=_GENERIC_READ | _GENERIC_WRITE,
    )
    connection = None
    path_probe = None
    try:
        pinned_id = _handle_id(kernel32, pin)

        # Both operations must fail while the pin is held. Do not weaken or
        # close the pin to make these calls pass.
        with pytest.raises(PermissionError):
            target.rename(renamed)
        with pytest.raises(PermissionError):
            target.unlink()

        # SQLite's bundled Windows VFS must be able to open this pathname
        # while the pin remains held. The file was created by CREATE_NEW.
        connection = sqlite3.connect(str(target), timeout=1)
        connection.execute("CREATE TABLE proof(value INTEGER NOT NULL)")
        connection.execute("INSERT INTO proof(value) VALUES (7)")
        connection.commit()
        assert connection.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert connection.execute("SELECT value FROM proof").fetchone() == (7,)

        # Open a second metadata handle to the same pathname while the pin
        # still blocks rename/delete. Its volume+file-index must match.
        path_probe = _create(
            kernel32, target, disposition=_OPEN_EXISTING,
            share=_FILE_SHARE_READ | _FILE_SHARE_WRITE | _FILE_SHARE_DELETE,
            access=_FILE_READ_ATTRIBUTES,
        )
        assert _handle_id(kernel32, path_probe) == pinned_id
        assert target.exists()
    finally:
        if connection is not None:
            connection.close()
        if path_probe is not None:
            kernel32.CloseHandle(path_probe)
        kernel32.CloseHandle(pin)

    # Cleanup after releasing all handles.
    target.unlink(missing_ok=True)
    assert not target.exists()


def test_existing_path_collision_never_truncates_or_replaces(kernel32, tmp_path):
    target = Path(tmp_path) / f"collision-{uuid4().hex}.sqlite3"
    original = b"keep-existing-bytes"
    target.write_bytes(original)
    with pytest.raises(OSError):
        _create(
            kernel32, target, disposition=_CREATE_NEW,
            share=_FILE_SHARE_READ | _FILE_SHARE_WRITE,
            access=_GENERIC_READ | _GENERIC_WRITE,
        )
    assert target.read_bytes() == original


def test_create_new_pin_is_cleaned_after_sqlite_open_failure(kernel32, tmp_path):
    target = Path(tmp_path) / f"failure-{uuid4().hex}.sqlite3"
    pin = _create(
        kernel32, target, disposition=_CREATE_NEW,
        share=_FILE_SHARE_READ | _FILE_SHARE_WRITE,
        access=_GENERIC_READ | _GENERIC_WRITE,
    )
    try:
        # A directory at the filename cannot be substituted while pinned;
        # malformed SQL is used as a deterministic post-open failure.
        connection = sqlite3.connect(str(target), timeout=1)
        try:
            with pytest.raises(sqlite3.OperationalError):
                connection.execute("THIS IS NOT SQL")
        finally:
            connection.close()
        assert target.exists()
    finally:
        kernel32.CloseHandle(pin)
    target.unlink(missing_ok=True)
    assert not target.exists()
