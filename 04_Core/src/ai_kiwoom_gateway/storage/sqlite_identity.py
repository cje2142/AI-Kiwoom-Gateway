"""Physical identity for an already-open SQLite main database."""

from __future__ import annotations

import ctypes
import os
import sqlite3
from pathlib import Path


def _windows_file_identity(path: Path) -> tuple[int, int]:
    """Return (volume serial, 64-bit file index) using a shared read handle."""
    from ctypes import wintypes

    class _FileTime(ctypes.Structure):
        _fields_ = [
            ("low", wintypes.DWORD),
            ("high", wintypes.DWORD),
        ]

    class _ByHandleFileInformation(ctypes.Structure):
        _fields_ = [
            ("attributes", wintypes.DWORD),
            ("creation_time", _FileTime),
            ("last_access_time", _FileTime),
            ("last_write_time", _FileTime),
            ("volume_serial", wintypes.DWORD),
            ("file_size_high", wintypes.DWORD),
            ("file_size_low", wintypes.DWORD),
            ("number_of_links", wintypes.DWORD),
            ("file_index_high", wintypes.DWORD),
            ("file_index_low", wintypes.DWORD),
        ]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    create_file = kernel32.CreateFileW
    create_file.argtypes = (
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.LPVOID,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HANDLE,
    )
    create_file.restype = wintypes.HANDLE
    get_info = kernel32.GetFileInformationByHandle
    get_info.argtypes = (wintypes.HANDLE, ctypes.POINTER(_ByHandleFileInformation))
    get_info.restype = wintypes.BOOL
    close_handle = kernel32.CloseHandle
    close_handle.argtypes = (wintypes.HANDLE,)
    close_handle.restype = wintypes.BOOL

    # FILE_READ_ATTRIBUTES; share read/write/delete; OPEN_EXISTING.
    handle = create_file(str(path), 0x80, 0x1 | 0x2 | 0x4, None, 3, 0, None)
    invalid_handle = ctypes.c_void_p(-1).value
    if handle is None or handle == invalid_handle:
        raise OSError(ctypes.get_last_error(), "CreateFileW failed for SQLite main DB")
    try:
        info = _ByHandleFileInformation()
        if not get_info(handle, ctypes.byref(info)):
            raise OSError(
                ctypes.get_last_error(),
                "GetFileInformationByHandle failed for SQLite main DB",
            )
        file_index = (int(info.file_index_high) << 32) | int(info.file_index_low)
        return int(info.volume_serial), file_index
    finally:
        close_handle(handle)


def sqlite_main_file_identity(connection: sqlite3.Connection) -> dict[str, str]:
    """Identify the physical main DB used by an open SQLite connection.

    The database path is obtained from PRAGMA database_list on the supplied
    connection. The OS file identity is sampled while that connection remains
    open; on Windows this is volume serial + file index, not a path comparison.
    """
    rows = connection.execute("PRAGMA database_list").fetchall()
    main = next((row for row in rows if str(row[1]) == "main"), None)
    if main is None or not str(main[2] or "").strip():
        raise ValueError("SQLite main database must be a file-backed database")

    path = Path(str(main[2])).expanduser().resolve(strict=True)
    if not path.is_file():
        raise ValueError("SQLite main database path is not a regular file")

    if os.name == "nt":
        volume_serial, file_index = _windows_file_identity(path)
        method = "WINDOWS_VOLUME_SERIAL_FILE_INDEX"
    else:
        stat = path.stat()
        volume_serial, file_index = int(stat.st_dev), int(stat.st_ino)
        method = "POSIX_DEVICE_INODE"

    identity_key = f"{volume_serial:08X}:{file_index:016X}"
    return {
        "database_name": "main",
        "database_path": str(path),
        "identity_method": method,
        "volume_serial": f"{volume_serial:08X}",
        "file_index": f"{file_index:016X}",
        "identity_key": identity_key,
    }


def same_sqlite_file_identity(left: dict[str, str], right: dict[str, str]) -> bool:
    """Compare physical file identity; paths are deliberately not compared."""
    return (
        bool(left.get("identity_key"))
        and left.get("identity_key") == right.get("identity_key")
    )
