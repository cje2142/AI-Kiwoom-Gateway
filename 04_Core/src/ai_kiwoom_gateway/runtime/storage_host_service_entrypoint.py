"""Fail-closed Windows SCM entrypoint for the approved read-only Storage Host.

The activation file is immutable input to this process and is SHA-256 pinned
by the SCM ImagePath installed by an administrator. This module connects to
SCM before performing LocalService, activation, Adapter, storage, DB, schema,
or capability preflight. Those checks run in the SCM service-main callback
while the service reports START_PENDING. It never creates paths or databases
and never starts Adapter/Consumer.
"""
from __future__ import annotations

import argparse
import ctypes
from datetime import datetime, timezone
import hashlib
import json
import ntpath
import os
from pathlib import Path
import stat
import sys
from typing import Any

# Let the SCM-launched Python runtime execute this source entrypoint without
# relying on a caller-controlled PYTHONPATH.
_SOURCE_ROOT = Path(__file__).resolve().parents[2]
if str(_SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(_SOURCE_ROOT))

from ai_kiwoom_gateway.runtime.storage_host_service import (
    run_windows_storage_host_service,
)


class StorageHostActivationError(RuntimeError):
    """Raised when an activation input or runtime precondition is not proven."""

_DIAGNOSTIC_FILENAMES = ("service_failure.json", "runner_failure.json")
_FILE_ATTRIBUTE_REPARSE_POINT = 0x0400


def _require_no_reparse_path(path: Path) -> None:
    """Reject missing or reparse-point components without following links."""
    absolute = Path(os.path.abspath(path))
    components = list(reversed((absolute, *absolute.parents)))
    for component in components:
        try:
            metadata = component.lstat()
        except FileNotFoundError as exc:
            raise StorageHostActivationError(
                f"diagnostic path component is missing: {component.name}"
            ) from exc
        attributes = getattr(metadata, "st_file_attributes", 0)
        if stat.S_ISLNK(metadata.st_mode) or attributes & _FILE_ATTRIBUTE_REPARSE_POINT:
            raise StorageHostActivationError(
                f"diagnostic path contains a reparse point: {component.name}"
            )


def _require_existing_diagnostic_file(path: Path, runtime_root: Path) -> None:
    """Require one fixed, existing regular diagnostic file under runtime_root."""
    root = Path(os.path.abspath(runtime_root))
    target = Path(os.path.abspath(path))
    if target.parent != root or target.name not in _DIAGNOSTIC_FILENAMES:
        raise StorageHostActivationError(
            "diagnostic path must be a fixed file directly under the activation directory"
        )
    _require_no_reparse_path(root)
    try:
        metadata = target.lstat()
    except FileNotFoundError as exc:
        raise StorageHostActivationError(
            f"required diagnostic file is missing: {target.name}"
        ) from exc
    attributes = getattr(metadata, "st_file_attributes", 0)
    if stat.S_ISLNK(metadata.st_mode) or attributes & _FILE_ATTRIBUTE_REPARSE_POINT:
        raise StorageHostActivationError(
            f"diagnostic path contains a reparse point: {target.name}"
        )
    if not stat.S_ISREG(metadata.st_mode):
        raise StorageHostActivationError(
            f"required diagnostic path is not a regular file: {target.name}"
        )


def _require_diagnostic_files(runtime_root: Path) -> None:
    """Fail closed unless both pre-provisioned diagnostic files are safe."""
    root = Path(os.path.abspath(runtime_root))
    _require_no_reparse_path(root)
    for filename in _DIAGNOSTIC_FILENAMES:
        _require_existing_diagnostic_file(root / filename, root)


def _write_service_diagnostic(
    path: Path,
    *,
    stage: str,
    exc: BaseException | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    """Write bounded startup diagnostics without touching stored event data."""
    _require_existing_diagnostic_file(path, path.parent)
    message = None
    exception_type = None
    cause = exc.__cause__ if exc is not None else None
    if exc is not None:
        message = str(exc).replace("\r", " ").replace("\n", " ")[:1024]
        exception_type = type(exc).__name__[:128]
    report = {
        "stage": stage,
        "exception_type": exception_type,
        "message": message,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }
    if cause is not None:
        report["cause_exception_type"] = type(cause).__name__[:128]
        report["cause_message"] = (
            str(cause).replace("\r", " ").replace("\n", " ")[:1024]
        )
    if details is not None:
        keys = (
            "runner_state", "failure_type", "failure_message", "last_event_count",
            "last_persisted_count", "last_sequence", "last_continuity_status",
            "last_overflow_detected",
        )
        report["polling"] = {key: details.get(key) for key in keys}
    with path.open("w", encoding="utf-8") as stream:
        stream.write(json.dumps(report, ensure_ascii=True, separators=(",", ":")))
        stream.flush()
        os.fsync(stream.fileno())


_REQUIRED = {
    "version", "enabled", "activation_authorized", "mode", "service_name",
    "service_identity", "repository_root", "storage_root", "volume_identity",
    "database_sha256", "database_wal_sha256", "database_shm_sha256", "entrypoint_sha256", "schema_relative_path", "schema_version",
    "schema_git_blob_sha", "source_identity", "collector_id", "host_instance_id",
    "session_id", "config_hash", "storage_target_id", "store_factory_capability_id", "release_evidence_id",
    "database_open_authorization_id", "integrity_evidence_id",
    "backup_restore_evidence_id", "acl_write_probe_evidence_id",
    "owner_approval_reference", "g2_target_evidence_reference",
    "read_only", "execution_enabled", "orders_authorized",
    "market_capture_enabled", "auto_start", "network_start_allowed",
    "live_subscription_allowed", "initial_cursor", "initial_raw_count",
    "queue_maxsize", "sequence_range_size", "realtime_max_events",
    "poll_interval_sec", "batch_limit",
}

PERSISTENT_OWNER_APPROVAL_REFERENCE = "issue-229-comment-7574725907"
_G5_BOUNDED_OWNER_APPROVAL_REFERENCE = "issue-229-comment-7546845784"

_APPROVALS = {
    "g2_target_evidence_reference": "issue-229-comment-7536194526",
    "database_open_authorization_id": "issue-229-comment-7536194526",
    "integrity_evidence_id": "issue-229-comment-7545820519",
    "backup_restore_evidence_id": "issue-229-comment-7506185694",
    "acl_write_probe_evidence_id": "issue-229-comment-7536194526",
}


def parse_activation_json(content: str) -> dict[str, Any]:
    """Parse the pinned activation record, rejecting duplicate/unknown keys."""
    def pairs_hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise StorageHostActivationError(f"duplicate activation field: {key}")
            result[key] = value
        return result

    try:
        value = json.loads(content, object_pairs_hook=pairs_hook)
    except StorageHostActivationError:
        raise
    except (TypeError, json.JSONDecodeError) as exc:
        raise StorageHostActivationError("activation record is not valid JSON") from exc
    if not isinstance(value, dict):
        raise StorageHostActivationError("activation record root must be an object")
    missing = _REQUIRED - set(value)
    unknown = set(value) - _REQUIRED
    if missing or unknown:
        raise StorageHostActivationError(
            f"activation fields mismatch; missing={sorted(missing)}, unknown={sorted(unknown)}"
        )
    return value


def _require_text(record: dict[str, Any], field: str) -> str:
    value = record[field]
    if not isinstance(value, str) or not value or value != value.strip():
        raise StorageHostActivationError(f"{field} must be non-empty text without surrounding whitespace")
    return value


def validate_activation_record(record: dict[str, Any], *, current_identity: str) -> None:
    """Validate strict one-session production gates before any Store open."""
    if record["version"] != "0.1":
        raise StorageHostActivationError("activation version must be 0.1")
    if record["enabled"] is not True or record["activation_authorized"] is not True:
        raise StorageHostActivationError("activation is disabled or lacks owner authorization")
    if record["mode"] != "OPENAPI_FUTURES_READ_ONLY":
        raise StorageHostActivationError("mode must be OPENAPI_FUTURES_READ_ONLY")
    if record["service_name"] != "AIKiwoomStorageHost":
        raise StorageHostActivationError("service_name does not match the reviewed SCM service")
    if record["service_identity"] != r"NT AUTHORITY\LOCAL SERVICE":
        raise StorageHostActivationError("service identity must be NT AUTHORITY\\LocalService")
    for field, expected in _APPROVALS.items():
        if record[field] != expected:
            raise StorageHostActivationError(f"{field} is not a verified Issue #229 evidence reference")
    owner_reference = record["owner_approval_reference"]
    realtime_max_events = record["realtime_max_events"]
    if realtime_max_events is None:
        if owner_reference != PERSISTENT_OWNER_APPROVAL_REFERENCE:
            raise StorageHostActivationError(
                "persistent activation requires its dedicated Issue #229 owner approval reference"
            )
    else:
        if (
            not isinstance(realtime_max_events, int)
            or isinstance(realtime_max_events, bool)
            or realtime_max_events <= 0
        ):
            raise StorageHostActivationError("bounded G5 realtime_max_events must be a positive integer")
        if owner_reference != _G5_BOUNDED_OWNER_APPROVAL_REFERENCE:
            raise StorageHostActivationError(
                "bounded G5 activation requires its distinct bounded approval reference"
            )
    if record["store_factory_capability_id"] != "g2-dedicated-existing-db-read-only-v1":
        raise StorageHostActivationError("Store Factory capability ID is not the reviewed G2 capability")
    for flag in ("read_only", "network_start_allowed", "live_subscription_allowed"):
        if record[flag] is not True:
            raise StorageHostActivationError(f"{flag} must be explicitly true")
    for flag in ("execution_enabled", "orders_authorized", "market_capture_enabled", "auto_start"):
        if record[flag] is not False:
            raise StorageHostActivationError(f"{flag} must remain false")
    if record["source_identity"] != current_identity:
        raise StorageHostActivationError("activation SourceIdentity does not match current Adapter status")
    if record["collector_id"] != "kiwoom-openapi-windows-futures":
        raise StorageHostActivationError("collector_id does not match the approved futures Collector")
    if record["schema_version"] != "0.2" or record["schema_git_blob_sha"] != "b3875222347ad71d43ffc62a5744a1719940655b":
        raise StorageHostActivationError("schema version/blob pin mismatch")
    if not isinstance(record["initial_cursor"], int) or isinstance(record["initial_cursor"], bool) or record["initial_cursor"] < 0:
        raise StorageHostActivationError("initial_cursor must be a non-negative integer")
    if not isinstance(record["initial_raw_count"], int) or isinstance(record["initial_raw_count"], bool) or record["initial_raw_count"] < 0:
        raise StorageHostActivationError("initial_raw_count must be a non-negative integer")
    for field in ("queue_maxsize", "sequence_range_size", "batch_limit"):
        if not isinstance(record[field], int) or isinstance(record[field], bool) or record[field] <= 0:
            raise StorageHostActivationError(f"{field} must be a positive integer")
    if not isinstance(record["poll_interval_sec"], (int, float)) or isinstance(record["poll_interval_sec"], bool) or record["poll_interval_sec"] <= 0:
        raise StorageHostActivationError("poll_interval_sec must be positive")
    if record["batch_limit"] > 500:
        raise StorageHostActivationError("batch_limit exceeds the approved bounded batch size")
    for field in (
        "repository_root", "storage_root", "volume_identity", "database_sha256",
        "schema_relative_path", "host_instance_id", "session_id", "config_hash",
        "storage_target_id", "store_factory_capability_id", "release_evidence_id", "database_open_authorization_id",
        "integrity_evidence_id", "backup_restore_evidence_id", "acl_write_probe_evidence_id",
        "owner_approval_reference", "g2_target_evidence_reference",
    ):
        _require_text(record, field)
    digest = record["database_sha256"]
    if len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest):
        raise StorageHostActivationError("database_sha256 must be lowercase SHA-256 hex")
    for field in ("database_wal_sha256", "database_shm_sha256"):
        sidecar_digest = record[field]
        if sidecar_digest is not None and (
            not isinstance(sidecar_digest, str)
            or len(sidecar_digest) != 64
            or any(ch not in "0123456789abcdef" for ch in sidecar_digest)
        ):
            raise StorageHostActivationError(f"{field} must be null or lowercase SHA-256 hex")
    entrypoint_digest = record["entrypoint_sha256"]
    if len(entrypoint_digest) != 64 or any(ch not in "0123456789abcdef" for ch in entrypoint_digest):
        raise StorageHostActivationError("entrypoint_sha256 must be lowercase SHA-256 hex")


async def _verify_adapter_status(record: dict[str, Any]) -> None:
    from ai_kiwoom_gateway.openapi_windows.client import OpenApiWindowsClient

    try:
        client = OpenApiWindowsClient(base_url="http://127.0.0.1:18765", timeout_sec=3.0)
        try:
            status = await client.status()
        finally:
            await client.aclose()
    except Exception as exc:
        raise StorageHostActivationError("localhost Adapter status is unavailable") from exc
    if status.get("State") != "READY" or status.get("Connected") is not True:
        raise StorageHostActivationError("Adapter is not READY and connected")
    if status.get("RealtimeRegistered") is not True:
        raise StorageHostActivationError("Adapter futures realtime registration is not ready")
    if status.get("ExecutionEnabled") is not False:
        raise StorageHostActivationError("Adapter execution must remain disabled")
    if status.get("SourceIdentity") != record["source_identity"]:
        raise StorageHostActivationError("current Adapter SourceIdentity changed")
    sequence = status.get("AdapterSequence")
    if not isinstance(sequence, int) or sequence < record["initial_cursor"]:
        raise StorageHostActivationError("Adapter sequence is behind the approved durable cursor")


def _verify_database_metadata(record: dict[str, Any], database_path: str) -> None:
    import apsw

    def file_sha256(path: Path) -> str | None:
        if not path.exists():
            return None
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()

    database = Path(database_path)
    actual_hash = file_sha256(database)
    if actual_hash != record["database_sha256"]:
        raise StorageHostActivationError("existing DB SHA-256 differs from approved Gate A hash")
    if file_sha256(Path(str(database) + "-wal")) != record["database_wal_sha256"]:
        raise StorageHostActivationError("existing DB WAL changed after the approved preflight")
    if file_sha256(Path(str(database) + "-shm")) != record["database_shm_sha256"]:
        raise StorageHostActivationError("existing DB SHM changed after the approved preflight")
    connection = None
    try:
        connection = apsw.Connection(database_path, flags=apsw.SQLITE_OPEN_READONLY)
        connection.execute("PRAGMA query_only=ON")
        if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise StorageHostActivationError("existing DB integrity_check failed")
        schema = connection.execute(
            "SELECT value FROM schema_meta WHERE key='storage_schema_version'"
        ).fetchone()
        if schema != ("0.2",):
            raise StorageHostActivationError("existing DB schema is not 0.2")
        collector = record["collector_id"]
        raw = connection.execute(
            "SELECT COUNT(*), MIN(collector_sequence), MAX(collector_sequence) FROM raw_capture WHERE collector_id=?",
            (collector,),
        ).fetchone()
        cursor = list(connection.execute(
            "SELECT last_adapter_sequence FROM source_cursor_checkpoint WHERE source_identity=? AND collector_id=?",
            (record["source_identity"], collector),
        ))
        if int(raw[0]) != record["initial_raw_count"]:
            raise StorageHostActivationError("existing Raw count differs from approved baseline")
        if len(cursor) != 1 or int(cursor[0][0]) != record["initial_cursor"]:
            raise StorageHostActivationError("existing durable cursor differs from approved baseline")
        # Raw rows belong to capture sessions, while durable cursors are keyed
        # by SourceIdentity. A new StreamEpoch starts at sequence zero even when
        # the same collector already has Raw rows from an older epoch. The
        # pinned database hash and baseline Raw count protect the existing data;
        # do not equate its global max sequence with this epoch's cursor.
    finally:
        if connection is not None:
            connection.close()


def _require_local_service_token() -> None:
    """Verify the current Windows token SID is the built-in LocalService SID."""
    if os.name != "nt":
        raise OSError("Windows service token check requires Windows")
    from ctypes import wintypes

    TOKEN_QUERY = 0x0008
    TOKEN_USER_CLASS = 1
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    token = wintypes.HANDLE()
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    advapi32.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
    advapi32.OpenProcessToken.restype = wintypes.BOOL
    advapi32.GetTokenInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    advapi32.GetTokenInformation.restype = wintypes.BOOL
    advapi32.ConvertSidToStringSidW.argtypes = [wintypes.LPVOID, ctypes.POINTER(wintypes.LPWSTR)]
    advapi32.ConvertSidToStringSidW.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    if not advapi32.OpenProcessToken(kernel32.GetCurrentProcess(), TOKEN_QUERY, ctypes.byref(token)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        required = wintypes.DWORD()
        advapi32.GetTokenInformation(token, TOKEN_USER_CLASS, None, 0, ctypes.byref(required))
        buffer = ctypes.create_string_buffer(required.value)
        if not advapi32.GetTokenInformation(token, TOKEN_USER_CLASS, buffer, required.value, ctypes.byref(required)):
            raise ctypes.WinError(ctypes.get_last_error())
        sid_pointer = ctypes.cast(buffer, ctypes.POINTER(ctypes.c_void_p))[0]
        sid_text = wintypes.LPWSTR()
        if not advapi32.ConvertSidToStringSidW(sid_pointer, ctypes.byref(sid_text)):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            if sid_text.value != "S-1-5-19":
                raise StorageHostActivationError("service process token is not NT AUTHORITY\\LocalService")
        finally:
            kernel32.LocalFree.argtypes = [wintypes.HLOCAL]
            kernel32.LocalFree.restype = wintypes.HLOCAL
            kernel32.LocalFree(sid_text)
    finally:
        kernel32.CloseHandle(token)


def run_from_activation_file(
    *,
    activation_file: str,
    expected_sha256: str,
    repository_root: str,
    current_identity: str | None = None,
) -> None:
    """Connect to SCM first; perform all operational preflight in service-main."""
    if os.name != "nt":
        raise OSError("production Storage Host service entrypoint requires Windows")

    activation_path = Path(activation_file)
    diagnostic_path = activation_path.parent / "service_failure.json"

    async def application_factory():
        # This factory is invoked only after StartServiceCtrlDispatcherW has
        # connected this process to SCM and START_PENDING has been published.
        _require_local_service_token()
        # Check both fixed diagnostic targets before Activation, Adapter, DB,
        # Store Factory or Host composition. LocalService never creates them.
        _require_diagnostic_files(activation_path.parent)
        data = activation_path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if digest != expected_sha256:
            raise StorageHostActivationError(
                "activation file SHA-256 does not match SCM ImagePath pin"
            )
        record = parse_activation_json(data.decode("utf-8"))
        entrypoint_digest = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        if entrypoint_digest != record["entrypoint_sha256"]:
            raise StorageHostActivationError(
                "entrypoint source SHA-256 does not match the approved release pin"
            )
        adapter_identity = current_identity or record.get("source_identity")
        validate_activation_record(record, current_identity=adapter_identity)
        resolved_repository_root = str(Path(repository_root).resolve())
        if os.path.normcase(resolved_repository_root) != os.path.normcase(
            str(Path(record["repository_root"]).resolve())
        ):
            raise StorageHostActivationError(
                "repository root does not match activation record"
            )

        # Import operational dependencies only after SCM registration. This
        # keeps Python module import and dependency initialization out of the
        # SCM connection window.
        from ai_kiwoom_gateway.runtime.openapi_futures_application import (
            build_openapi_futures_storage_application,
        )
        from ai_kiwoom_gateway.runtime.openapi_futures_config import (
            ExistingDatabaseOpenEvidence,
            authorize_existing_storage_open,
            parse_openapi_futures_config_json,
        )
        from ai_kiwoom_gateway.runtime.storage_path_policy import (
            validate_storage_target,
        )
        from ai_kiwoom_gateway.runtime.windows_storage_inspector import (
            create_windows_inspector,
        )
        from ai_kiwoom_gateway.storage.exclusive_sqlite_factory import (
            ApprovedExistingDatabaseTarget,
            WindowsExclusiveAPSWDatabaseFactory,
        )

        inspector = create_windows_inspector()
        forbidden = (
            str(
                Path(resolved_repository_root)
                / "runtime_data"
                / "market_capture"
                / "market_raw.sqlite3"
            ),
            str(
                Path(resolved_repository_root)
                / "runtime_data"
                / "storage_host_v0.1"
                / "storage_raw.sqlite3"
            ),
        )
        target = validate_storage_target(
            environment="PRODUCTION",
            approved_root=record["storage_root"],
            repository_root=resolved_repository_root,
            forbidden_database_paths=forbidden,
            expected_volume_identity=record["volume_identity"],
            inspector=inspector,
        )
        if ntpath.normcase(ntpath.normpath(target.database_path)) != ntpath.normcase(
            ntpath.normpath(
                ntpath.join(record["storage_root"], "storage_raw.sqlite3")
            )
        ):
            raise StorageHostActivationError(
                "validated DB path is not the exact approved target"
            )

        await _verify_adapter_status(record)
        _verify_database_metadata(record, target.database_path)

        schema_path = str(
            Path(resolved_repository_root) / record["schema_relative_path"]
        )
        schema_bytes = Path(schema_path).read_bytes().replace(b"\r\n", b"\n")
        schema_blob = hashlib.sha1(
            b"blob "
            + str(len(schema_bytes)).encode("ascii")
            + b"\0"
            + schema_bytes
        ).hexdigest()
        if schema_blob != record["schema_git_blob_sha"]:
            raise StorageHostActivationError(
                "schema Git blob does not match reviewed pin"
            )

        config_json = json.dumps(
            {
                "version": "0.1",
                "environment": "PRODUCTION",
                "collector_id": record["collector_id"],
                "host_instance_id": record["host_instance_id"],
                "config_hash": record["config_hash"],
                "queue_maxsize": record["queue_maxsize"],
                "sequence_range_size": record["sequence_range_size"],
                "realtime_max_events": record["realtime_max_events"],
                "execution_enabled": False,
                "orders_authorized": False,
                "market_capture_enabled": False,
                "auto_start": False,
            }
        )
        config = parse_openapi_futures_config_json(
            config_json,
            storage_target=target,
            schema_path=schema_path,
            schema_git_blob_sha=schema_blob,
            source_identity=record["source_identity"],
            release_evidence_id=record["release_evidence_id"],
            storage_target_id=record["storage_target_id"],
        )
        open_target = ApprovedExistingDatabaseTarget(
            canonical_path=target.database_path,
            approved_volume_identity=target.volume_identity,
            environment="PRODUCTION",
            database_open_authorization_id=record[
                "database_open_authorization_id"
            ],
            database_sha256=record["database_sha256"],
            schema_version="0.2",
        )
        db_factory = WindowsExclusiveAPSWDatabaseFactory(inspector=inspector)
        store_factory = lambda _path: db_factory.open_existing_store(open_target)
        evidence = ExistingDatabaseOpenEvidence(
            database_open_authorization_id=record[
                "database_open_authorization_id"
            ],
            storage_target_id=record["storage_target_id"],
            volume_identity=target.volume_identity,
            store_factory_capability_id=record["store_factory_capability_id"],
            database_sha256=record["database_sha256"],
            schema_version="0.2",
            schema_git_blob_sha=record["schema_git_blob_sha"],
            integrity_evidence_id=record["integrity_evidence_id"],
            backup_restore_evidence_id=record["backup_restore_evidence_id"],
            acl_write_probe_evidence_id=record["acl_write_probe_evidence_id"],
            service_identity=record["service_identity"],
        )
        capability = authorize_existing_storage_open(
            config=config,
            evidence=evidence,
            store_factory=store_factory,
        )
        return build_openapi_futures_storage_application(
            config=config,
            store_factory_capability=capability,
            session_id=record["session_id"],
            runner_failure_reporter=lambda details: _write_service_diagnostic(
                activation_path.parent / "runner_failure.json",
                stage="RUNNER_FAILED",
                details=details,
            ),
        )

    # Keep this call intentionally before all activation, Adapter, filesystem,
    # SQLite, and application-composition work. The SCM now owns startup from
    # the beginning, so its 30-second service-dispatch connection timeout is
    # not consumed by preflight.
    run_windows_storage_host_service(
        service_name="AIKiwoomStorageHost",
        application_factory=application_factory,
        failure_reporter=lambda exc: _write_service_diagnostic(
            diagnostic_path, stage="SCM_START_FAILED", exc=exc
        ),
        startup_timeout_sec=30,
        shutdown_timeout_sec=30,
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--activation-file", required=True)
    parser.add_argument("--activation-sha256", required=True)
    parser.add_argument("--repository-root", required=True)
    args = parser.parse_args()
    run_from_activation_file(
        activation_file=args.activation_file,
        expected_sha256=args.activation_sha256,
        repository_root=args.repository_root,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
