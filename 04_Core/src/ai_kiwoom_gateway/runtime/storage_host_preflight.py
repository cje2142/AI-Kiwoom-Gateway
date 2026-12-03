"""Pure, read-only configuration validation for the Storage Ingestion Host.

This module deliberately does not open SQLite, create directories/files, resolve
credentials, instantiate collectors, or start any runtime/network activity.
"""
from __future__ import annotations

import json
import os
import re
import ntpath
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping


_ALLOWED_KEYS = frozenset({
    "version",
    "enabled",
    "activation_authorized",
    "mode",
    "database_relative_path",
    "realtime_root_relative_path",
    "queue_maxsize",
    "sequence_range_size",
    "realtime_max_events",
    "require_writer_running_before_runner_start",
    "require_runner_shutdown_before_writer_stop",
    "require_session_finalized_before_store_close",
    "disk_free_floor_bytes",
    "production_path_allowed",
    "network_start_allowed",
    "oauth_allowed",
    "live_subscription_allowed",
    "execution_enabled",
    "orders_authorized",
    "notes",
})
_REQUIRED_KEYS = _ALLOWED_KEYS - {"realtime_max_events", "notes"}
_SAFE_RELATIVE = re.compile(r"^[A-Za-z0-9._/-]+$")
_FORBIDDEN_TRUE_FLAGS = (
    "production_path_allowed",
    "network_start_allowed",
    "oauth_allowed",
    "live_subscription_allowed",
    "execution_enabled",
    "orders_authorized",
)
_REQUIRED_TRUE_FLAGS = (
    "require_writer_running_before_runner_start",
    "require_runner_shutdown_before_writer_stop",
    "require_session_finalized_before_store_close",
)
_MIN_DISK_FREE_BYTES = 1024 * 1024 * 1024


@dataclass(frozen=True)
class StorageHostConfig:
    version: str
    enabled: bool
    activation_authorized: bool
    mode: str
    database_relative_path: str
    realtime_root_relative_path: str
    queue_maxsize: int
    sequence_range_size: int
    realtime_max_events: int | None
    require_writer_running_before_runner_start: bool
    require_runner_shutdown_before_writer_stop: bool
    require_session_finalized_before_store_close: bool
    disk_free_floor_bytes: int
    production_path_allowed: bool
    network_start_allowed: bool
    oauth_allowed: bool
    live_subscription_allowed: bool
    execution_enabled: bool
    orders_authorized: bool
    notes: str = ""

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "StorageHostConfig":
        if not isinstance(raw, Mapping):
            raise TypeError("storage configuration must be a JSON object")
        unknown = set(raw) - _ALLOWED_KEYS
        missing = _REQUIRED_KEYS - set(raw)
        if unknown:
            raise ValueError("unknown storage configuration fields")
        if missing:
            raise ValueError("required storage configuration fields are missing")

        def require_bool(name: str) -> bool:
            value = raw[name]
            if type(value) is not bool:
                raise ValueError(f"{name} must be a boolean")
            return value

        def require_int(name: str, *, minimum: int) -> int:
            value = raw[name]
            if type(value) is not int or value < minimum:
                raise ValueError(f"{name} must be an integer >= {minimum}")
            return value

        def require_text(name: str) -> str:
            value = raw[name]
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
            return value

        optional_events = raw.get("realtime_max_events")
        if optional_events is not None and (
            type(optional_events) is not int or optional_events <= 0
        ):
            raise ValueError("realtime_max_events must be null or a positive integer")
        notes = raw.get("notes", "")
        if not isinstance(notes, str):
            raise ValueError("notes must be a string")

        return cls(
            version=require_text("version"),
            enabled=require_bool("enabled"),
            activation_authorized=require_bool("activation_authorized"),
            mode=require_text("mode"),
            database_relative_path=require_text("database_relative_path"),
            realtime_root_relative_path=require_text("realtime_root_relative_path"),
            queue_maxsize=require_int("queue_maxsize", minimum=1),
            sequence_range_size=require_int("sequence_range_size", minimum=1),
            realtime_max_events=optional_events,
            require_writer_running_before_runner_start=require_bool(
                "require_writer_running_before_runner_start"
            ),
            require_runner_shutdown_before_writer_stop=require_bool(
                "require_runner_shutdown_before_writer_stop"
            ),
            require_session_finalized_before_store_close=require_bool(
                "require_session_finalized_before_store_close"
            ),
            disk_free_floor_bytes=require_int(
                "disk_free_floor_bytes", minimum=_MIN_DISK_FREE_BYTES
            ),
            production_path_allowed=require_bool("production_path_allowed"),
            network_start_allowed=require_bool("network_start_allowed"),
            oauth_allowed=require_bool("oauth_allowed"),
            live_subscription_allowed=require_bool("live_subscription_allowed"),
            execution_enabled=require_bool("execution_enabled"),
            orders_authorized=require_bool("orders_authorized"),
            notes=notes,
        )


@dataclass(frozen=True)
class PreflightResult:
    verdict: str
    reason_codes: tuple[str, ...]
    enabled: bool
    activation_authorized: bool
    network_start_performed: bool = False
    database_opened: bool = False

    @property
    def allowed_to_consider_activation(self) -> bool:
        return (
            self.verdict == "PREFLIGHT_READY_DISABLED"
            and self.enabled
            and self.activation_authorized
        )


def load_storage_host_config(path: str | Path) -> StorageHostConfig:
    """Load JSON only; performs no path expansion or filesystem mutation."""
    source = Path(path)
    raw = json.loads(source.read_text(encoding="utf-8"))
    return StorageHostConfig.from_mapping(raw)


def _contained_path(root: Path, relative: str) -> Path:
    if not isinstance(relative, str) or not relative or not _SAFE_RELATIVE.fullmatch(relative):
        raise ValueError("relative path contains unsupported characters")
    # Validate both Windows and POSIX path grammars regardless of the host
    # running this pure validator. This blocks Windows drive/UNC/traversal paths
    # even when tests run on a POSIX worker.
    windows_drive = ntpath.splitdrive(relative)[0]
    normalized_parts = relative.replace("\\", "/").split("/")
    if (
        Path(relative).is_absolute()
        or ntpath.isabs(relative)
        or windows_drive
        or any(part in {"", ".", ".."} for part in normalized_parts)
    ):
        raise ValueError("path must be a normalized contained relative path")
    candidate = Path(*normalized_parts)
    root_abs = Path(os.path.abspath(root))
    candidate_abs = Path(os.path.abspath(root_abs / candidate))
    try:
        candidate_abs.relative_to(root_abs)
    except ValueError as exc:
        raise ValueError("path escapes runtime root") from exc

    # Reject existing symlink/reparse-point components. No resolving or opening
    # of the database target is performed.
    current = root_abs
    for part in candidate.parts:
        current = current / part
        if current.exists() and current.is_symlink():
            raise ValueError("symlink path components are not allowed")
        if current.exists():
            is_junction = getattr(current, "is_junction", None)
            if callable(is_junction) and is_junction():
                raise ValueError("junction path components are not allowed")
    return candidate_abs


def preflight_storage_host(
    config: StorageHostConfig,
    *,
    runtime_root: str | Path,
) -> PreflightResult:
    """Validate configuration and path metadata without opening the DB.

    Existing database/schema/root targets are inspected only with filesystem
    metadata. The SQLite database itself is never opened, created, or mutated.
    """
    reasons: list[str] = []
    if config.version != "0.1":
        reasons.append("STORAGE_CONFIG_VERSION_UNSUPPORTED")
    if config.mode != "SYNTHETIC_ONLY":
        reasons.append("STORAGE_MODE_NOT_SYNTHETIC")
    if config.enabled is not False or config.activation_authorized is not False:
        reasons.append("STORAGE_ACTIVATION_FLAGS_MUST_REMAIN_DISABLED")
    if any(getattr(config, name) is not False for name in _FORBIDDEN_TRUE_FLAGS):
        reasons.append("STORAGE_SAFETY_INVARIANT_FAILED")
    if any(getattr(config, name) is not True for name in _REQUIRED_TRUE_FLAGS):
        reasons.append("STORAGE_LIFECYCLE_INVARIANT_FAILED")

    root = Path(runtime_root)
    try:
        database = _contained_path(root, config.database_relative_path)
        realtime = _contained_path(root, config.realtime_root_relative_path)
        if database == realtime or database in realtime.parents or realtime in database.parents:
            reasons.append("STORAGE_PATH_ALIAS")
        if database.exists():
            if not database.is_file():
                reasons.append("STORAGE_DB_TARGET_NOT_FILE")
        else:
            reasons.append("STORAGE_DB_TARGET_NOT_PRESENT")
        if realtime.exists() and not realtime.is_dir():
            reasons.append("STORAGE_REALTIME_TARGET_NOT_DIRECTORY")
    except (OSError, ValueError):
        reasons.append("STORAGE_PATH_OUTSIDE_RUNTIME_ROOT")

    verdict = "BLOCKED" if reasons else "PREFLIGHT_READY_DISABLED"
    return PreflightResult(
        verdict=verdict,
        reason_codes=tuple(dict.fromkeys(reasons)),
        enabled=config.enabled,
        activation_authorized=config.activation_authorized,
    )
