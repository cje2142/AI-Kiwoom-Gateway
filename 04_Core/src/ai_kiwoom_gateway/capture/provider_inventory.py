"""Deterministic installed-artifact inventory builder and verifier.

This module measures regular files under an isolated installation root. It does
not install packages, establish Windows ACL trust, or claim to close every
filesystem TOCTOU race. Production acceptance still requires the separately
specified Windows handle/ACL controls and Writer pre-load integration.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping


_SCHEMA = "n2e.installed-inventory.v1"
_NORMALIZATION = {
    "id": "n2e.inventory-path-normalization.v1",
    "version": 1,
    "path_encoding": "UTF-8",
    "sort_order": "normalized-path-utf8-bytewise",
    "case_policy": "reject-casefold-collisions",
    "unicode_policy": "NFC-required-no-lossy-normalization",
}
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_RESERVED_WINDOWS_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}
_FILE_FIELDS = {"path", "type", "size", "sha256", "executable"}
_TOP_FIELDS = {
    "schema", "normalization", "installation", "distribution", "artifact",
    "target", "entry_point", "files", "summary", "generated_at",
}


class InstalledInventoryError(ValueError):
    """Installed artifact inventory is malformed or does not match disk."""


def _require_text(value: object, field: str, *, max_length: int | None = None) -> str:
    if not isinstance(value, str) or not value or value != value.strip():
        raise InstalledInventoryError(f"{field} must be a non-empty canonical string")
    if max_length is not None and len(value) > max_length:
        raise InstalledInventoryError(f"{field} exceeds its maximum length")
    try:
        value.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        raise InstalledInventoryError(f"{field} is not valid UTF-8 text") from exc
    return value


def _require_sha256(value: object, field: str) -> str:
    if not isinstance(value, str) or _SHA256_RE.fullmatch(value) is None:
        raise InstalledInventoryError(f"{field} must be lowercase SHA-256")
    return value


def _require_exact_mapping(value: object, fields: set[str], field: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping) or set(value) != fields:
        raise InstalledInventoryError(f"{field} fields do not match the inventory contract")
    return value


def _reject_non_json_numbers(value: object, field: str = "inventory") -> None:
    if isinstance(value, float):
        raise InstalledInventoryError(f"{field} must not contain floating-point values")
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise InstalledInventoryError(f"{field} contains a non-string key")
            _reject_non_json_numbers(item, field)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _reject_non_json_numbers(item, field)


def _parse_utc(value: object) -> datetime:
    if not isinstance(value, str):
        raise InstalledInventoryError("generated_at must be an ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise InstalledInventoryError("generated_at must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None or parsed.utcoffset().total_seconds() != 0:
        raise InstalledInventoryError("generated_at must be timezone-aware UTC")
    return parsed.astimezone(timezone.utc)


def _validate_relative_path(value: object) -> str:
    path = _require_text(value, "file path", max_length=1024)
    if path.startswith(("/", "\\")) or "\\" in path or ":" in path:
        raise InstalledInventoryError("file path must be a relative POSIX path without ADS")
    if unicodedata.normalize("NFC", path) != path:
        raise InstalledInventoryError("file path must already be Unicode NFC")
    if any(ord(char) < 32 or ord(char) == 127 for char in path):
        raise InstalledInventoryError("file path contains a control character")
    parts = path.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise InstalledInventoryError("file path contains an invalid component")
    for part in parts:
        if part.endswith((".", " ")):
            raise InstalledInventoryError("file path has a Windows trailing-dot/space alias")
        if any(char in '<>:"|?*' for char in part):
            raise InstalledInventoryError("file path contains a Windows-invalid character")
        stem = part.split(".", 1)[0].upper()
        if stem in _RESERVED_WINDOWS_NAMES:
            raise InstalledInventoryError("file path uses a reserved Windows device name")
    return path


def _is_reparse_or_symlink(path: Path) -> bool:
    try:
        info = path.lstat()
    except OSError as exc:
        raise InstalledInventoryError("cannot inspect filesystem entry") from exc
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    attributes = getattr(info, "st_file_attributes", 0)
    return path.is_symlink() or bool(attributes & reparse_flag)


def _check_root_components(root: Path) -> Path:
    absolute = Path(os.path.abspath(os.fspath(root)))
    if os.name == "nt":
        raw = os.fspath(absolute)
        if raw.startswith(("\\\\", "\\\\?\\", "\\\\.\\")):
            raise InstalledInventoryError("UNC and device-namespace installation roots are not accepted")
    current = Path(absolute.anchor)
    for component in absolute.parts[1:]:
        current = current / component
        if _is_reparse_or_symlink(current):
            raise InstalledInventoryError("installation root path contains a symlink/reparse point")
    if not absolute.exists() or not absolute.is_dir():
        raise InstalledInventoryError("installation root must be an existing directory")
    return absolute


def _hash_regular_file(path: Path) -> tuple[int, str, bool]:
    try:
        before = path.stat(follow_symlinks=False)
        if _is_reparse_or_symlink(path):
            raise InstalledInventoryError("file symlink/reparse point is not accepted")
        if not stat.S_ISREG(before.st_mode):
            raise InstalledInventoryError("inventory accepts regular files only")
        if getattr(before, "st_nlink", 1) > 1:
            raise InstalledInventoryError("hard-linked files are not accepted by Inventory v1")
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            opened_before = os.fstat(stream.fileno())
            if (opened_before.st_dev, opened_before.st_ino) != (before.st_dev, before.st_ino):
                raise InstalledInventoryError("file identity changed before hashing")
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
            opened_after = os.fstat(stream.fileno())
        after = path.stat(follow_symlinks=False)
    except InstalledInventoryError:
        raise
    except OSError as exc:
        raise InstalledInventoryError("cannot read installed file safely") from exc

    identity_before = (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
    identity_open_before = (
        opened_before.st_dev, opened_before.st_ino,
        opened_before.st_size, opened_before.st_mtime_ns,
    )
    identity_open_after = (
        opened_after.st_dev, opened_after.st_ino,
        opened_after.st_size, opened_after.st_mtime_ns,
    )
    identity_after = (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
    if not (identity_before == identity_open_before == identity_open_after == identity_after):
        raise InstalledInventoryError("file changed while inventory hashing was in progress")
    executable = bool(before.st_mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH))
    return before.st_size, digest.hexdigest(), executable


def _walk_files(root: Path) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    folded_paths: dict[str, str] = {}
    try:
        for current, directories, filenames in os.walk(
            root, topdown=True, followlinks=False,
            onerror=lambda error: (_ for _ in ()).throw(error),
        ):
            current_path = Path(current)
            kept_directories: list[str] = []
            for name in directories:
                directory = current_path / name
                if _is_reparse_or_symlink(directory):
                    raise InstalledInventoryError("directory symlink/reparse point is not accepted")
                if not directory.is_dir():
                    raise InstalledInventoryError("non-directory encountered during inventory walk")
                kept_directories.append(name)
            directories[:] = kept_directories

            for name in filenames:
                path = current_path / name
                if _is_reparse_or_symlink(path):
                    raise InstalledInventoryError("file symlink/reparse point is not accepted")
                relative = path.relative_to(root).as_posix()
                relative = _validate_relative_path(relative)
                folded = relative.casefold()
                previous = folded_paths.get(folded)
                if previous is not None:
                    raise InstalledInventoryError(
                        f"case-insensitive path collision: {previous!r} and {relative!r}"
                    )
                folded_paths[folded] = relative
                size, digest, executable = _hash_regular_file(path)
                records.append({
                    "path": relative,
                    "type": "regular",
                    "size": size,
                    "sha256": digest,
                    "executable": executable,
                })
    except InstalledInventoryError:
        raise
    except OSError as exc:
        raise InstalledInventoryError("cannot enumerate installation root") from exc

    records.sort(key=lambda item: str(item["path"]).encode("utf-8"))
    if not records:
        raise InstalledInventoryError("installed inventory must contain at least one file")
    return records


def _validate_inventory(inventory: object) -> Mapping[str, Any]:
    document = _require_exact_mapping(inventory, _TOP_FIELDS, "inventory")
    if document["schema"] != _SCHEMA:
        raise InstalledInventoryError("unsupported installed inventory schema")

    normalization = _require_exact_mapping(
        document["normalization"], set(_NORMALIZATION), "normalization"
    )
    if dict(normalization) != _NORMALIZATION or (
        isinstance(normalization["version"], bool)
        or not isinstance(normalization["version"], int)
    ):
        raise InstalledInventoryError("unsupported inventory path normalization contract")

    installation = _require_exact_mapping(
        document["installation"],
        {"installation_id", "target_id", "install_root_id"},
        "installation",
    )
    for key, limit in (("installation_id", 128), ("target_id", 128), ("install_root_id", 128)):
        _require_text(installation[key], f"installation.{key}", max_length=limit)

    distribution = _require_exact_mapping(
        document["distribution"], {"name", "version"}, "distribution"
    )
    _require_text(distribution["name"], "distribution.name", max_length=200)
    _require_text(distribution["version"], "distribution.version", max_length=128)

    artifact = _require_exact_mapping(document["artifact"], {"wheel_sha256"}, "artifact")
    _require_sha256(artifact["wheel_sha256"], "artifact.wheel_sha256")

    target = _require_exact_mapping(
        document["target"],
        {"python_implementation", "python_version", "abi", "platform", "os_build", "filesystem_identity"},
        "target",
    )
    for key, value in target.items():
        _require_text(value, f"target.{key}")

    entry_point = _require_exact_mapping(
        document["entry_point"], {"group", "name", "value"}, "entry_point"
    )
    for key, value in entry_point.items():
        _require_text(value, f"entry_point.{key}")

    files = document["files"]
    if not isinstance(files, list) or not files:
        raise InstalledInventoryError("files must be a non-empty array")
    paths: list[str] = []
    total_bytes = 0
    for index, record in enumerate(files):
        item = _require_exact_mapping(record, _FILE_FIELDS, f"files[{index}]")
        path = _validate_relative_path(item["path"])
        if item["type"] != "regular":
            raise InstalledInventoryError("only regular file records are supported")
        size = item["size"]
        if isinstance(size, bool) or not isinstance(size, int) or size < 0:
            raise InstalledInventoryError("file size must be a non-negative integer")
        _require_sha256(item["sha256"], f"files[{index}].sha256")
        if not isinstance(item["executable"], bool):
            raise InstalledInventoryError("file executable must be boolean")
        paths.append(path)
        total_bytes += size

    if paths != sorted(paths, key=lambda value: value.encode("utf-8")):
        raise InstalledInventoryError("file records are not sorted by UTF-8 path bytes")
    folded = [path.casefold() for path in paths]
    if len(folded) != len(set(folded)):
        raise InstalledInventoryError("inventory contains case-insensitive path collisions")

    summary = _require_exact_mapping(
        document["summary"], {"file_count", "total_bytes"}, "summary"
    )
    if summary["file_count"] != len(files) or isinstance(summary["file_count"], bool):
        raise InstalledInventoryError("summary.file_count does not match files")
    if summary["total_bytes"] != total_bytes or isinstance(summary["total_bytes"], bool):
        raise InstalledInventoryError("summary.total_bytes does not match files")
    if not isinstance(summary["file_count"], int) or not isinstance(summary["total_bytes"], int):
        raise InstalledInventoryError("inventory summary values must be integers")

    _parse_utc(document["generated_at"])
    _reject_non_json_numbers(dict(document))
    return document


def canonical_inventory_bytes(inventory: Mapping[str, Any]) -> bytes:
    """Return canonical UTF-8 JSON bytes for the Inventory payload."""
    document = _validate_inventory(inventory)
    try:
        return json.dumps(
            document, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeEncodeError) as exc:
        raise InstalledInventoryError("inventory cannot be canonically encoded") from exc


def installed_inventory_sha256(inventory: Mapping[str, Any]) -> str:
    """Return SHA-256 of canonical Inventory JSON bytes."""
    return hashlib.sha256(canonical_inventory_bytes(inventory)).hexdigest()


def load_inventory_json(raw: str | bytes) -> dict[str, Any]:
    """Parse Inventory JSON while rejecting duplicate keys and non-JSON numbers."""
    if isinstance(raw, bytes):
        try:
            raw = raw.decode("utf-8", errors="strict")
        except UnicodeDecodeError as exc:
            raise InstalledInventoryError("inventory JSON must be UTF-8") from exc
    if not isinstance(raw, str):
        raise InstalledInventoryError("inventory JSON must be text or bytes")

    def pairs_no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise InstalledInventoryError("inventory JSON contains a duplicate key")
            result[key] = value
        return result

    def reject_constant(_value: str) -> None:
        raise InstalledInventoryError("inventory JSON contains a non-standard number")

    def reject_float(_value: str) -> None:
        raise InstalledInventoryError("inventory JSON must not contain floating-point values")

    try:
        value = json.loads(
            raw, object_pairs_hook=pairs_no_duplicates,
            parse_constant=reject_constant, parse_float=reject_float,
        )
    except InstalledInventoryError:
        raise
    except (json.JSONDecodeError, UnicodeError) as exc:
        raise InstalledInventoryError("inventory JSON is malformed") from exc
    if not isinstance(value, dict):
        raise InstalledInventoryError("inventory JSON root must be an object")
    _validate_inventory(value)
    return value


def build_installed_inventory(
    root: str | os.PathLike[str],
    *,
    installation_id: str,
    target_id: str,
    install_root_id: str,
    distribution_name: str,
    distribution_version: str,
    wheel_sha256: str,
    target: Mapping[str, str],
    entry_point: Mapping[str, str],
    generated_at: datetime | None = None,
) -> dict[str, Any]:
    """Build deterministic per-file records for an already-installed package tree.

    Caller-supplied target identity and Wheel digest must come from independently
    verified deployment/release evidence; this function does not authenticate them.
    """
    install_root = _check_root_components(Path(root))
    target_fields = {
        "python_implementation", "python_version", "abi",
        "platform", "os_build", "filesystem_identity",
    }
    if not isinstance(target, Mapping) or set(target) != target_fields:
        raise InstalledInventoryError("target fields do not match Inventory v1")
    if not isinstance(entry_point, Mapping) or set(entry_point) != {"group", "name", "value"}:
        raise InstalledInventoryError("entry_point fields do not match Inventory v1")

    timestamp = generated_at or datetime.now(timezone.utc)
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise InstalledInventoryError("generated_at must be timezone-aware")
    timestamp = timestamp.astimezone(timezone.utc)

    files = _walk_files(install_root)
    inventory: dict[str, Any] = {
        "schema": _SCHEMA,
        "normalization": dict(_NORMALIZATION),
        "installation": {
            "installation_id": installation_id,
            "target_id": target_id,
            "install_root_id": install_root_id,
        },
        "distribution": {
            "name": distribution_name,
            "version": distribution_version,
        },
        "artifact": {"wheel_sha256": wheel_sha256},
        "target": dict(target),
        "entry_point": dict(entry_point),
        "files": files,
        "summary": {
            "file_count": len(files),
            "total_bytes": sum(int(item["size"]) for item in files),
        },
        "generated_at": timestamp.isoformat(timespec="microseconds").replace("+00:00", "Z"),
    }
    _validate_inventory(inventory)
    return inventory


def verify_installed_inventory(
    root: str | os.PathLike[str],
    inventory: Mapping[str, Any] | str | bytes,
    *,
    expected_sha256: str,
) -> None:
    """Fail unless canonical Inventory digest and every actual file record match.

    This is a content remeasurement gate, not a substitute for ACL verification,
    immutable install roots, Windows handle-relative traversal, or a proven
    binding between verified file identity and the module ultimately imported.
    """
    _require_sha256(expected_sha256, "expected_sha256")
    if isinstance(inventory, (str, bytes)):
        document = load_inventory_json(inventory)
    else:
        document = _validate_inventory(inventory)

    actual_digest = installed_inventory_sha256(document)
    if actual_digest != expected_sha256:
        raise InstalledInventoryError("inventory digest does not match expected SHA-256")

    install_root = _check_root_components(Path(root))
    actual_files = _walk_files(install_root)
    if actual_files != document["files"]:
        raise InstalledInventoryError("installed file inventory differs from signed inventory")
