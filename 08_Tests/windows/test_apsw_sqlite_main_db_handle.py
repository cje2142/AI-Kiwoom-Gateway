"""Synthetic-only APSW Windows main-database HANDLE identity prototype.

This test is intentionally standalone. It does not touch SQLiteStore, Runtime,
Writer, Consumer, Adapter, production paths, or existing databases.
"""
from __future__ import annotations

import ctypes
import os
from ctypes import wintypes
from pathlib import Path
from uuid import uuid4

import pytest

apsw = pytest.importorskip("apsw")

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows HANDLE identity proof only")

_CREATE_NEW = 1
_OPEN_EXISTING = 3
_GENERIC_READ = 0x80000000
_GENERIC_WRITE = 0x40000000
_FILE_READ_ATTRIBUTES = 0x0080
_FILE_ATTRIBUTE_NORMAL = 0x80
_FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
_FILE_SHARE_READ = 0x00000001
_FILE_SHARE_WRITE = 0x00000002
_FILE_SHARE_DELETE = 0x00000004
_INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
_FILE_ID_INFO_CLASS = 18


class _FILE_ID_128(ctypes.Structure):
    _fields_ = [("Identifier", ctypes.c_ubyte * 16)]


class _FILE_ID_INFO(ctypes.Structure):
    _fields_ = [
        ("VolumeSerialNumber", ctypes.c_ulonglong),
        ("FileId", _FILE_ID_128),
    ]


@pytest.fixture
def kernel32():
    dll = ctypes.WinDLL("kernel32", use_last_error=True)
    dll.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
    ]
    dll.CreateFileW.restype = wintypes.HANDLE
    dll.GetFileInformationByHandleEx.argtypes = [
        wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD
    ]
    dll.GetFileInformationByHandleEx.restype = wintypes.BOOL
    dll.CloseHandle.argtypes = [wintypes.HANDLE]
    dll.CloseHandle.restype = wintypes.BOOL
    return dll


def _open(kernel32, path: Path, *, access: int, share: int, disposition: int):
    handle = kernel32.CreateFileW(
        str(path), access, share, None, disposition,
        _FILE_ATTRIBUTE_NORMAL | _FILE_FLAG_OPEN_REPARSE_POINT, None,
    )
    if handle == _INVALID_HANDLE_VALUE:
        raise ctypes.WinError(ctypes.get_last_error())
    return handle


def _file_identity(kernel32, handle) -> tuple[int, bytes]:
    info = _FILE_ID_INFO()
    if not kernel32.GetFileInformationByHandleEx(
        handle, _FILE_ID_INFO_CLASS, ctypes.byref(info), ctypes.sizeof(info)
    ):
        raise ctypes.WinError(ctypes.get_last_error())
    return int(info.VolumeSerialNumber), bytes(info.FileId.Identifier)


def _sqlite_main_db_handle(connection):
    """Read APSW's documented file-control result; do not close the returned HANDLE."""
    value = connection.file_control("main", apsw.SQLITE_FCNTL_WIN32_GET_HANDLE)
    if value is None:
        raise AssertionError("APSW file_control returned no main DB HANDLE")
    if isinstance(value, int):
        handle = value
    elif hasattr(value, "value") and isinstance(value.value, int):
        handle = value.value
    else:
        raise AssertionError(
            f"unexpected APSW HANDLE result type: {type(value).__name__}"
        )
    if handle in (0, _INVALID_HANDLE_VALUE):
        raise AssertionError("APSW returned an invalid main DB HANDLE")
    return handle


def test_apsw_main_db_handle_matches_exclusive_create_reservation(kernel32, tmp_path):
    target = Path(tmp_path) / f"apsw-same-handle-{uuid4().hex}.sqlite3"

    # Reserve the exact new file and deny DELETE sharing while SQLite opens it.
    reservation = _open(
        kernel32,
        target,
        access=_GENERIC_READ | _GENERIC_WRITE,
        share=_FILE_SHARE_READ | _FILE_SHARE_WRITE,
        disposition=_CREATE_NEW,
    )
    connection = None
    try:
        reserved_identity = _file_identity(kernel32, reservation)

        # APSW opens its own SQLite connection on the pinned path.
        connection = apsw.Connection(str(target))
        sqlite_handle = _sqlite_main_db_handle(connection)
        sqlite_identity = _file_identity(kernel32, sqlite_handle)

        assert sqlite_identity == reserved_identity

        # Prove this is a usable SQLite connection while both handles are live.
        connection.execute("CREATE TABLE bridge_proof(value INTEGER NOT NULL)")
        connection.execute("INSERT INTO bridge_proof(value) VALUES (215)")
        rows = list(connection.execute("SELECT value FROM bridge_proof"))
        assert rows == [(215,)]
        assert list(connection.execute("PRAGMA integrity_check")) == [("ok",)]

        # Pin must continue preventing pathname replacement during the proof.
        renamed = target.with_name(target.name + ".renamed")
        with pytest.raises(PermissionError):
            target.rename(renamed)
        with pytest.raises(PermissionError):
            target.unlink()
    finally:
        if connection is not None:
            connection.close()
        if not kernel32.CloseHandle(reservation):
            raise ctypes.WinError(ctypes.get_last_error())

    # Reopen the synthetic DB only after all handles from this attempt closed.
    reopened = apsw.Connection(str(target))
    try:
        assert list(reopened.execute("SELECT value FROM bridge_proof")) == [(215,)]
        assert list(reopened.execute("PRAGMA integrity_check")) == [("ok",)]
    finally:
        reopened.close()
        target.unlink(missing_ok=True)
