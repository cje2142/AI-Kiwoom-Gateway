"""Physical identity obtained from an already-open APSW SQLite connection."""
from __future__ import annotations

import ctypes
import os
from collections.abc import Iterator, Mapping
from pathlib import Path
from types import MappingProxyType

import apsw


WINDOWS_HANDLE_IDENTITY_METHOD = "WINDOWS_SQLITE_OPEN_HANDLE_VOLUME_SERIAL_FILE_INDEX"
_VERIFICATION_TOKEN = object()


class VerifiedDatabaseIdentity(Mapping[str, str]):
    """Identity created only after Writer-manifest signature verification."""

    __slots__ = ("_values",)

    def __init__(self, values: Mapping[str, str], *, _token: object) -> None:
        if _token is not _VERIFICATION_TOKEN:
            raise TypeError("VerifiedDatabaseIdentity must come from manifest verification")
        self._values = MappingProxyType(dict(values))

    def __getitem__(self, key: str) -> str:
        return self._values[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self._values)

    def __len__(self) -> int:
        return len(self._values)


def _verified_database_identity(values: Mapping[str, str]) -> VerifiedDatabaseIdentity:
    return VerifiedDatabaseIdentity(values, _token=_VERIFICATION_TOKEN)


def _windows_open_handle_identity(connection: apsw.Connection) -> tuple[int, int]:
    """Read identity from SQLite's borrowed main-file HANDLE; never close it."""
    from ctypes import wintypes

    if connection.open_vfs != "win32":
        raise OSError("SQLite main connection is not using the supported win32 VFS")

    handle_out = ctypes.c_void_p()
    supported = connection.file_control(
        "main",
        apsw.SQLITE_FCNTL_WIN32_GET_HANDLE,
        ctypes.addressof(handle_out),
    )
    if not supported or not handle_out.value:
        raise OSError("SQLite VFS did not provide the main database HANDLE")

    class _FileTime(ctypes.Structure):
        _fields_ = [("low", wintypes.DWORD), ("high", wintypes.DWORD)]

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
    get_info = kernel32.GetFileInformationByHandle
    get_info.argtypes = (wintypes.HANDLE, ctypes.POINTER(_ByHandleFileInformation))
    get_info.restype = wintypes.BOOL
    info = _ByHandleFileInformation()
    borrowed_handle = wintypes.HANDLE(handle_out.value)
    if not get_info(borrowed_handle, ctypes.byref(info)):
        raise OSError(ctypes.get_last_error(), "GetFileInformationByHandle failed")
    index = (int(info.file_index_high) << 32) | int(info.file_index_low)
    return int(info.volume_serial), index


def sqlite_main_file_identity(connection: apsw.Connection) -> dict[str, str]:
    """Identify the main file from the SQLite connection's own open handle.

    Non-Windows platforms fail closed because APSW exposes no portable OS-file
    descriptor API for the VFS-owned handle. The returned canonical path is
    descriptive only; the physical identity is read from the borrowed HANDLE.
    """
    if not isinstance(connection, apsw.Connection):
        raise TypeError("SQLite handle identity requires an APSW Connection")
    filename = connection.filename
    if not filename or filename == ":memory:":
        raise ValueError("SQLite main database must be a file-backed database")
    if os.name != "nt":
        raise NotImplementedError(
            "actual SQLite OS-handle identity is unsupported on this platform"
        )

    path = Path(filename).expanduser().resolve(strict=False)
    volume_serial, file_index = _windows_open_handle_identity(connection)
    identity = f"{volume_serial:08X}:{file_index:016X}"
    return {
        "database_name": "main",
        "database_path": str(path),
        "identity_method": WINDOWS_HANDLE_IDENTITY_METHOD,
        "volume_serial": f"{volume_serial:08X}",
        "file_index": f"{file_index:016X}",
        "identity_key": identity,
    }


def same_sqlite_file_identity(left: Mapping[str, str], right: Mapping[str, str]) -> bool:
    """Compare complete physical identities, never only canonical path strings."""
    required = (
        "database_name", "identity_method", "volume_serial", "file_index", "identity_key"
    )
    if any(
        not isinstance(identity.get(key), str) or not identity[key]
        for identity in (left, right)
        for key in required
    ):
        return False
    if left["database_name"] != "main" or right["database_name"] != "main":
        return False
    if left["identity_method"] != right["identity_method"]:
        return False
    return (
        left["volume_serial"] == right["volume_serial"]
        and left["file_index"] == right["file_index"]
        and left["identity_key"] == right["identity_key"]
        and left["identity_key"] == f"{left['volume_serial']}:{left['file_index']}"
    )
