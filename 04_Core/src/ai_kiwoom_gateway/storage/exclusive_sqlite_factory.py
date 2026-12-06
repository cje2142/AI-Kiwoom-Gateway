"""Windows-only exclusive-create boundary for a future Storage SQLite file.

This module intentionally does not connect SQLite to a newly created file.
Python sqlite3.connect(path) cannot consume the CREATE_NEW file handle directly;
releasing a reservation and reopening by pathname would reintroduce a TOCTOU
race. Until a native same-handle SQLite bridge is reviewed, creation fails closed.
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
_CREATE_NEW = 1
_FILE_ATTRIBUTE_NORMAL = 0x80
_FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
_FILE_SHARE_READ = 0x00000001
_FILE_SHARE_WRITE = 0x00000002
_FILE_SHARE_DELETE = 0x00000004
_INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value


@dataclass(frozen=True)
class ApprovedNewDatabaseTarget:
    """Capability issued only after independent path/Gate approval."""
    canonical_path: str
    approved_volume_identity: str
    environment: str
    authorization_id: str

    def __post_init__(self) -> None:
        if not self.canonical_path or not self.approved_volume_identity or not self.authorization_id:
            raise ValueError("approved database capability fields are required")
        if self.environment not in {"SYNTHETIC", "VALIDATION", "PRODUCTION"}:
            raise ValueError("environment must be explicit")


class WindowsExclusiveDatabaseCreator:
    """Prove exclusive path reservation; does not initialize or open SQLite."""

    def __init__(self) -> None:
        if os.name != "nt":
            raise OSError("WindowsExclusiveDatabaseCreator requires Windows")
        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._kernel32.CreateFileW.argtypes = [
            wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
            wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
        ]
        self._kernel32.CreateFileW.restype = wintypes.HANDLE
        self._kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        self._kernel32.CloseHandle.restype = wintypes.BOOL

    def reserve_new_file(self, target: ApprovedNewDatabaseTarget) -> None:
        """Fail on any existing file; always refuse after reservation.

        The CREATE_NEW call is race-safe as a reservation primitive. It does
        not itself provide a safe SQLite same-handle connection, so this
        method removes the empty reservation and raises UNSUPPORTED. It must
        never be followed by sqlite3.connect(target.canonical_path).
        """
        if not isinstance(target, ApprovedNewDatabaseTarget):
            raise StorageError("a validated ApprovedNewDatabaseTarget capability is required")
        path = Path(target.canonical_path)
        if not path.is_absolute():
            raise StorageError("database target must be absolute")
        handle = self._kernel32.CreateFileW(
            str(path), _GENERIC_READ | _GENERIC_WRITE,
            _FILE_SHARE_READ | _FILE_SHARE_WRITE | _FILE_SHARE_DELETE,
            None, _CREATE_NEW, _FILE_ATTRIBUTE_NORMAL | _FILE_FLAG_OPEN_REPARSE_POINT, None,
        )
        if handle == _INVALID_HANDLE_VALUE:
            error = ctypes.get_last_error()
            if error in (80, 183):
                raise FileExistsError(error, "database target already exists; refusing overwrite", str(path))
            raise ctypes.WinError(error)
        close_ok = self._kernel32.CloseHandle(handle)
        if not close_ok:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            os.unlink(path)
        except OSError as exc:
            raise StorageError("exclusive reservation cleanup failed; manual inspection required") from exc
        raise StorageError(
            "UNSUPPORTED: CREATE_NEW reservation cannot be safely rebound to Python sqlite3; "
            "a reviewed native same-handle SQLite bridge is required"
        )


def open_approved_existing_database(*_args, **_kwargs):
    """Existing DB attach is deliberately unavailable pending Gate A evidence."""
    raise StorageError("existing database attachment requires a separately reviewed Gate A implementation")
