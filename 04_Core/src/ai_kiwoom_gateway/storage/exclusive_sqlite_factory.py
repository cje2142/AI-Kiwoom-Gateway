"""Fail-closed Windows exclusive creation of a new APSW-backed Store.

New database creation and existing database attachment use separate explicit
targets. Existing attachment is available only with explicit Gate A evidence,
an existing-only SQLite open (no CREATE flag), integrity/schema validation,
and a SQLite-main-DB HANDLE identity match. Mutable DB bytes are not pinned.
The Runtime remains the sole owner of the returned Store connection.
"""
from __future__ import annotations

import ctypes
import hashlib
import os
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import apsw

from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.storage.apsw_adapter import APSWConnectionAdapter
from ai_kiwoom_gateway.storage.apsw_win32_handle import sqlite_main_db_handle
from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore
from ai_kiwoom_gateway.storage.writer_admission_lease import (
    WindowsStorageWriterAdmissionLease,
)

_GENERIC_READ = 0x80000000
_GENERIC_WRITE = 0x40000000
_CREATE_NEW = 1
_OPEN_EXISTING = 3
_FILE_ATTRIBUTE_NORMAL = 0x80
_FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
_FILE_ATTRIBUTE_DIRECTORY = 0x10
_FILE_ATTRIBUTE_REPARSE_POINT = 0x400
_FILE_SHARE_READ = 0x00000001
_FILE_SHARE_WRITE = 0x00000002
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
    """Explicitly approved new DB target; not an unforgeable authorization token."""

    canonical_path: str
    approved_volume_identity: str
    environment: str
    authorization_id: str

    def __post_init__(self) -> None:
        if not all((self.canonical_path, self.approved_volume_identity, self.authorization_id)):
            raise ValueError("approved database target fields are required")
        if self.environment not in {"SYNTHETIC", "VALIDATION", "PRODUCTION"}:
            raise ValueError("environment must be explicit")


@dataclass(frozen=True)
class ApprovedExistingDatabaseTarget:
    """Exact existing DB path, volume and schema with explicit Gate A evidence."""

    canonical_path: str
    approved_volume_identity: str
    environment: str
    database_open_authorization_id: str
    schema_version: str

    def __post_init__(self) -> None:
        if not all((
            self.canonical_path,
            self.approved_volume_identity,
            self.database_open_authorization_id,
        )):
            raise ValueError("existing DB Gate A fields are required")
        if self.environment not in {"SYNTHETIC", "VALIDATION", "PRODUCTION"}:
            raise ValueError("environment must be explicit")
        if self.schema_version != "0.2":
            raise ValueError("existing DB schema version must be 0.2")


@dataclass
class APSWStorageResources:
    """One connection and admission-lease owner for Store/Allocator facades."""

    connection: APSWConnectionAdapter
    store: SQLiteStore
    allocator: StoreSequenceAllocator
    admission_lease: Any | None = None

    def close(self) -> None:
        self.connection.close()
        lease = self.admission_lease
        if lease is not None:
            lease.release()
            self.admission_lease = None


class WindowsExclusiveAPSWDatabaseFactory:
    """Create a new DB and prove SQLite's actual HANDLE matches CREATE_NEW."""

    def __init__(self, *, inspector: Any = None) -> None:
        if os.name != "nt":
            raise OSError("WindowsExclusiveAPSWDatabaseFactory requires Windows")
        from ai_kiwoom_gateway.runtime.windows_storage_inspector import create_windows_inspector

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

    def _create_reservation(self, path: Path):
        handle = self._kernel32.CreateFileW(
            str(path), _GENERIC_READ | _GENERIC_WRITE,
            _FILE_SHARE_READ | _FILE_SHARE_WRITE, None, _CREATE_NEW,
            _FILE_ATTRIBUTE_NORMAL | _FILE_FLAG_OPEN_REPARSE_POINT, None,
        )
        if handle == _INVALID_HANDLE_VALUE:
            code = ctypes.get_last_error()
            if code in (_ERROR_FILE_EXISTS, _ERROR_ALREADY_EXISTS):
                raise FileExistsError(code, "database already exists; refusing attachment", str(path))
            raise ctypes.WinError(code)
        return handle

    def _open_existing_reservation(self, path: Path):
        handle = self._kernel32.CreateFileW(
            str(path), _GENERIC_READ | _GENERIC_WRITE,
            _FILE_SHARE_READ | _FILE_SHARE_WRITE, None, _OPEN_EXISTING,
            _FILE_ATTRIBUTE_NORMAL | _FILE_FLAG_OPEN_REPARSE_POINT, None,
        )
        if handle == _INVALID_HANDLE_VALUE:
            raise ctypes.WinError(ctypes.get_last_error())
        return handle

    def _file_identity(self, handle) -> tuple[int, int]:
        info = _BY_HANDLE_FILE_INFORMATION()
        if not self._kernel32.GetFileInformationByHandle(handle, ctypes.byref(info)):
            raise ctypes.WinError(ctypes.get_last_error())
        file_id = (int(info.nFileIndexHigh) << 32) | int(info.nFileIndexLow)
        return int(info.dwVolumeSerialNumber), file_id

    def _close_reservation(self, handle) -> None:
        if handle is not None and not self._kernel32.CloseHandle(handle):
            raise ctypes.WinError(ctypes.get_last_error())

    def _validate_target(self, target: ApprovedNewDatabaseTarget) -> Path:
        if not isinstance(target, ApprovedNewDatabaseTarget):
            raise StorageError("explicit ApprovedNewDatabaseTarget required")
        path = Path(target.canonical_path)
        if not path.is_absolute() or not path.parent.is_dir():
            raise StorageError("absolute DB path with an existing parent directory is required")
        volume = self._inspector.volume_identity(str(path.parent))
        if volume.casefold() != target.approved_volume_identity.casefold():
            raise StorageError("database volume does not match approved volume identity")
        current = Path(path.anchor)
        for part in path.parent.parts[1:]:
            current = current / part
            if self._inspector.exists(str(current)) and self._inspector.is_reparse_point(str(current)):
                raise StorageError(f"reparse-point parent is forbidden: {current}")
        if self._inspector.exists(str(path)):
            raise FileExistsError("database already exists; Gate A attachment is unavailable")
        return path

    def _validate_existing_target(self, target: ApprovedExistingDatabaseTarget) -> Path:
        if not isinstance(target, ApprovedExistingDatabaseTarget):
            raise StorageError("explicit ApprovedExistingDatabaseTarget required")
        path = Path(target.canonical_path)
        if not path.is_absolute() or not path.parent.is_dir() or not path.is_file():
            raise StorageError("existing DB and its parent directory must exist")
        volume = self._inspector.volume_identity(str(path.parent))
        if volume.casefold() != target.approved_volume_identity.casefold():
            raise StorageError("existing database volume does not match approved volume identity")
        current = Path(path.anchor)
        for part in path.parts[1:]:
            current = current / part
            if self._inspector.exists(str(current)) and self._inspector.is_reparse_point(str(current)):
                raise StorageError(f"reparse-point path is forbidden: {current}")
        if self._inspector.is_reparse_point(str(path)):
            raise StorageError("existing database cannot be a reparse point")
        return path

    def _file_attributes(self, handle) -> int:
        info = _BY_HANDLE_FILE_INFORMATION()
        if not self._kernel32.GetFileInformationByHandle(handle, ctypes.byref(info)):
            raise ctypes.WinError(ctypes.get_last_error())
        return int(info.dwFileAttributes)

    def open_existing_store(self, target: ApprovedExistingDatabaseTarget, *, timeout: float = 5.0) -> SQLiteStore:
        """Open one existing Gate A DB without CREATE and bind its SQLite HANDLE."""
        if timeout < 0:
            raise ValueError("timeout must be non-negative")
        path = self._validate_existing_target(target)
        admission_lease = WindowsStorageWriterAdmissionLease(path).acquire()
        reservation = None
        adapter = None
        transfer_lease = False
        try:
            # This path reservation is short-lived and binds the SQLite VFS
            # HANDLE to the approved DB file. The separate admission lease
            # remains held for the entire Store lifetime.
            # OPEN_EXISTING and omission of FILE_SHARE_DELETE prevent path
            # replacement while the SQLite handle is opened and compared.
            reservation = self._open_existing_reservation(path)
            attributes = self._file_attributes(reservation)
            if attributes & (_FILE_ATTRIBUTE_REPARSE_POINT | _FILE_ATTRIBUTE_DIRECTORY):
                raise StorageError("existing DB HANDLE is not a regular non-reparse file")
            reserved_identity = self._file_identity(reservation)
            raw = apsw.Connection(
                str(path),
                flags=apsw.SQLITE_OPEN_READWRITE,
            )
            adapter = APSWConnectionAdapter(raw)
            adapter.set_busy_timeout(int(timeout * 1000))
            sqlite_identity = self._file_identity(sqlite_main_db_handle(raw))
            if sqlite_identity != reserved_identity:
                raise StorageError("SQLite-owned main DB HANDLE does not match the approved existing DB")
            integrity = raw.execute("PRAGMA integrity_check").fetchall()
            if integrity != [("ok",)]:
                raise StorageError("existing database failed integrity_check")
            try:
                schema = raw.execute(
                    "SELECT value FROM schema_meta WHERE key='storage_schema_version'"
                ).fetchone()
            except apsw.Error as exc:
                raise StorageError("existing database has no compatible schema metadata") from exc
            if schema != (target.schema_version,):
                raise StorageError("existing database schema version does not match Gate A evidence")
            store = SQLiteStore(adapter, admission_lease=admission_lease)
            adapter = None
            transfer_lease = True
            return store
        finally:
            # Always attempt to release the short-lived path reservation.
            # The lifetime admission lease is retained if SQLite close fails.
            close_error = None
            if adapter is not None:
                try:
                    adapter.close()
                except Exception as exc:
                    close_error = exc
            if reservation is not None:
                try:
                    self._close_reservation(reservation)
                except Exception as exc:
                    if close_error is None:
                        close_error = exc
            if not transfer_lease and close_error is None:
                admission_lease.release()
            elif close_error is not None:
                # Do not release Writer admission if a SQLite/reservation
                # close operation failed; fail closed for manual inspection.
                raise StorageError(
                    "existing DB Factory cleanup failed; admission lease retained"
                ) from close_error

    def create_new_resources(
        self,
        target: ApprovedNewDatabaseTarget,
        *,
        timeout: float = 5.0,
        range_size: int = 10_000,
        metrics: Any = None,
    ) -> APSWStorageResources:
        """Create a new DB, verify the live SQLite HANDLE, return shared owners.

        This method does not initialize schema, start Runtime/Host, create
        directories, or activate any provider. Caller owns the returned
        connection and must close it exactly once through resources.close().
        """
        if timeout < 0 or range_size <= 0:
            raise ValueError("timeout must be non-negative and range_size positive")
        path = self._validate_target(target)
        admission_lease = WindowsStorageWriterAdmissionLease(path).acquire()
        reservation = None
        adapter = None
        created = False
        lease_transferred = False
        try:
            reservation = self._create_reservation(path)
            created = True
            reserved_identity = self._file_identity(reservation)

            raw = apsw.Connection(
                str(path),
                flags=apsw.SQLITE_OPEN_READWRITE | apsw.SQLITE_OPEN_CREATE,
            )
            adapter = APSWConnectionAdapter(raw)
            adapter.set_busy_timeout(int(timeout * 1000))
            sqlite_handle = sqlite_main_db_handle(raw)
            sqlite_identity = self._file_identity(sqlite_handle)
            if sqlite_identity != reserved_identity:
                raise StorageError("SQLite-owned main DB HANDLE does not match CREATE_NEW reservation")

            store = SQLiteStore(adapter, admission_lease=admission_lease, metrics=metrics)
            allocator = StoreSequenceAllocator(adapter, range_size=range_size, metrics=metrics)
            resources = APSWStorageResources(
                connection=adapter,
                store=store,
                allocator=allocator,
                admission_lease=admission_lease,
            )
            adapter = None
            lease_transferred = True

            # Keep the admission lease for the complete connection lifetime.
            # The short-lived CREATE_NEW reservation may now be released.
            self._close_reservation(reservation)
            reservation = None
            return resources
        except Exception as exc:
            close_error = None
            if adapter is not None:
                try:
                    adapter.close()
                except Exception as adapter_exc:
                    close_error = adapter_exc
            if reservation is not None:
                try:
                    self._close_reservation(reservation)
                except Exception as reservation_exc:
                    if close_error is None:
                        close_error = reservation_exc
            if close_error is None:
                if created:
                    try:
                        if path.exists():
                            path.unlink()
                    except OSError as cleanup_exc:
                        close_error = cleanup_exc
            if not lease_transferred and close_error is None:
                try:
                    admission_lease.release()
                except Exception as lease_exc:
                    close_error = lease_exc
            if close_error is not None:
                raise StorageError(
                    "new DB Factory cleanup failed; writer admission lease retained where possible"
                ) from close_error
            if isinstance(exc, (FileExistsError, ValueError, StorageError)):
                raise
            raise StorageError("failed to create exclusive APSW Storage resources") from exc



def open_approved_existing_database(*_args, **_kwargs):
    """Existing DB attach is deliberately unavailable pending Gate A approval."""
    raise StorageError("existing database attachment requires separately reviewed Gate A evidence")
