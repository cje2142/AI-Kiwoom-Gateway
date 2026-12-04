"""Side-effect-free C4-5A validator for a separately approved local test run.

This module validates immutable evidence only. It never creates directories or
files, opens SQLite, constructs Runtime/Host, imports transports, or activates
Storage. A successful result is NOT an activation permit.
"""
from __future__ import annotations

import hashlib
import json
import ntpath
import os
import platform
import re
import stat
import sys
from datetime import datetime, timezone
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping


MANIFEST_SCHEMA = "C4-5A-MANIFEST-1"
APPROVAL_SCHEMA = "C4-5A-APPROVAL-1"
MAX_MANIFEST_BYTES = 64 * 1024
MAX_APPROVAL_BYTES = 16 * 1024
MAX_QUEUE_MAXSIZE = 4096
MAX_SEQUENCE_RANGE_SIZE = 100_000
MAX_REALTIME_EVENTS = 10_000
MAX_REST_REQUESTS = 100
MAX_REALTIME_FRAMES = 10_000
MIN_DISK_FREE_BYTES = 1024 * 1024 * 1024
# Git object IDs (SHA-1) are 40 hexadecimal characters. File/content
# digests remain SHA-256 and are validated separately by this module.
_COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_RUN_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{7,63}$")
_SESSION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{7,95}$")
_HOST_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{7,95}$")
_SAFE_COMPONENT_RE = re.compile(r"^[A-Za-z0-9._-]+$")

MANIFEST_KEYS = frozenset({
    "schema", "run_id", "repository", "commit_sha", "harness_path",
    "harness_sha256", "python_executable", "python_version",
    "python_implementation", "python_architecture", "test_root_parent",
    "session_id", "host_instance_id", "sqlite_relative_path",
    "realtime_root_relative_path", "schema_path", "schema_sha256",
    "config_path", "config_sha256", "mode", "transport_profile",
    "transport_classes", "safety", "limits", "disk_free_floor_bytes",
    "expected_files", "timeouts", "approval_id", "evidence_relative_path",
    "non_interference_statement",
})
APPROVAL_KEYS = frozenset({
    "schema", "approval_id", "manifest_sha256", "repository",
    "commit_sha", "run_id", "approved_action", "max_runs",
    "approved_by", "approved_at_utc", "expires_at_utc",
})
SAFETY_KEYS = frozenset({
    "production_path_allowed", "network_start_allowed", "oauth_allowed",
    "credential_lookup_allowed", "live_subscription_allowed",
    "adapter_consumer_access_allowed", "production_db_allowed",
    "execution_enabled", "orders_authorized", "auto_recovery_allowed",
    "retention_apply_allowed", "ops_integration_allowed",
})
LIMIT_KEYS = frozenset({
    "queue_maxsize", "sequence_range_size", "realtime_max_events",
    "max_rest_requests", "max_realtime_frames",
})
TIMEOUT_KEYS = frozenset({"startup_sec", "operation_sec", "shutdown_sec"})
ALLOWED_TRANSPORTS = frozenset({"FakeRestTransport", "FakeRealtimeTransport"})


class ManifestValidationError(ValueError):
    """Raised internally for a fail-closed manifest validation failure."""


@dataclass(frozen=True)
class ManifestValidationResult:
    verdict: str
    reason_codes: tuple[str, ...]
    manifest_sha256: str | None = None
    approval_id: str | None = None
    run_id: str | None = None
    resolved_paths: Mapping[str, str] | None = None
    code_identity_verified: bool = False
    schema_identity_verified: bool = False
    config_identity_verified: bool = False
    approval_verified: bool = False
    side_effects_performed: bool = False
    runtime_constructed: bool = False
    database_opened: bool = False
    network_started: bool = False
    activation_authorized: bool = False

    @property
    def ready_for_test_review(self) -> bool:
        """Readiness for a separate approval/review step; never starts Storage."""
        return self.verdict == "PREFLIGHT_READY_FOR_APPROVED_TEST"


def canonical_json_bytes(value: Mapping[str, Any]) -> bytes:
    """Return the exact canonical serialization used for all digest bindings."""
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_json(path: Path, *, max_bytes: int) -> Mapping[str, Any]:
    # Reject symlinks/reparse points before reading the evidence file.
    _assert_regular_non_link_file(path)
    size = path.stat().st_size
    if size <= 0 or size > max_bytes:
        raise ManifestValidationError("EVIDENCE_FILE_SIZE_INVALID")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ManifestValidationError("EVIDENCE_FILE_INVALID") from exc
    if not isinstance(value, dict):
        raise ManifestValidationError("EVIDENCE_ROOT_NOT_OBJECT")
    return value


def _assert_regular_non_link_file(path: Path) -> None:
    try:
        info = path.lstat()
    except OSError as exc:
        raise ManifestValidationError("EVIDENCE_FILE_NOT_READABLE") from exc
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise ManifestValidationError("EVIDENCE_FILE_NOT_REGULAR")
    is_junction = getattr(path, "is_junction", None)
    if callable(is_junction) and is_junction():
        raise ManifestValidationError("EVIDENCE_FILE_REPARSE_POINT")


def _strict_keys(value: Mapping[str, Any], allowed: frozenset[str], code: str) -> None:
    if set(value) != set(allowed):
        raise ManifestValidationError(code)


def _text(value: Any, code: str, *, max_len: int = 4096) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > max_len:
        raise ManifestValidationError(code)
    return value


def _sha(value: Any, code: str) -> str:
    """Validate a 64-character SHA-256 digest."""
    text = _text(value, code, max_len=64)
    if not _SHA256_RE.fullmatch(text):
        raise ManifestValidationError(code)
    return text


def _commit_sha(value: Any, code: str = "COMMIT_SHA_INVALID") -> str:
    """Validate a 40-character Git SHA-1 object ID."""
    text = _text(value, code, max_len=40)
    if not _COMMIT_SHA_RE.fullmatch(text):
        raise ManifestValidationError(code)
    return text


def _bool_false_map(value: Any) -> None:
    if not isinstance(value, dict):
        raise ManifestValidationError("SAFETY_OBJECT_INVALID")
    _strict_keys(value, SAFETY_KEYS, "SAFETY_KEYS_INVALID")
    if any(type(value[key]) is not bool or value[key] is not False for key in SAFETY_KEYS):
        raise ManifestValidationError("SAFETY_FLAG_NOT_FALSE")


def _positive_int_map(
    value: Any, *, max_values: Mapping[str, int], allow_null: frozenset[str] = frozenset()
) -> None:
    if not isinstance(value, dict):
        raise ManifestValidationError("LIMITS_OBJECT_INVALID")
    _strict_keys(value, LIMIT_KEYS, "LIMIT_KEYS_INVALID")
    for key in LIMIT_KEYS:
        item = value[key]
        if key in allow_null and item is None:
            continue
        if type(item) is not int or item <= 0 or item > max_values[key]:
            raise ManifestValidationError("LIMIT_OUT_OF_RANGE")


def _timeout_map(value: Any) -> None:
    if not isinstance(value, dict):
        raise ManifestValidationError("TIMEOUTS_OBJECT_INVALID")
    _strict_keys(value, TIMEOUT_KEYS, "TIMEOUT_KEYS_INVALID")
    for key, item in value.items():
        if type(item) not in (int, float) or not (0 < item <= 300):
            raise ManifestValidationError("TIMEOUT_OUT_OF_RANGE")


def _relative_parts(value: Any, code: str) -> tuple[str, ...]:
    text = _text(value, code, max_len=512)
    # Both grammar checks are intentional: validate Windows paths even when
    # the validator is executed on POSIX and vice versa.
    if "\\" in text or ntpath.splitdrive(text)[0] or ntpath.isabs(text) or Path(text).is_absolute():
        raise ManifestValidationError(code)
    parts = tuple(text.split("/"))
    if any(part in {"", ".", ".."} or not _SAFE_COMPONENT_RE.fullmatch(part) for part in parts):
        raise ManifestValidationError(code)
    return parts


def _has_reparse_attribute(info: os.stat_result) -> bool:
    """Detect Windows reparse-point attributes even when the entry is not a junction."""
    attributes = getattr(info, "st_file_attributes", 0)
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    return bool(attributes & reparse_flag)


def _assert_path_component_is_not_link(path: Path, info: os.stat_result, code: str) -> None:
    is_junction = getattr(path, "is_junction", None)
    if (
        stat.S_ISLNK(info.st_mode)
        or _has_reparse_attribute(info)
        or (callable(is_junction) and is_junction())
    ):
        raise ManifestValidationError(code)


def _assert_existing_path_chain_has_no_links(path: Path, *, code: str) -> None:
    """Inspect every existing component without following a symlink/reparse point."""
    absolute = Path(os.path.abspath(os.fspath(path)))
    current = Path(absolute.anchor)
    try:
        info = current.lstat()
    except OSError as exc:
        raise ManifestValidationError(code) from exc
    _assert_path_component_is_not_link(current, info, code)

    for component in absolute.parts[1:]:
        current = current / component
        try:
            info = current.lstat()
        except OSError as exc:
            # The caller may be validating a not-yet-created candidate. Once
            # the first missing ancestor is reached, nothing deeper can be
            # a trustworthy existing component; the caller handles absence.
            if isinstance(exc, FileNotFoundError):
                return
            raise ManifestValidationError(code) from exc
        _assert_path_component_is_not_link(current, info, code)


def _contained_nonexistent_path(
    root: Path, relative: str, *, code: str
) -> Path:
    _assert_existing_path_chain_has_no_links(
        root, code="PATH_SYMLINK_OR_REPARSE_POINT"
    )
    parts = _relative_parts(relative, code)
    candidate = root.joinpath(*parts)
    rel = os.path.relpath(str(candidate), str(root))
    if rel == os.pardir or rel.startswith(os.pardir + os.sep) or os.path.isabs(rel):
        raise ManifestValidationError(code)

    # Walk the derived path as well as ancestors above root.
    current = root
    for component in parts:
        current = current / component
        try:
            info = current.lstat()
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise ManifestValidationError(code) from exc
        _assert_path_component_is_not_link(
            current, info, "PATH_SYMLINK_OR_REPARSE_POINT"
        )
        if current != candidate and not stat.S_ISDIR(info.st_mode):
            raise ManifestValidationError("PATH_PARENT_NOT_DIRECTORY")
        if current == candidate:
            raise ManifestValidationError("TARGET_ALREADY_EXISTS")
    return candidate


def _identity_file(
    root: Path, relative_path: str, expected_sha256: str, code: str
) -> bool:
    path = _contained_read_path(root, relative_path, code)
    _assert_regular_non_link_file(path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != expected_sha256:
        raise ManifestValidationError(code)
    return True


def _contained_read_path(root: Path, relative: str, code: str) -> Path:
    _assert_existing_path_chain_has_no_links(root, code="IDENTITY_PATH_LINKED")
    parts = _relative_parts(relative, code)
    candidate = root.joinpath(*parts)
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ManifestValidationError(code) from exc
    current = root
    for component in parts:
        current = current / component
        try:
            info = current.lstat()
        except OSError as exc:
            raise ManifestValidationError(code) from exc
        _assert_path_component_is_not_link(current, info, "IDENTITY_PATH_LINKED")
        if current != candidate and not stat.S_ISDIR(info.st_mode):
            raise ManifestValidationError(code)
    if not stat.S_ISREG(candidate.lstat().st_mode):
        raise ManifestValidationError(code)
    return candidate


def _manifest_digest(manifest: Mapping[str, Any]) -> str:
    # Approval binds canonical content excluding no fields. Thus approval_id
    # is also covered and cannot be substituted after approval.
    return sha256_bytes(canonical_json_bytes(manifest))


def _validate_approval(
    approval: Mapping[str, Any], manifest: Mapping[str, Any], digest: str,
    *, validation_time_utc: datetime,
) -> str:
    _strict_keys(approval, APPROVAL_KEYS, "APPROVAL_KEYS_INVALID")
    if approval["schema"] != APPROVAL_SCHEMA:
        raise ManifestValidationError("APPROVAL_SCHEMA_UNSUPPORTED")
    if approval["manifest_sha256"] != digest:
        raise ManifestValidationError("APPROVAL_MANIFEST_DIGEST_MISMATCH")
    for key in ("repository", "commit_sha", "run_id", "approval_id"):
        if approval[key] != manifest.get(key):
            raise ManifestValidationError("APPROVAL_BINDING_MISMATCH")
    if approval["approved_action"] != "ONE_LOCAL_SYNTHETIC_TEST_RUN":
        raise ManifestValidationError("APPROVAL_ACTION_INVALID")
    if type(approval["max_runs"]) is not int or approval["max_runs"] != 1:
        raise ManifestValidationError("APPROVAL_NOT_SINGLE_RUN")
    approved_by = _text(approval["approved_by"], "APPROVAL_ACTOR_INVALID", max_len=128)
    approved_at = _text(approval["approved_at_utc"], "APPROVAL_TIME_INVALID", max_len=40)
    expires_at = _text(approval["expires_at_utc"], "APPROVAL_EXPIRY_INVALID", max_len=40)
    try:
        approved_dt = datetime.fromisoformat(approved_at.replace("Z", "+00:00"))
        expires_dt = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ManifestValidationError("APPROVAL_TIME_FORMAT_INVALID") from exc
    if approved_dt.tzinfo is None or expires_dt.tzinfo is None:
        raise ManifestValidationError("APPROVAL_TIME_FORMAT_INVALID")
    if expires_dt <= approved_dt:
        raise ManifestValidationError("APPROVAL_EXPIRY_INVALID")
    if validation_time_utc.tzinfo is None:
        raise ManifestValidationError("VALIDATION_TIME_MUST_BE_TIMEZONE_AWARE")
    now = validation_time_utc.astimezone(timezone.utc)
    if now < approved_dt.astimezone(timezone.utc):
        raise ManifestValidationError("APPROVAL_NOT_YET_VALID")
    if now >= expires_dt.astimezone(timezone.utc):
        raise ManifestValidationError("APPROVAL_EXPIRED")
    return approved_by


def validate_manifest_files(
    *,
    manifest_path: str | Path,
    approval_path: str | Path,
    repository_root: str | Path,
    expected_repository: str,
    expected_commit_sha: str,
    current_python_executable: str | Path | None = None,
    current_python_version: str | None = None,
    current_python_implementation: str | None = None,
    current_python_architecture: str | None = None,
    validation_time_utc: datetime | None = None,
) -> ManifestValidationResult:
    """Validate manifest and one-run approval without side effects.

    This function only reads the manifest, approval, identity files and path
    metadata. It never creates directories/files or imports Storage Runtime,
    Host, collectors, schedulers, transports, or SQLite.
    """
    reasons: list[str] = []
    try:
        root = Path(repository_root).absolute()
        _assert_existing_path_chain_has_no_links(root, code="REPOSITORY_ROOT_LINKED")
        if not root.exists() or not root.is_dir():
            raise ManifestValidationError("REPOSITORY_ROOT_INVALID")
        manifest = _read_json(Path(manifest_path), max_bytes=MAX_MANIFEST_BYTES)
        approval = _read_json(Path(approval_path), max_bytes=MAX_APPROVAL_BYTES)
        _strict_keys(manifest, MANIFEST_KEYS, "MANIFEST_KEYS_INVALID")
        if manifest["schema"] != MANIFEST_SCHEMA:
            raise ManifestValidationError("MANIFEST_SCHEMA_UNSUPPORTED")

        digest = _manifest_digest(manifest)
        if manifest["repository"] != expected_repository or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", str(manifest["repository"])):
            raise ManifestValidationError("REPOSITORY_IDENTITY_MISMATCH")
        _commit_sha(manifest["commit_sha"])
        _commit_sha(expected_commit_sha)
        if manifest["commit_sha"] != expected_commit_sha:
            raise ManifestValidationError("COMMIT_IDENTITY_MISMATCH")
        _run_id = _text(manifest["run_id"], "RUN_ID_INVALID", max_len=64)
        if not _RUN_ID_RE.fullmatch(_run_id):
            raise ManifestValidationError("RUN_ID_INVALID")
        if not _SESSION_RE.fullmatch(_text(manifest["session_id"], "SESSION_ID_INVALID", max_len=96)):
            raise ManifestValidationError("SESSION_ID_INVALID")
        if not _HOST_RE.fullmatch(_text(manifest["host_instance_id"], "HOST_INSTANCE_ID_INVALID", max_len=96)):
            raise ManifestValidationError("HOST_INSTANCE_ID_INVALID")

        _bool_false_map(manifest["safety"])
        limits = manifest["limits"]
        _positive_int_map(limits, max_values={
            "queue_maxsize": MAX_QUEUE_MAXSIZE,
            "sequence_range_size": MAX_SEQUENCE_RANGE_SIZE,
            "realtime_max_events": MAX_REALTIME_EVENTS,
            "max_rest_requests": MAX_REST_REQUESTS,
            "max_realtime_frames": MAX_REALTIME_FRAMES,
        })
        _timeout_map(manifest["timeouts"])
        if type(manifest["disk_free_floor_bytes"]) is not int or manifest["disk_free_floor_bytes"] < MIN_DISK_FREE_BYTES:
            raise ManifestValidationError("DISK_FLOOR_INVALID")

        if manifest["mode"] != "SYNTHETIC_ONLY":
            raise ManifestValidationError("MODE_NOT_SYNTHETIC")
        if manifest["transport_profile"] != "FAKE_ONLY":
            raise ManifestValidationError("TRANSPORT_PROFILE_NOT_FAKE_ONLY")
        transports = manifest["transport_classes"]
        if not isinstance(transports, list) or not transports or any(
            item not in ALLOWED_TRANSPORTS for item in transports
        ) or len(transports) != len(set(transports)):
            raise ManifestValidationError("TRANSPORT_CLASS_NOT_ALLOWED")
        if not isinstance(manifest["expected_files"], list) or not manifest["expected_files"]:
            raise ManifestValidationError("EXPECTED_FILES_INVALID")
        if any(not isinstance(item, str) or not item.strip() for item in manifest["expected_files"]):
            raise ManifestValidationError("EXPECTED_FILES_INVALID")
        if manifest["non_interference_statement"] != "NO_LIVE_PROCESSES_NETWORK_CREDENTIALS_PRODUCTION_DB_OR_ORDERS":
            raise ManifestValidationError("NON_INTERFERENCE_CONTRACT_INVALID")

        approval_id = _text(manifest["approval_id"], "APPROVAL_ID_INVALID", max_len=128)
        approver = _validate_approval(
            approval, manifest, digest,
            validation_time_utc=validation_time_utc or datetime.now(timezone.utc),
        )
        if approval["approval_id"] != approval_id:
            raise ManifestValidationError("APPROVAL_ID_MISMATCH")

        parent_text = _text(manifest["test_root_parent"], "TEST_ROOT_PARENT_INVALID")
        parent = Path(parent_text).absolute()
        try:
            parent.relative_to(root)
            parent_is_inside_repository = True
        except ValueError:
            parent_is_inside_repository = False
        if parent_is_inside_repository:
            raise ManifestValidationError("TEST_ROOT_INSIDE_REPOSITORY")
        _assert_existing_path_chain_has_no_links(parent, code="TEST_ROOT_PARENT_LINKED")
        if not parent.exists() or not parent.is_dir():
            raise ManifestValidationError("TEST_ROOT_PARENT_NOT_DIRECTORY")
        # The entire parent chain has been checked without resolving links.

        run_root = _contained_nonexistent_path(parent, _run_id, code="RUN_ROOT_PATH_INVALID")
        sqlite_path = _contained_nonexistent_path(run_root, manifest["sqlite_relative_path"], code="SQLITE_PATH_INVALID")
        realtime_path = _contained_nonexistent_path(run_root, manifest["realtime_root_relative_path"], code="REALTIME_PATH_INVALID")
        evidence_path = _contained_nonexistent_path(run_root, manifest["evidence_relative_path"], code="EVIDENCE_PATH_INVALID")
        if sqlite_path == realtime_path or sqlite_path in realtime_path.parents or realtime_path in sqlite_path.parents:
            raise ManifestValidationError("TARGET_PATH_ALIAS")
        if evidence_path == sqlite_path or evidence_path in sqlite_path.parents or sqlite_path in evidence_path.parents:
            raise ManifestValidationError("EVIDENCE_PATH_ALIAS")
        if evidence_path == realtime_path or evidence_path in realtime_path.parents or realtime_path in evidence_path.parents:
            raise ManifestValidationError("EVIDENCE_PATH_ALIAS")

        python_executable = Path(_text(manifest["python_executable"], "PYTHON_EXECUTABLE_INVALID")).absolute()
        current_executable = Path(current_python_executable or sys.executable).absolute()
        if os.path.normcase(str(python_executable)) != os.path.normcase(str(current_executable)):
            raise ManifestValidationError("PYTHON_EXECUTABLE_MISMATCH")
        expected_version = _text(manifest["python_version"], "PYTHON_VERSION_INVALID", max_len=64)
        actual_version = current_python_version or platform.python_version()
        if expected_version != actual_version:
            raise ManifestValidationError("PYTHON_VERSION_MISMATCH")
        expected_impl = _text(manifest["python_implementation"], "PYTHON_IMPLEMENTATION_INVALID", max_len=64)
        actual_impl = current_python_implementation or platform.python_implementation()
        if expected_impl != actual_impl:
            raise ManifestValidationError("PYTHON_IMPLEMENTATION_MISMATCH")
        expected_arch = _text(manifest["python_architecture"], "PYTHON_ARCHITECTURE_INVALID", max_len=32)
        actual_arch = current_python_architecture or ("64" if sys.maxsize > 2**32 else "32")
        if expected_arch != actual_arch:
            raise ManifestValidationError("PYTHON_ARCHITECTURE_MISMATCH")

        harness_hash = _sha(manifest["harness_sha256"], "HARNESS_SHA_INVALID")
        schema_hash = _sha(manifest["schema_sha256"], "SCHEMA_SHA_INVALID")
        config_hash = _sha(manifest["config_sha256"], "CONFIG_SHA_INVALID")
        _identity_file(root, manifest["harness_path"], harness_hash, "HARNESS_IDENTITY_MISMATCH")
        _identity_file(root, manifest["schema_path"], schema_hash, "SCHEMA_IDENTITY_MISMATCH")
        _identity_file(root, manifest["config_path"], config_hash, "CONFIG_IDENTITY_MISMATCH")

        result = ManifestValidationResult(
            verdict="PREFLIGHT_READY_FOR_APPROVED_TEST",
            reason_codes=(),
            manifest_sha256=digest,
            approval_id=approval_id,
            run_id=_run_id,
            resolved_paths={
                "run_root": str(run_root),
                "sqlite": str(sqlite_path),
                "realtime_root": str(realtime_path),
                "evidence": str(evidence_path),
            },
            code_identity_verified=True,
            schema_identity_verified=True,
            config_identity_verified=True,
            approval_verified=True,
            side_effects_performed=False,
            runtime_constructed=False,
            database_opened=False,
            network_started=False,
            activation_authorized=False,
        )
        return result
    except ManifestValidationError as exc:
        reasons.append(str(exc))
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
        reasons.append("MANIFEST_VALIDATION_INPUT_INVALID")
    return ManifestValidationResult(
        verdict="BLOCKED",
        reason_codes=tuple(dict.fromkeys(reasons or ["MANIFEST_VALIDATION_BLOCKED"])),
        side_effects_performed=False,
        runtime_constructed=False,
        database_opened=False,
        network_started=False,
        activation_authorized=False,
    )
