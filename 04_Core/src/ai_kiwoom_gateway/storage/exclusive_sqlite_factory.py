"""Fail-closed Windows exclusive SQLite Store creation boundary.

Only a new, absent target may be created here. Existing database attachment is
separately gated and deliberately unsupported (Gate A).

The CREATE_NEW handle is retained without FILE_SHARE_DELETE while the standard
SQLite Windows VFS opens the same pathname. This pins the directory entry
against rename/delete for the entire pathname-open window. A second Win32
metadata handle is then compared with the pin by volume serial + file index.
The stdlib sqlite3 API does not expose SQLite's private HANDLE, so this is a
reviewed pathname-pinning strategy, not a direct private-handle comparison.
"""
from __future__ import annotations

import ctypes
import os
import sqlite3
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path

from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore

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
_ERROR_FILE_EXISTS = 80
_ERROR_ALREADY_EXISTS = 183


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
class ApprovedNewDatabaseTarget:
    """Immutable approval record; it is not an unforgeable security token."""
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
    """Create and open one brand-new database while its pathname is pinned."""

    def __init__(self, *, inspector=None) -> None:
        if os.name != "nt":
            raise OSError("WindowsExclusiveDatabaseCreator requires Windows")
        from ai_kiwoom_gateway.runtime.windows_storage_inspector import (
            create_windows_inspector,
        )

        self._inspector = inspector or create_windows_inspector()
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

    def _open_handle(
        self, path: Path, *, access: int, share: int, disposition: int
    ):
        handle = self._kernel32.CreateFileW(
            str(path), access, share, None, disposition,
            _FILE_ATTRIBUTE_NORMAL | _FILE_FLAG_OPEN_REPARSE_POINT, None,
        )
        if handle == _INVALID_HANDLE_VALUE:
            error = ctypes.get_last_error()
            if disposition == _CREATE_NEW and error in (_ERROR_FILE_EXISTS, _ERROR_ALREADY_EXISTS):
                raise FileExistsError(error, "database target already exists; refusing overwrite", str(path))
            raise ctypes.WinError(error)
        return handle

    def _file_id(self, handle) -> tuple[int, int]:
        info = _BY_HANDLE_FILE_INFORMATION()
        if not self._kernel32.GetFileInformationByHandle(handle, ctypes.byref(info)):
            raise ctypes.WinError(ctypes.get_last_error())
        index = (int(info.nFileIndexHigh) << 32) | int(info.nFileIndexLow)
        return int(info.dwVolumeSerialNumber), index

    def _close_handle(self, handle) -> None:
        if handle is not None and not self._kernel32.CloseHandle(handle):
            raise ctypes.WinError(ctypes.get_last_error())

    def _validate_target(self, target: ApprovedNewDatabaseTarget) -> Path:
        if not isinstance(target, ApprovedNewDatabaseTarget):
            raise StorageError("an ApprovedNewDatabaseTarget approval record is required")
        path = Path(target.canonical_path)
        if not path.is_absolute():
            raise StorageError("database target must be absolute")
        if not path.parent.is_dir():
            raise StorageError("database parent directory must already exist")
        actual_volume = self._inspector.volume_identity(str(path.parent))
        if actual_volume.casefold() != target.approved_volume_identity.casefold():
            raise StorageError("database target volume does not match approved volume identity")

        # Re-check every existing component from drive root through parent.
        current = Path(path.anchor)
        for component in path.parent.parts[1:]:
            current = current / component
            if self._inspector.exists(str(current)) and self._inspector.is_reparse_point(str(current)):
                raise StorageError(f"reparse-point parent component is forbidden: {current}")
        if self._inspector.exists(str(path)):
            raise FileExistsError("database target already exists; Gate A is required")
        return path

    def create_new_store(
        self,
        target: ApprovedNewDatabaseTarget,
        *,
        timeout: float = 5.0,
        metrics=None,
    ) -> SQLiteStore:
        """Create only an absent DB and return its single SQLiteStore owner.

        The parent directory must already exist. The method does not create
        schema, WAL/SHM, directories, checkpoints, or operational activation.
        On every failure it closes SQLite and the pin before removing only the
        file created by this call. If cleanup cannot be proven, it fails closed
        and leaves the file for manual inspection.
        """
        if timeout < 0:
            raise ValueError("timeout must be non-negative")
        path = self._validate_target(target)
        pin = None
        probe = None
        connection = None
        store = None
        created = False
        try:
            # Deny DELETE sharing to pin the newly created directory entry.
            pin = self._open_handle(
                path,
                access=_GENERIC_READ | _GENERIC_WRITE,
                share=_FILE_SHARE_READ | _FILE_SHARE_WRITE,
                disposition=_CREATE_NEW,
            )
            created = True
            pinned_id = self._file_id(pin)

            # SQLite opens by path; the pin remains alive until it has opened.
            connection = sqlite3.connect(str(path), timeout=timeout)
            connection.row_factory = sqlite3.Row

            # Probe the same pinned path via Win32 and compare stable file ID.
            probe = self._open_handle(
                path,
                access=_FILE_READ_ATTRIBUTES,
                share=_FILE_SHARE_READ | _FILE_SHARE_WRITE | _FILE_SHARE_DELETE,
                disposition=_OPEN_EXISTING,
            )
            if self._file_id(probe) != pinned_id:
                raise StorageError("SQLite pathname target identity could not be revalidated")

            # Close metadata probe and pin only after SQLite opened and the
            # still-pinned path's identity was revalidated.
            self._close_handle(probe)
            probe = None
            self._close_handle(pin)
            pin = None

            store = SQLiteStore(connection, metrics=metrics)
            connection = None
            return store
        except Exception as exc:
            if connection is not None:
                try:
                    connection.close()
                except Exception:
                    pass
            close_errors = []
            for handle in (probe, pin):
                if handle is not None:
                    try:
                        self._close_handle(handle)
                    except Exception as close_exc:
                        close_errors.append(close_exc)
            if created and not close_errors:
                try:
                    # Do not delete a file unless all handles created here
                    # have closed and the path is still present.
                    if path.exists():
                        path.unlink()
                except OSError as cleanup_exc:
                    raise StorageError(
                        "new database creation failed and safe cleanup was not possible; manual inspection required"
                    ) from cleanup_exc
            if close_errors:
                raise StorageError(
                    "database creation failed and a Win32 handle could not be closed; manual inspection required"
                ) from close_errors[0]
            if isinstance(exc, (FileExistsError, ValueError, StorageError)):
                raise
            raise StorageError("failed to create a new exclusive SQLite Store") from exc


def open_approved_existing_database(*_args, **_kwargs):
    """Existing DB attach is deliberately unavailable pending Gate A evidence."""
    raise StorageError("existing database attachment requires a separately reviewed Gate A implementation")
