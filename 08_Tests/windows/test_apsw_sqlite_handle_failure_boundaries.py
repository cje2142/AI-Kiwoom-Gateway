"""Synthetic-only APSW Windows HANDLE failure-boundary tests.

These tests never open an operational database and never close a HANDLE owned
by APSW. Windows-only cases are skipped on non-Windows platforms.
"""
from __future__ import annotations

import ctypes
import os
from ctypes import wintypes
from pathlib import Path

import pytest

apsw = pytest.importorskip("apsw")
pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows HANDLE boundary tests only")

_CREATE_NEW = 1
_OPEN_EXISTING = 3
_GENERIC_READ = 0x80000000
_GENERIC_WRITE = 0x40000000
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


def _create_new(kernel32, path: Path):
    handle = kernel32.CreateFileW(
        str(path), _GENERIC_READ | _GENERIC_WRITE,
        _FILE_SHARE_READ | _FILE_SHARE_WRITE, None, _CREATE_NEW,
        _FILE_ATTRIBUTE_NORMAL | _FILE_FLAG_OPEN_REPARSE_POINT, None,
    )
    if handle == _INVALID_HANDLE_VALUE:
        raise ctypes.WinError(ctypes.get_last_error())
    return handle


def _identity(kernel32, handle) -> tuple[int, bytes]:
    info = _FILE_ID_INFO()
    if not kernel32.GetFileInformationByHandleEx(
        handle, _FILE_ID_INFO_CLASS, ctypes.byref(info), ctypes.sizeof(info)
    ):
        raise ctypes.WinError(ctypes.get_last_error())
    return int(info.VolumeSerialNumber), bytes(info.FileId.Identifier)


def _sqlite_handle(connection) -> int:
    output = ctypes.c_void_p()
    handled = connection.file_control(
        "main", apsw.SQLITE_FCNTL_WIN32_GET_HANDLE, ctypes.addressof(output)
    )
    if handled is not True:
        raise AssertionError("SQLite VFS did not handle WIN32_GET_HANDLE")
    if output.value in (None, 0, _INVALID_HANDLE_VALUE):
        raise AssertionError("SQLite returned an invalid main database HANDLE")
    return int(output.value)


def _close(kernel32, handle) -> None:
    if handle is not None and not kernel32.CloseHandle(handle):
        raise ctypes.WinError(ctypes.get_last_error())


def test_different_sqlite_database_handle_is_not_the_reserved_file(kernel32, tmp_path):
    reserved_path = tmp_path / "reserved.sqlite3"
    other_path = tmp_path / "other.sqlite3"
    reservation = _create_new(kernel32, reserved_path)
    other = None
    try:
        reserved_identity = _identity(kernel32, reservation)
        other = apsw.Connection(str(other_path))
        other_identity = _identity(kernel32, _sqlite_handle(other))
        assert other_identity != reserved_identity
    finally:
        if other is not None:
            other.close()
        _close(kernel32, reservation)


def test_create_new_collision_preserves_existing_bytes(kernel32, tmp_path):
    target = tmp_path / "existing.sqlite3"
    original = b"synthetic-existing-file-must-not-be-truncated"
    target.write_bytes(original)

    with pytest.raises(OSError):
        _create_new(kernel32, target)

    assert target.read_bytes() == original


def test_unsupported_file_control_is_fail_closed(kernel32, tmp_path):
    target = tmp_path / "unsupported-control.sqlite3"
    connection = apsw.Connection(str(target))
    try:
        # SQLite reserves 0-100 for core file controls; this deliberately
        # unknown operation must not be treated as a valid HANDLE result.
        handled = connection.file_control("main", 0x7FFFFFFF, 0)
        assert handled is False
        with pytest.raises(AssertionError, match="did not handle"):
            _assert_file_control_success(handled)
    finally:
        connection.close()


def _assert_file_control_success(handled: bool) -> None:
    if handled is not True:
        raise AssertionError("SQLite VFS did not handle WIN32_GET_HANDLE")


def test_closed_connection_does_not_yield_a_live_handle(kernel32, tmp_path):
    target = tmp_path / "closed-connection.sqlite3"
    connection = apsw.Connection(str(target))
    handle = _sqlite_handle(connection)
    connection.close()

    # Windows closes the SQLite-owned HANDLE with its connection. Querying the
    # stale numeric value must fail; the test deliberately does not CloseHandle.
    info = _FILE_ID_INFO()
    ok = kernel32.GetFileInformationByHandleEx(
        handle, _FILE_ID_INFO_CLASS, ctypes.byref(info), ctypes.sizeof(info)
    )
    assert not ok
