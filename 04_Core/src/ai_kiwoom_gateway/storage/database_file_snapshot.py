"""Stable, read-only Windows snapshots of a SQLite DB/WAL/SHM file bundle.

The helper acquires no-sharing Win32 read handles for the main database and
all present sidecars, hashes bytes through those already-open handles, and
rechecks file identity/metadata before releasing the handles. It never opens
SQLite, writes files, creates directories, or follows a final-component
reparse point.
"""
from __future__ import annotations

import ctypes
import hashlib
import os
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator


class DatabaseFileSnapshotError(RuntimeError):
    """Raised when a stable exclusive read snapshot cannot be established."""


@dataclass(frozen=True)
class DatabaseFileMember:
    present: bool
    sha256: str | None
    size: int | None
    volume_serial: int | None
    file_index: int | None
    last_write_time: int | None
    attributes: int | None


@dataclass(frozen=True)
class DatabaseFileBundle:
    database: DatabaseFileMember
    wal: DatabaseFileMember
    shm: DatabaseFileMember

    def to_manifest_hashes(self) -> dict[str, str | None]:
        return {
            "database_sha256": self.database.sha256,
            "database_wal_sha256": self.wal.sha256,
            "database_shm_sha256": self.shm.sha256,
        }


@dataclass(frozen=True)
class _FileInfo:
    attributes: int
    volume_serial: int
    file_index: int
    size: int
    last_write_time: int


class _FILETIME(ctypes.Structure):
    _fields_ = [
        ("dwLowDateTime", ctypes.c_uint32),
        ("dwHighDateTime", ctypes.c_uint32),
    ]


class _BY_HANDLE_FILE_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("dwFileAttributes", ctypes.c_uint32),
        ("ftCreationTime", _FILETIME),
        ("ftLastAccessTime", _FILETIME),
        ("ftLastWriteTime", _FILETIME),
        ("dwVolumeSerialNumber", ctypes.c_uint32),
        ("nFileSizeHigh", ctypes.c_uint32),
        ("nFileSizeLow", ctypes.c_uint32),
        ("nNumberOfLinks", ctypes.c_uint32),
        ("nFileIndexHigh", ctypes.c_uint32),
        ("nFileIndexLow", ctypes.c_uint32),
    ]


_GENERIC_READ = 0x80000000
_OPEN_EXISTING = 3
_FILE_ATTRIBUTE_NORMAL = 0x80
_FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
_FILE_ATTRIBUTE_DIRECTORY = 0x10
_FILE_ATTRIBUTE_REPARSE_POINT = 0x400
_FILE_ATTRIBUTE_DEVICE = 0x40
_INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
_INVALID_FILE_ATTRIBUTES = 0xFFFFFFFF
_ERROR_FILE_NOT_FOUND = 2
_ERROR_PATH_NOT_FOUND = 3
_ERROR_SHARING_VIOLATION = 32


class _WindowsApi:
    def __init__(self) -> None:
        if os.name != "nt":
            raise OSError("stable DB/WAL/SHM file snapshots require Windows")
        import msvcrt

        self._msvcrt = msvcrt
        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._kernel32.CreateFileW.argtypes = [
            ctypes.c_wchar_p,
            ctypes.c_uint32,
            ctypes.c_uint32,
            ctypes.c_void_p,
            ctypes.c_uint32,
            ctypes.c_uint32,
            ctypes.c_void_p,
        ]
        self._kernel32.CreateFileW.restype = ctypes.c_void_p
        self._kernel32.GetFileInformationByHandle.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(_BY_HANDLE_FILE_INFORMATION),
        ]
        self._kernel32.GetFileInformationByHandle.restype = ctypes.c_int
        self._kernel32.GetFileAttributesW.argtypes = [ctypes.c_wchar_p]
        self._kernel32.GetFileAttributesW.restype = ctypes.c_uint32
        self._kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        self._kernel32.CloseHandle.restype = ctypes.c_int

    @staticmethod
    def _handle_value(handle: object) -> int:
        return handle if isinstance(handle, int) else int(getattr(handle, "value"))

    def file_info(self, handle: int) -> _FileInfo:
        raw = _BY_HANDLE_FILE_INFORMATION()
        if not self._kernel32.GetFileInformationByHandle(
            ctypes.c_void_p(handle), ctypes.byref(raw)
        ):
            raise ctypes.WinError(ctypes.get_last_error())
        file_index = (int(raw.nFileIndexHigh) << 32) | int(raw.nFileIndexLow)
        size = (int(raw.nFileSizeHigh) << 32) | int(raw.nFileSizeLow)
        last_write_time = (
            (int(raw.ftLastWriteTime.dwHighDateTime) << 32)
            | int(raw.ftLastWriteTime.dwLowDateTime)
        )
        return _FileInfo(
            attributes=int(raw.dwFileAttributes),
            volume_serial=int(raw.dwVolumeSerialNumber),
            file_index=file_index,
            size=size,
            last_write_time=last_write_time,
        )

    def path_exists(self, path: Path) -> bool:
        attributes = int(self._kernel32.GetFileAttributesW(str(path)))
        if attributes == _INVALID_FILE_ATTRIBUTES:
            error = ctypes.get_last_error()
            if error in (_ERROR_FILE_NOT_FOUND, _ERROR_PATH_NOT_FOUND):
                return False
            raise ctypes.WinError(error)
        if attributes & (_FILE_ATTRIBUTE_REPARSE_POINT | _FILE_ATTRIBUTE_DIRECTORY | _FILE_ATTRIBUTE_DEVICE):
            raise DatabaseFileSnapshotError(
                f"DB file-bundle member is not a regular file: {path.name}"
            )
        return True

    def open_exclusive_read(self, path: Path, *, required: bool) -> "_LockedFile | None":
        # FILE_SHARE_NONE is deliberate. Any existing open handle or concurrent
        # reader/writer makes this admission sample fail closed.
        raw_handle = self._kernel32.CreateFileW(
            str(path),
            _GENERIC_READ,
            0,
            None,
            _OPEN_EXISTING,
            _FILE_ATTRIBUTE_NORMAL | _FILE_FLAG_OPEN_REPARSE_POINT,
            None,
        )
        if raw_handle == _INVALID_HANDLE_VALUE or raw_handle is None:
            error = ctypes.get_last_error()
            if not required and error in (_ERROR_FILE_NOT_FOUND, _ERROR_PATH_NOT_FOUND):
                return None
            if error == _ERROR_SHARING_VIOLATION:
                raise DatabaseFileSnapshotError(
                    f"DB file-bundle member is open by another process: {path.name}"
                ) from ctypes.WinError(error)
            raise ctypes.WinError(error)

        handle_value = self._handle_value(raw_handle)
        try:
            info = self.file_info(handle_value)
            if info.attributes & (
                _FILE_ATTRIBUTE_REPARSE_POINT
                | _FILE_ATTRIBUTE_DIRECTORY
                | _FILE_ATTRIBUTE_DEVICE
            ):
                raise DatabaseFileSnapshotError(
                    f"DB file-bundle member is not a regular file: {path.name}"
                )
            fd = self._msvcrt.open_osfhandle(
                handle_value,
                os.O_RDONLY | os.O_BINARY,
            )
            raw_handle = None
            return _LockedFile(path=path, fd=fd, api=self, initial_info=info)
        finally:
            if raw_handle is not None:
                self._kernel32.CloseHandle(ctypes.c_void_p(handle_value))


class _LockedFile:
    def __init__(
        self,
        *,
        path: Path,
        fd: int,
        api: _WindowsApi,
        initial_info: _FileInfo,
    ) -> None:
        self.path = path
        self.fd = fd
        self.api = api
        self.initial_info = initial_info
        self.closed = False

    def current_info(self) -> _FileInfo:
        if self.closed:
            raise DatabaseFileSnapshotError("snapshot handle is already closed")
        handle = int(self.api._msvcrt.get_osfhandle(self.fd))
        return self.api.file_info(handle)

    def digest(self) -> str:
        if self.closed:
            raise DatabaseFileSnapshotError("snapshot handle is already closed")
        digest = hashlib.sha256()
        os.lseek(self.fd, 0, os.SEEK_SET)
        try:
            for block in iter(lambda: os.read(self.fd, 1024 * 1024), b""):
                digest.update(block)
        finally:
            os.lseek(self.fd, 0, os.SEEK_SET)
        return digest.hexdigest()

    def snapshot(self) -> DatabaseFileMember:
        before = self.current_info()
        if before != self.initial_info:
            raise DatabaseFileSnapshotError(
                f"DB file-bundle identity changed before hashing: {self.path.name}"
            )
        digest = self.digest()
        after = self.current_info()
        if after != before:
            raise DatabaseFileSnapshotError(
                f"DB file-bundle member changed while hashing: {self.path.name}"
            )
        return DatabaseFileMember(
            present=True,
            sha256=digest,
            size=after.size,
            volume_serial=after.volume_serial,
            file_index=after.file_index,
            last_write_time=after.last_write_time,
            attributes=after.attributes,
        )

    def close(self) -> None:
        if self.closed:
            return
        try:
            os.close(self.fd)
        except OSError as exc:
            raise DatabaseFileSnapshotError(
                f"failed to release exclusive file handle: {self.path.name}"
            ) from exc
        self.closed = True


class _DatabaseFileBundleLock:
    def __init__(self, database_path: str | Path) -> None:
        raw_path = Path(database_path)
        if not raw_path.is_absolute():
            raise ValueError("database_path must be absolute")
        self.database_path = raw_path
        self.wal_path = Path(str(raw_path) + "-wal")
        self.shm_path = Path(str(raw_path) + "-shm")
        self.api = _WindowsApi()
        self.database: _LockedFile | None = None
        self.wal: _LockedFile | None = None
        self.shm: _LockedFile | None = None
        self._snapshot: DatabaseFileBundle | None = None

    @staticmethod
    def _absent_member() -> DatabaseFileMember:
        return DatabaseFileMember(
            present=False,
            sha256=None,
            size=None,
            volume_serial=None,
            file_index=None,
            last_write_time=None,
            attributes=None,
        )

    def acquire(self) -> DatabaseFileBundle:
        try:
            self.database = self.api.open_exclusive_read(
                self.database_path, required=True
            )
            if self.database is None:
                raise DatabaseFileSnapshotError("approved main DB file is missing")

            # The main DB handle is held before inspecting either sidecar. This
            # prevents a normal SQLite connection from opening the DB while
            # the member-presence and digest sample is assembled.
            self.wal = self.api.open_exclusive_read(self.wal_path, required=False)
            self.shm = self.api.open_exclusive_read(self.shm_path, required=False)
            self._assert_sidecar_presence()

            snapshot = DatabaseFileBundle(
                database=self.database.snapshot(),
                wal=self.wal.snapshot() if self.wal else self._absent_member(),
                shm=self.shm.snapshot() if self.shm else self._absent_member(),
            )
            self._assert_sidecar_presence()
            self._snapshot = snapshot
            return snapshot
        except Exception as exc:
            try:
                self.close()
            except Exception as close_exc:
                raise DatabaseFileSnapshotError(
                    "snapshot failed and one or more exclusive handles could not be released"
                ) from close_exc
            raise exc

    def _assert_sidecar_presence(self) -> None:
        expected_wal = self.wal is not None
        expected_shm = self.shm is not None
        if self.api.path_exists(self.wal_path) != expected_wal:
            raise DatabaseFileSnapshotError("DB WAL appeared or disappeared during snapshot")
        if self.api.path_exists(self.shm_path) != expected_shm:
            raise DatabaseFileSnapshotError("DB SHM appeared or disappeared during snapshot")
        for member in (self.wal, self.shm):
            if member is not None and member.current_info() != member.initial_info:
                raise DatabaseFileSnapshotError(
                    f"DB sidecar identity changed during snapshot: {member.path.name}"
                )

    def assert_unchanged(self) -> None:
        if self._snapshot is None:
            raise DatabaseFileSnapshotError("DB file-bundle snapshot was not acquired")
        self._assert_sidecar_presence()
        current = DatabaseFileBundle(
            database=self.database.snapshot() if self.database else self._absent_member(),
            wal=self.wal.snapshot() if self.wal else self._absent_member(),
            shm=self.shm.snapshot() if self.shm else self._absent_member(),
        )
        if current != self._snapshot:
            raise DatabaseFileSnapshotError(
                "DB/WAL/SHM file bundle changed while exclusive snapshot handles were held"
            )

    def close(self) -> None:
        # Release in reverse acquisition order, including partial acquisition.
        errors: list[BaseException] = []
        for attribute in ("shm", "wal", "database"):
            member = getattr(self, attribute)
            if member is None:
                continue
            try:
                member.close()
            except Exception as exc:
                errors.append(exc)
                try:
                    member.close()
                except Exception as retry_exc:
                    errors.append(retry_exc)
                else:
                    setattr(self, attribute, None)
            else:
                setattr(self, attribute, None)
        if errors:
            raise DatabaseFileSnapshotError(
                "failed to release one or more exclusive DB file-bundle handles"
            ) from errors[-1]


@contextmanager
def locked_database_file_bundle(
    database_path: str | Path,
) -> Iterator[DatabaseFileBundle]:
    """Yield one stable bundle while exclusive no-sharing file handles stay open.

    A sharing violation, unexpected sidecar transition, reparse point, or
    metadata/hash change is a hard failure. Missing sidecars are represented
    as explicit null hashes only when they remain absent for the full sample.
    """
    lock = _DatabaseFileBundleLock(database_path)
    snapshot = lock.acquire()
    try:
        yield snapshot
        lock.assert_unchanged()
    finally:
        lock.close()


def capture_database_file_bundle(
    database_path: str | Path,
) -> DatabaseFileBundle:
    """Capture a single stable DB/WAL/SHM hash bundle on Windows."""
    with locked_database_file_bundle(database_path) as snapshot:
        return snapshot
