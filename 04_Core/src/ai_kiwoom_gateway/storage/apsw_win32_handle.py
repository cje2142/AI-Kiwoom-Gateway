"""Windows-only identity bridge for an APSW connection injected into Store/Allocator.

The helper obtains SQLite's own main-database HANDLE through the documented
SQLITE_FCNTL_WIN32_GET_HANDLE file-control operation. No pathname reopen and no
CPython private object-layout inspection are used.
"""
from __future__ import annotations

import ctypes
import os

import apsw


_INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value


def sqlite_main_db_handle(connection: apsw.Connection) -> int:
    """Return the live SQLite VFS main-db HANDLE on Windows."""
    if os.name != "nt":
        raise OSError("SQLite main database HANDLE proof is Windows-only")
    native_handle = ctypes.c_void_p()
    handled = connection.file_control(
        "main",
        apsw.SQLITE_FCNTL_WIN32_GET_HANDLE,
        ctypes.addressof(native_handle),
    )
    if handled is not True:
        raise RuntimeError("SQLite VFS did not handle SQLITE_FCNTL_WIN32_GET_HANDLE")
    handle = native_handle.value
    if handle in (None, 0, _INVALID_HANDLE_VALUE):
        raise RuntimeError("SQLite returned an invalid main database HANDLE")
    return int(handle)
