"""Windows admission lease for the single approved Storage DB Writer.

The lease uses a separate sidecar lock file, never the SQLite DB/WAL/SHM files.
It excludes other cooperating/admission-aware Storage Host instances by
holding a Win32 handle opened with FILE_SHARE_NONE for the lifetime of the
SQLite writer connection.

This is NOT an OS ACL boundary: a process that can write the directory and
ignores this protocol can still bypass it. Production admission additionally
requires a restrictive Storage-root ACL and a reviewed writer inventory.
"""
from __future__ import annotations

import ctypes
import os
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path

from ai_kiwoom_gateway.errors import StorageError

_GENERIC_READ = 0x80000000
_GENERIC_WRITE = 0x40000000
_OPEN_ALWAYS = 4
_FILE_ATTRIBUTE_NORMAL = 0x80
_FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
_FILE_ATTRIBUTE_DIRECTORY = 0x10
_FILE_ATTRIBUTE_REPARSE_POINT = 0x400
_INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
_ERROR_SHARING_VIOLATION = 32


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


@dataclass(frozen=True)
class StorageWriterAdmissionIdentity:
    volume_serial: int
    file_index: int


class WindowsStorageWriterAdmissionLease:
    """Own one exclusive admission-file handle until explicitly released."""

    def __init__(self, database_path: str | Path) -> None:
        if os.name != "nt":
            raise OSError("Storage Writer admission lease is Windows-only")
        database = Path(database_path)
        if not database.is_absolute():
            raise ValueError("database_path must be absolute")
        self.database_path = database
        self.lock_path = Path(str(database) + ".writer.lock")
        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._kernel32.CreateFileW.argtypes = [
            wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
            wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
        ]
        self._kernel32.CreateFileW.restype = wintypes.HANDLE
        self._kernel32.GetFileInformationByHandle.argtypes = [
            wintypes.HANDLE, ctypes.POINTER(_BY_HANDLE_FILE_INFORMATION)
        ]
        self._kernel32.GetFileInformationByHandle.restype = wintypes.BOOL
        self._kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        self._kernel32.CloseHandle.restype = wintypes.BOOL
        self._handle = None
        self.identity: StorageWriterAdmissionIdentity | None = None

    @property
    def acquired(self) -> bool:
        return self._handle is not None

    def acquire(self) -> "WindowsStorageWriterAdmissionLease":
        if self._handle is not None:
            raise StorageError("Storage Writer admission lease is already acquired")
        if not self.database_path.parent.is_dir():
            raise StorageError("Storage Writer admission directory must already exist")
        handle = self._kernel32.CreateFileW(
            str(self.lock_path),
            _GENERIC_READ | _GENERIC_WRITE,
            0,  # FILE_SHARE_NONE: second admission-aware process must fail closed.
            None,
            _OPEN_ALWAYS,
            _FILE_ATTRIBUTE_NORMAL | _FILE_FLAG_OPEN_REPARSE_POINT,
            None,
        )
        if handle == _INVALID_HANDLE_VALUE or handle is None:
            code = ctypes.get_last_error()
            if code == _ERROR_SHARING_VIOLATION:
                raise StorageError("another Storage Writer holds the admission lease") from ctypes.WinError(code)
            raise ctypes.WinError(code)
        try:
            info = _BY_HANDLE_FILE_INFORMATION()
            if not self._kernel32.GetFileInformationByHandle(handle, ctypes.byref(info)):
                raise ctypes.WinError(ctypes.get_last_error())
            attributes = int(info.dwFileAttributes)
            if attributes & (_FILE_ATTRIBUTE_DIRECTORY | _FILE_ATTRIBUTE_REPARSE_POINT):
                raise StorageError("Storage Writer admission path must be a regular non-reparse file")
            self.identity = StorageWriterAdmissionIdentity(
                volume_serial=int(info.dwVolumeSerialNumber),
                file_index=(int(info.nFileIndexHigh) << 32) | int(info.nFileIndexLow),
            )
            self._handle = handle
            return self
        except BaseException:
            if not self._kernel32.CloseHandle(handle):
                raise StorageError("failed to release rejected Storage Writer admission handle") from ctypes.WinError(ctypes.get_last_error())
            raise

    def release(self) -> None:
        if self._handle is None:
            return
        handle = self._handle
        if not self._kernel32.CloseHandle(handle):
            raise StorageError("failed to release Storage Writer admission lease") from ctypes.WinError(ctypes.get_last_error())
        self._handle = None
        self.identity = None

    def __enter__(self) -> "WindowsStorageWriterAdmissionLease":
        return self.acquire()

    def __exit__(self, exc_type, exc, tb) -> None:
        self.release()
