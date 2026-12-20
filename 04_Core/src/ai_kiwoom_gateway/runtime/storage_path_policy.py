"""Fail-closed path policy for the future OpenAPI Futures Storage target.

This module performs path/configuration checks only. It never creates paths,
opens SQLite, reads WAL/SHM, changes ACLs, or starts processes.
Windows-specific volume and reparse-point facts are supplied through an
explicit read-only inspector so policy tests remain deterministic.
"""
from __future__ import annotations

import ntpath
from dataclasses import dataclass, field
from enum import Enum
from pathlib import PureWindowsPath
from typing import Iterable, Protocol


class StoragePathError(ValueError):
    """Raised when a Storage target violates the approved path policy."""


class StorageTargetState(str, Enum):
    READY_FOR_SEPARATE_AUTHORIZATION = "READY_FOR_SEPARATE_AUTHORIZATION"
    ABSENT_REQUIRES_ACTIVATION = "ABSENT_REQUIRES_ACTIVATION"
    EXISTS_REQUIRES_GATE_A = "EXISTS_REQUIRES_GATE_A"


@dataclass(frozen=True)
class StorageTargetPaths:
    environment: str
    canonical_root: str
    database_path: str
    realtime_root: str
    volume_identity: str
    database_exists: bool
    realtime_root_exists: bool
    state: StorageTargetState
    # This is process-local provenance, not OS or cryptographic attestation.
    validation_marker: str = field(default="", repr=False, compare=True)

    def __post_init__(self) -> None:
        if self.validation_marker != _VALIDATION_MARKER:
            raise StoragePathError(
                "StorageTargetPaths must be produced by validate_storage_target()"
            )


_VALIDATION_MARKER = "storage-path-policy-v1"


def is_validated_storage_target(target: StorageTargetPaths) -> bool:
    return (
        isinstance(target, StorageTargetPaths)
        and target.validation_marker == _VALIDATION_MARKER
    )


class StoragePathInspector(Protocol):
    """Read-only filesystem facts needed by the Windows path policy."""

    def is_directory(self, path: str) -> bool: ...
    def exists(self, path: str) -> bool: ...
    def is_reparse_point(self, path: str) -> bool: ...
    def volume_identity(self, path: str) -> str: ...


def _windows_absolute(path: str, *, field: str) -> str:
    if not isinstance(path, str) or not path or path != path.strip():
        raise StoragePathError(f"{field} must be a non-empty canonical path string")
    if any(ord(ch) < 32 for ch in path) or "\x00" in path:
        raise StoragePathError(f"{field} contains a control character")
    if path.startswith(("\\\\?\\", "\\\\.\\")):
        raise StoragePathError(f"{field} device namespace paths are forbidden")
    if path.startswith("\\\\"):
        raise StoragePathError(f"{field} UNC/network paths are not approved")
    drive, tail = ntpath.splitdrive(path)
    if not drive or not tail.startswith(("\\", "/")):
        raise StoragePathError(f"{field} must be a fully-qualified local Windows path")
    if drive.startswith("\\\\"):
        raise StoragePathError(f"{field} network drives are not approved")
    raw_parts = [part for part in tail.replace("/", "\\").split("\\") if part]
    if any(part in {".", ".."} for part in raw_parts):
        raise StoragePathError(f"{field} contains dot-segment traversal")
    normalized = ntpath.normpath(drive + tail.replace("/", "\\"))
    if not ntpath.isabs(normalized):
        raise StoragePathError(f"{field} must be absolute")
    parts = PureWindowsPath(normalized).parts
    for part in parts[1:]:
        if part.endswith((".", " ")) or part.split(".")[0].upper() in {
            "CON", "PRN", "AUX", "NUL",
            *(f"COM{i}" for i in range(1, 10)),
            *(f"LPT{i}" for i in range(1, 10)),
        }:
            raise StoragePathError(f"{field} contains an ambiguous or reserved path component")
    return normalized


def _is_same_or_child(path: str, root: str) -> bool:
    try:
        common = ntpath.commonpath((ntpath.normcase(path), ntpath.normcase(root)))
    except ValueError:
        return False
    return ntpath.normcase(common) == ntpath.normcase(root)


def _same_path(left: str, right: str) -> bool:
    return ntpath.normcase(ntpath.normpath(left)) == ntpath.normcase(ntpath.normpath(right))


def _paths_overlap(left: str, right: str) -> bool:
    """Return true when either canonical Windows path contains the other."""
    return _is_same_or_child(left, right) or _is_same_or_child(right, left)


def _walk_existing_components(path: str, inspector: StoragePathInspector) -> None:
    drive, tail = ntpath.splitdrive(path)
    current = drive + "\\"
    for component in [part for part in tail.split("\\") if part]:
        current = ntpath.join(current, component)
        if inspector.exists(current) and inspector.is_reparse_point(current):
            raise StoragePathError(f"reparse-point path component is forbidden: {current}")


def validate_storage_target(
    *,
    environment: str,
    approved_root: str,
    repository_root: str,
    forbidden_database_paths: Iterable[str],
    expected_volume_identity: str,
    inspector: StoragePathInspector,
    allow_realtime_root_existing: bool = True,
) -> StorageTargetPaths:
    """Validate one storage root and derive DB/segment paths without mutation.

    A returned state is descriptive only. Neither an absent nor existing DB
    authorizes creation or attachment; those operations require separate gates.
    """
    if environment not in {"SYNTHETIC", "VALIDATION", "PRODUCTION"}:
        raise StoragePathError("environment must be explicitly SYNTHETIC, VALIDATION, or PRODUCTION")
    if not isinstance(expected_volume_identity, str) or not expected_volume_identity.strip():
        raise StoragePathError("expected_volume_identity is required")

    root = _windows_absolute(approved_root, field="approved_root")
    repo = _windows_absolute(repository_root, field="repository_root")
    if _is_same_or_child(root, repo) or _is_same_or_child(repo, root):
        raise StoragePathError("storage root must be outside and disjoint from the repository checkout")
    forbidden = tuple(
        _windows_absolute(item, field="forbidden_database_path")
        for item in forbidden_database_paths
    )
    for candidate in forbidden:
        forbidden_root = ntpath.dirname(candidate)
        if _paths_overlap(root, forbidden_root):
            raise StoragePathError(
                "storage root overlaps a forbidden Legacy/diagnostic data root"
            )
    if not inspector.is_directory(root):
        raise StoragePathError("approved storage root must already exist as a directory")

    _walk_existing_components(root, inspector)
    actual_volume = inspector.volume_identity(root)
    if not actual_volume or actual_volume != expected_volume_identity:
        raise StoragePathError("storage volume identity does not match the approved identity")

    database_path = ntpath.join(root, "storage_raw.sqlite3")
    realtime_root = ntpath.join(root, "raw_segments")
    _walk_existing_components(database_path, inspector)
    _walk_existing_components(realtime_root, inspector)

    if not _is_same_or_child(database_path, root) or not _is_same_or_child(realtime_root, root):
        raise StoragePathError("derived Storage paths escape the approved root")
    if inspector.is_reparse_point(root):
        raise StoragePathError("approved storage root cannot be a reparse point")
    if inspector.exists(realtime_root):
        if not allow_realtime_root_existing or not inspector.is_directory(realtime_root):
            raise StoragePathError("existing realtime_root must be an approved directory")

    for candidate in forbidden:
        if _same_path(database_path, candidate):
            raise StoragePathError("derived database path aliases a forbidden Legacy/diagnostic database")

    database_exists = inspector.exists(database_path)
    state = (
        StorageTargetState.EXISTS_REQUIRES_GATE_A
        if database_exists
        else StorageTargetState.ABSENT_REQUIRES_ACTIVATION
    )
    return StorageTargetPaths(
        environment=environment,
        canonical_root=root,
        database_path=database_path,
        realtime_root=realtime_root,
        volume_identity=actual_volume,
        database_exists=database_exists,
        realtime_root_exists=inspector.exists(realtime_root),
        state=state,
        validation_marker=_VALIDATION_MARKER,
    )
