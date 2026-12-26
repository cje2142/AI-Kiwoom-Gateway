import asyncio
import hashlib
import json
import importlib.util
from pathlib import Path
import sys

import pytest

from ai_kiwoom_gateway.openapi_windows.client import OpenApiWindowsClient
from ai_kiwoom_gateway.runtime.storage_host_service_entrypoint import (
    StorageHostActivationError,
    _verify_database_metadata,
    _write_service_diagnostic,
    parse_activation_json,
    run_from_activation_file,
    validate_activation_record,
)


IDENTITY = "11111111-1111-4111-8111-111111111111/22222222-2222-4222-8222-222222222222"

_METADATA_HELPER = (
    Path(__file__).resolve().parents[3]
    / "10_Ops" / "scripts" / "g5_readonly_db_metadata.py"
)
_HELPER_SPEC = importlib.util.spec_from_file_location("g5_readonly_db_metadata", _METADATA_HELPER)
_HELPER = importlib.util.module_from_spec(_HELPER_SPEC)
sys.modules[_HELPER_SPEC.name] = _HELPER
_HELPER_SPEC.loader.exec_module(_HELPER)


def activation_record():
    return {
        "version": "0.1",
        "enabled": True,
        "activation_authorized": True,
        "mode": "OPENAPI_FUTURES_READ_ONLY",
        "service_name": "AIKiwoomStorageHost",
        "service_identity": r"NT AUTHORITY\LOCAL SERVICE",
        "repository_root": r"D:\repo",
        "storage_root": r"D:\storage",
        "volume_identity": r"\\?\Volume{00000000-0000-0000-0000-000000000000}",
        "database_sha256": "a" * 64,
        "database_wal_sha256": None,
        "database_shm_sha256": None,
        "entrypoint_sha256": "c" * 64,
        "schema_relative_path": r"04_Core\storage\schema_v0.2.sql",
        "schema_version": "0.2",
        "schema_git_blob_sha": "b3875222347ad71d43ffc62a5744a1719940655b",
        "source_identity": IDENTITY,
        "collector_id": "kiwoom-openapi-windows-futures",
        "host_instance_id": "g5-test-host",
        "session_id": "g5-test-session",
        "config_hash": "g5-test-config",
        "storage_target_id": "g2-target-test",
        "store_factory_capability_id": "g2-dedicated-existing-db-read-only-v1",
        "release_evidence_id": "pr-249-test-head",
        "database_open_authorization_id": "issue-229-comment-7536194526",
        "integrity_evidence_id": "issue-229-comment-7545820519",
        "backup_restore_evidence_id": "issue-229-comment-7506185694",
        "acl_write_probe_evidence_id": "issue-229-comment-7536194526",
        "owner_approval_reference": "issue-229-comment-7980958244",
        "g2_target_evidence_reference": "issue-229-comment-7536194526",
        "read_only": True,
        "execution_enabled": False,
        "orders_authorized": False,
        "market_capture_enabled": False,
        "auto_start": False,
        "network_start_allowed": True,
        "live_subscription_allowed": True,
        "initial_cursor": 132,
        "initial_raw_count": 132,
        "queue_maxsize": 1024,
        "sequence_range_size": 10000,
        "realtime_max_events": None,
        "poll_interval_sec": 1.0,
        "batch_limit": 500,
    }


def test_activation_manifest_accepts_exact_read_only_gate_record():
    record = parse_activation_json(json.dumps(activation_record()))
    validate_activation_record(record, current_identity=IDENTITY)


def test_activation_manifest_accepts_personal_owner_policy_reference():
    record = activation_record()
    record["owner_approval_reference"] = "issue-229-comment-7980958244"
    record["realtime_max_events"] = None
    validate_activation_record(record, current_identity=IDENTITY)


def test_activation_manifest_rejects_historical_owner_reference():
    record = activation_record()
    record["owner_approval_reference"] = "issue-229-comment-7574725907"
    with pytest.raises(StorageHostActivationError, match="persistent activation requires"):
        validate_activation_record(record, current_identity=IDENTITY)


def test_activation_manifest_rejects_bounded_g5_scope_for_personal_baseline():
    record = activation_record()
    record["realtime_max_events"] = 500
    with pytest.raises(StorageHostActivationError, match="bounded G5 activation requires"):
        validate_activation_record(record, current_identity=IDENTITY)


def test_activation_manifest_rejects_g5_approval_for_persistent_ingestion():
    record = activation_record()
    record["owner_approval_reference"] = "issue-229-comment-7546845784"
    with pytest.raises(StorageHostActivationError, match="persistent activation requires"):
        validate_activation_record(record, current_identity=IDENTITY)


def test_activation_manifest_rejects_persistent_approval_for_bounded_g5():
    record = activation_record()
    record["realtime_max_events"] = 500
    with pytest.raises(StorageHostActivationError, match="bounded G5 activation requires"):
        validate_activation_record(record, current_identity=IDENTITY)


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("activation_authorized", False, "lacks owner authorization"),
        ("mode", "SYNTHETIC_ONLY", "OPENAPI_FUTURES_READ_ONLY"),
        ("source_identity", "different-epoch", "SourceIdentity"),
        ("execution_enabled", True, "execution_enabled"),
        ("orders_authorized", True, "orders_authorized"),
        ("initial_cursor", True, "initial_cursor"),
        ("batch_limit", 501, "bounded batch size"),
        ("owner_approval_reference", "issue-229-unverified-comment", "persistent activation requires"),
        ("store_factory_capability_id", "other-capability", "reviewed G2 capability"),
    ],
)
def test_activation_manifest_fails_closed_on_gate_mismatch(field, value, message):
    record = activation_record()
    record[field] = value
    with pytest.raises(StorageHostActivationError, match=message):
        validate_activation_record(record, current_identity=IDENTITY)


@pytest.mark.parametrize("field", ["database_sha256", "entrypoint_sha256"])
def test_activation_manifest_rejects_malformed_required_hashes(field):
    record = activation_record()
    record[field] = "not-a-sha256"
    with pytest.raises(StorageHostActivationError, match=f"{field}.*SHA-256"):
        validate_activation_record(record, current_identity=IDENTITY)


@pytest.mark.parametrize("field", ["database_wal_sha256", "database_shm_sha256"])
def test_activation_manifest_accepts_explicit_null_sidecar_hashes(field):
    record = activation_record()
    record[field] = None
    validate_activation_record(record, current_identity=IDENTITY)


@pytest.mark.parametrize("field", ["database_wal_sha256", "database_shm_sha256"])
def test_activation_manifest_rejects_malformed_sidecar_hashes(field):
    record = activation_record()
    record[field] = "not-a-sha256"
    with pytest.raises(StorageHostActivationError, match=f"{field}.*SHA-256"):
        validate_activation_record(record, current_identity=IDENTITY)


@pytest.mark.parametrize("field", ["database_wal_sha256", "database_shm_sha256"])
def test_activation_manifest_rejects_uppercase_sidecar_hashes(field):
    record = activation_record()
    record[field] = "A" * 64
    with pytest.raises(StorageHostActivationError, match=f"{field}.*SHA-256"):
        validate_activation_record(record, current_identity=IDENTITY)


@pytest.mark.parametrize("field", ["database_sha256", "database_wal_sha256", "database_shm_sha256"])
def test_activation_manifest_parser_requires_all_database_hash_keys(field):
    record = activation_record()
    del record[field]
    with pytest.raises(StorageHostActivationError, match="fields mismatch"):
        parse_activation_json(json.dumps(record))


def test_ops_manager_manifest_emits_all_required_database_hash_fields():
    repository_root = Path(__file__).resolve().parents[3]
    manager_path = repository_root / "10_Ops" / "scripts" / "manage_storage_ingestion_host.ps1"
    manager = manager_path.read_text(encoding="utf-8-sig")
    required = {
        "database_sha256",
        "database_wal_sha256",
        "database_shm_sha256",
        "entrypoint_sha256",
    }
    for field in required:
        assert field in manager
    assert "$databaseHash = (Get-FileHash -LiteralPath $database -Algorithm SHA256).Hash.ToLowerInvariant()" in manager
    assert "$walHash = Get-OptionalSha256 ($database + '-wal')" in manager
    assert "$shmHash = Get-OptionalSha256 ($database + '-shm')" in manager
    assert "database_sha256=$databaseHash" in manager
    assert "database_wal_sha256=$walHash" in manager
    assert "database_shm_sha256=$shmHash" in manager


def test_activation_parser_rejects_duplicate_and_unknown_fields():
    content = json.dumps(activation_record())
    with pytest.raises(StorageHostActivationError, match="unknown"):
        parse_activation_json(content[:-1] + ',"unexpected":true}')
    with pytest.raises(StorageHostActivationError, match="duplicate"):
        parse_activation_json('{"version":"0.1","version":"0.1"}')


def test_service_failure_report_is_bounded_metadata(tmp_path):
    report_path = tmp_path / "service_failure.json"
    _write_service_diagnostic(
        report_path,
        stage="SCM_START_FAILED",
        exc=RuntimeError("line one\n" + "x" * 2000),
    )
    report = json.loads(report_path.read_text(encoding="utf-8"))

    assert report["stage"] == "SCM_START_FAILED"
    assert report["exception_type"] == "RuntimeError"
    assert len(report["message"]) == 1024
    assert "\n" not in report["message"]
    assert set(report) == {"stage", "exception_type", "message", "timestamp_utc"}


def test_service_diagnostic_records_dispatch_stage(tmp_path):
    report_path = tmp_path / "service_failure.json"
    _write_service_diagnostic(report_path, stage="SCM_DISPATCHING")
    report = json.loads(report_path.read_text(encoding="utf-8"))

    assert report["stage"] == "SCM_DISPATCHING"
    assert report["exception_type"] is None
    assert report["message"] is None


@pytest.mark.parametrize("field", ["database_wal_sha256", "database_shm_sha256", "entrypoint_sha256"])
def test_activation_manifest_rejects_malformed_pinned_file_hashes(field):
    record = activation_record()
    record[field] = "not-a-sha256"
    with pytest.raises(StorageHostActivationError, match="SHA-256"):
        validate_activation_record(record, current_identity=IDENTITY)


def _create_hash_pinned_metadata_db(path: Path, *, source_identity: str = IDENTITY, cursor: int = 132):
    import apsw

    connection = apsw.Connection(str(path))
    connection.execute("CREATE TABLE schema_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    connection.execute("INSERT INTO schema_meta VALUES('storage_schema_version','0.2')")
    connection.execute(
        "CREATE TABLE raw_capture(collector_id TEXT, collector_sequence INTEGER, payload BLOB)"
    )
    connection.execute(
        "INSERT INTO raw_capture VALUES('kiwoom-openapi-windows-futures',1,X'CAFE')"
    )
    connection.execute(
        "CREATE TABLE source_cursor_checkpoint(source_identity TEXT, collector_id TEXT, last_adapter_sequence INTEGER)"
    )
    connection.execute(
        "INSERT INTO source_cursor_checkpoint VALUES(?,?,?)",
        (source_identity, "kiwoom-openapi-windows-futures", cursor),
    )
    connection.close()


def _pin_synthetic_database_and_sidecars(record: dict, database: Path):
    record["database_sha256"] = hashlib.sha256(database.read_bytes()).hexdigest()
    wal = Path(str(database) + "-wal")
    shm = Path(str(database) + "-shm")
    record["database_wal_sha256"] = hashlib.sha256(wal.read_bytes()).hexdigest() if wal.exists() else None
    record["database_shm_sha256"] = hashlib.sha256(shm.read_bytes()).hexdigest() if shm.exists() else None


def test_database_metadata_verifier_accepts_matching_db_and_absent_sidecars(tmp_path):
    database = tmp_path / "matching-db.sqlite3"
    _create_hash_pinned_metadata_db(database)
    record = activation_record()
    _pin_synthetic_database_and_sidecars(record, database)
    assert record["database_wal_sha256"] is None
    assert record["database_shm_sha256"] is None

    _verify_database_metadata(record, str(database))


def test_database_metadata_verifier_rejects_database_hash_mismatch(tmp_path):
    database = tmp_path / "db-mismatch.sqlite3"
    _create_hash_pinned_metadata_db(database)
    record = activation_record()
    _pin_synthetic_database_and_sidecars(record, database)
    record["database_sha256"] = "0" * 64

    with pytest.raises(StorageHostActivationError, match="DB SHA-256"):
        _verify_database_metadata(record, str(database))


@pytest.mark.parametrize(
    ("sidecar_suffix", "field", "message"),
    [
        ("-wal", "database_wal_sha256", "WAL"),
        ("-shm", "database_shm_sha256", "SHM"),
    ],
)
def test_database_metadata_verifier_rejects_sidecar_hash_mismatch(
    tmp_path, sidecar_suffix, field, message
):
    database = tmp_path / f"sidecar-{message.lower()}-mismatch.sqlite3"
    _create_hash_pinned_metadata_db(database)
    sidecar = Path(str(database) + sidecar_suffix)
    sidecar.write_bytes(b"synthetic-sidecar")
    record = activation_record()
    _pin_synthetic_database_and_sidecars(record, database)
    record[field] = "f" * 64

    with pytest.raises(StorageHostActivationError, match=f"DB {message} changed"):
        _verify_database_metadata(record, str(database))


@pytest.mark.parametrize(
    ("sidecar_suffix", "field", "message"),
    [
        ("-wal", "database_wal_sha256", "WAL"),
        ("-shm", "database_shm_sha256", "SHM"),
    ],
)
def test_database_metadata_verifier_rejects_sidecar_presence_change(
    tmp_path, sidecar_suffix, field, message
):
    database = tmp_path / f"sidecar-{message.lower()}-presence.sqlite3"
    _create_hash_pinned_metadata_db(database)
    record = activation_record()
    _pin_synthetic_database_and_sidecars(record, database)
    sidecar = Path(str(database) + sidecar_suffix)
    sidecar.write_bytes(b"new-sidecar")

    with pytest.raises(StorageHostActivationError, match=f"DB {message} changed"):
        _verify_database_metadata(record, str(database))


def test_verify_database_metadata_accepts_new_epoch_zero_with_existing_raw(tmp_path):
    import apsw

    database = tmp_path / "existing-raw-new-epoch.sqlite3"
    connection = apsw.Connection(str(database))
    connection.execute("CREATE TABLE schema_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    connection.execute("INSERT INTO schema_meta VALUES('storage_schema_version','0.2')")
    connection.execute("CREATE TABLE raw_capture(collector_id TEXT, collector_sequence INTEGER, payload BLOB)")
    connection.execute("INSERT INTO raw_capture VALUES('kiwoom-openapi-windows-futures',1,X'CAFE')")
    connection.execute("CREATE TABLE source_cursor_checkpoint(source_identity TEXT, collector_id TEXT, last_adapter_sequence INTEGER)")
    connection.execute(
        "INSERT INTO source_cursor_checkpoint VALUES(?,?,?)",
        (IDENTITY, "kiwoom-openapi-windows-futures", 0),
    )
    connection.close()

    record = activation_record()
    record["source_identity"] = IDENTITY
    record["initial_cursor"] = 0
    record["initial_raw_count"] = 0

    _verify_database_metadata(record, str(database))


def test_verify_database_metadata_rejects_cursor_mismatch(tmp_path):
    import apsw

    database = tmp_path / "cursor-mismatch.sqlite3"
    connection = apsw.Connection(str(database))
    connection.execute("CREATE TABLE schema_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    connection.execute("INSERT INTO schema_meta VALUES('storage_schema_version','0.2')")
    connection.execute("CREATE TABLE raw_capture(collector_id TEXT, collector_sequence INTEGER, payload BLOB)")
    connection.execute("CREATE TABLE source_cursor_checkpoint(source_identity TEXT, collector_id TEXT, last_adapter_sequence INTEGER)")
    connection.execute(
        "INSERT INTO source_cursor_checkpoint VALUES(?,?,?)",
        (IDENTITY, "kiwoom-openapi-windows-futures", 1),
    )
    connection.close()

    record = activation_record()
    record["source_identity"] = IDENTITY
    record["initial_cursor"] = 0
    record["initial_raw_count"] = 0

    with pytest.raises(StorageHostActivationError, match="durable cursor"):
        _verify_database_metadata(record, str(database))


def test_g5_metadata_helper_is_read_only_and_does_not_query_raw_payload(tmp_path):
    import apsw

    database = tmp_path / "g5-metadata.sqlite3"
    connection = apsw.Connection(str(database))
    connection.execute("CREATE TABLE schema_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    connection.execute("INSERT INTO schema_meta VALUES('storage_schema_version','0.2')")
    connection.execute("CREATE TABLE raw_capture(collector_id TEXT, collector_sequence INTEGER, payload BLOB)")
    connection.execute("INSERT INTO raw_capture VALUES('collector',1,X'CAFE')")
    connection.execute("CREATE TABLE source_cursor_checkpoint(source_identity TEXT, collector_id TEXT, last_adapter_sequence INTEGER)")
    connection.execute("INSERT INTO source_cursor_checkpoint VALUES('identity','collector',1)")
    connection.close()
    before = hashlib.sha256(database.read_bytes()).hexdigest()

    result = _HELPER.read_metadata(str(database), "identity", "collector")

    after = hashlib.sha256(database.read_bytes()).hexdigest()
    assert result == {
        "integrity": "ok",
        "schema": "0.2",
        "raw_count": 1,
        "raw_min": 1,
        "raw_max": 1,
        "cursor_count": 1,
        "cursor": 1,
    }
    assert after == before


def test_storage_host_accepts_zero_cursor_for_new_epoch_with_existing_raw(tmp_path):
    import apsw

    database = tmp_path / "new-epoch.sqlite3"
    connection = apsw.Connection(str(database))
    connection.execute("CREATE TABLE schema_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    connection.execute("INSERT INTO schema_meta VALUES('storage_schema_version','0.2')")
    connection.execute("CREATE TABLE raw_capture(collector_id TEXT, collector_sequence INTEGER)")
    connection.executemany(
        "INSERT INTO raw_capture VALUES('collector', ?)",
        ((sequence,) for sequence in range(1, 133)),
    )
    connection.execute(
        "CREATE TABLE source_cursor_checkpoint(source_identity TEXT, collector_id TEXT, last_adapter_sequence INTEGER)"
    )
    connection.execute("INSERT INTO source_cursor_checkpoint VALUES('new-epoch','collector',0)")
    connection.close()

    record = {
        "source_identity": "new-epoch",
        "collector_id": "collector",
        "initial_cursor": 0,
        "initial_raw_count": 132,
    }

    _verify_database_metadata(record, str(database))


def test_entrypoint_connects_to_scm_before_activation_preflight(monkeypatch, tmp_path):
    import ai_kiwoom_gateway.runtime.storage_host_service_entrypoint as entrypoint

    calls = []
    captured = {}

    monkeypatch.setattr(entrypoint.os, "name", "nt")
    monkeypatch.setattr(
        entrypoint,
        "_require_local_service_token",
        lambda: calls.append("local-service-token"),
    )

    def fake_dispatch(**kwargs):
        calls.append("scm-dispatch")
        captured.update(kwargs)

    monkeypatch.setattr(entrypoint, "run_windows_storage_host_service", fake_dispatch)

    entrypoint.run_from_activation_file(
        activation_file=str(tmp_path / "activation.json"),
        expected_sha256="a" * 64,
        repository_root=str(tmp_path),
    )

    assert calls == ["scm-dispatch"]
    assert captured["service_name"] == "AIKiwoomStorageHost"
    assert callable(captured["application_factory"])
    assert captured["failure_reporter"] is not None


@pytest.mark.asyncio
async def test_live_adapter_status_is_the_source_identity_trust_anchor(monkeypatch):
    import ai_kiwoom_gateway.runtime.storage_host_service_entrypoint as entrypoint

    calls = []

    class FakeAdapterClient:
        def __init__(self, **kwargs):
            calls.append("init")

        async def status(self):
            calls.append("status")
            return {
                "State": "READY",
                "Connected": True,
                "RealtimeRegistered": True,
                "ExecutionEnabled": False,
                "SourceIdentity": IDENTITY,
                "AdapterSequence": 132,
            }

        async def aclose(self):
            calls.append("close")

    monkeypatch.setattr(
        "ai_kiwoom_gateway.openapi_windows.client.OpenApiWindowsClient",
        FakeAdapterClient,
    )

    status = await entrypoint._read_current_adapter_status()
    assert status["SourceIdentity"] == IDENTITY
    assert calls == ["init", "status", "close"]


def test_adapter_status_verifier_rejects_activation_identity_mismatch():
    import ai_kiwoom_gateway.runtime.storage_host_service_entrypoint as entrypoint

    record = {"source_identity": IDENTITY, "initial_cursor": 132}
    live_status = {"SourceIdentity": "different-installation/different-epoch", "AdapterSequence": 132}
    with pytest.raises(StorageHostActivationError, match="SourceIdentity changed"):
        entrypoint._verify_adapter_status(record, live_status)


def test_adapter_status_verifier_rejects_sequence_behind_cursor():
    import ai_kiwoom_gateway.runtime.storage_host_service_entrypoint as entrypoint

    record = {"source_identity": IDENTITY, "initial_cursor": 132}
    live_status = {"SourceIdentity": IDENTITY, "AdapterSequence": 131}
    with pytest.raises(StorageHostActivationError, match="behind the approved durable cursor"):
        entrypoint._verify_adapter_status(record, live_status)


def test_adapter_status_verifier_rejects_boolean_sequence():
    import ai_kiwoom_gateway.runtime.storage_host_service_entrypoint as entrypoint

    record = {"source_identity": IDENTITY, "initial_cursor": 0}
    live_status = {"SourceIdentity": IDENTITY, "AdapterSequence": True}
    with pytest.raises(StorageHostActivationError, match="behind the approved durable cursor"):
        entrypoint._verify_adapter_status(record, live_status)


def test_entrypoint_does_not_fallback_to_activation_identity(monkeypatch, tmp_path):
    import ai_kiwoom_gateway.runtime.storage_host_service_entrypoint as entrypoint

    source = Path(entrypoint.__file__).read_text(encoding="utf-8")
    assert "current_identity or record.get(\"source_identity\")" not in source
    assert "adapter_status = await _read_current_adapter_status()" in source
    assert "validate_activation_record(record, current_identity=adapter_identity)" in source
    assert "_verify_adapter_status(record, adapter_status)" in source


def test_adapter_status_verifier_accepts_exact_live_identity_and_sequence():
    import ai_kiwoom_gateway.runtime.storage_host_service_entrypoint as entrypoint

    record = {"source_identity": IDENTITY, "initial_cursor": 132}
    live_status = {"SourceIdentity": IDENTITY, "AdapterSequence": 132}
    entrypoint._verify_adapter_status(record, live_status)


def test_adapter_status_verifier_rejects_identity_mismatch():
    import ai_kiwoom_gateway.runtime.storage_host_service_entrypoint as entrypoint

    record = {"source_identity": IDENTITY, "initial_cursor": 132}
    live_status = {
        "SourceIdentity": "different-installation/different-epoch",
        "AdapterSequence": 132,
    }
    with pytest.raises(StorageHostActivationError, match="SourceIdentity changed"):
        entrypoint._verify_adapter_status(record, live_status)


def test_adapter_status_verifier_rejects_sequence_behind_cursor():
    import ai_kiwoom_gateway.runtime.storage_host_service_entrypoint as entrypoint

    record = {"source_identity": IDENTITY, "initial_cursor": 132}
    live_status = {"SourceIdentity": IDENTITY, "AdapterSequence": 131}
    with pytest.raises(StorageHostActivationError, match="behind the approved durable cursor"):
        entrypoint._verify_adapter_status(record, live_status)


def test_adapter_status_verifier_rejects_boolean_sequence():
    import ai_kiwoom_gateway.runtime.storage_host_service_entrypoint as entrypoint

    record = {"source_identity": IDENTITY, "initial_cursor": 0}
    live_status = {"SourceIdentity": IDENTITY, "AdapterSequence": True}
    with pytest.raises(StorageHostActivationError, match="behind the approved durable cursor"):
        entrypoint._verify_adapter_status(record, live_status)


@pytest.mark.asyncio
async def test_read_current_adapter_status_requires_ready_read_only_identity(monkeypatch):
    import ai_kiwoom_gateway.runtime.storage_host_service_entrypoint as entrypoint

    calls = []

    class FakeAdapterClient:
        def __init__(self, **kwargs):
            calls.append("init")

        async def status(self):
            calls.append("status")
            return {
                "State": "READY",
                "Connected": True,
                "RealtimeRegistered": True,
                "ExecutionEnabled": False,
                "SourceIdentity": IDENTITY,
                "AdapterSequence": 132,
            }

        async def aclose(self):
            calls.append("close")

    monkeypatch.setattr(
        "ai_kiwoom_gateway.openapi_windows.client.OpenApiWindowsClient",
        FakeAdapterClient,
    )
    status = await entrypoint._read_current_adapter_status()
    assert status["SourceIdentity"] == IDENTITY
    assert calls == ["init", "status", "close"]


@pytest.mark.asyncio
async def test_adapter_status_verification_awaits_inside_running_event_loop(monkeypatch):
    import ai_kiwoom_gateway.runtime.storage_host_service_entrypoint as entrypoint

    calls = []

    class FakeAdapterClient:
        def __init__(self, **kwargs):
            calls.append(("init", kwargs))

        async def status(self):
            calls.append(("status",))
            return {
                "State": "READY",
                "Connected": True,
                "RealtimeRegistered": True,
                "ExecutionEnabled": False,
                "SourceIdentity": IDENTITY,
                "AdapterSequence": 132,
            }

        async def aclose(self):
            calls.append(("close",))

    monkeypatch.setattr(
        "ai_kiwoom_gateway.openapi_windows.client.OpenApiWindowsClient",
        FakeAdapterClient,
    )

    await entrypoint._verify_adapter_status({
        "source_identity": IDENTITY,
        "initial_cursor": 132,
    })

    assert [item[0] for item in calls] == ["init", "status", "close"]


def test_service_failure_report_preserves_wrapped_root_cause(tmp_path):
    report_path = tmp_path / "service_failure.json"
    root_cause = TimeoutError("localhost Adapter request timed out")
    wrapped = StorageHostActivationError("localhost Adapter status is unavailable")
    wrapped.__cause__ = root_cause

    _write_service_diagnostic(
        report_path,
        stage="SCM_START_FAILED",
        exc=wrapped,
    )
    report = json.loads(report_path.read_text(encoding="utf-8"))

    assert report["exception_type"] == "StorageHostActivationError"
    assert report["message"] == "localhost Adapter status is unavailable"
    assert report["cause_exception_type"] == "TimeoutError"
    assert report["cause_message"] == "localhost Adapter request timed out"


def test_openapi_windows_client_disables_environment_proxy(monkeypatch):
    import ai_kiwoom_gateway.openapi_windows.client as client_module

    captured = {}

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"ok": True}

    class FakeAsyncClient:
        def __init__(self, **kwargs):
            captured.update(kwargs)

        async def get(self, *args, **kwargs):
            return FakeResponse()

        async def aclose(self):
            pass

    monkeypatch.setattr(client_module.httpx, "AsyncClient", FakeAsyncClient)

    async def exercise():
        client = OpenApiWindowsClient()
        try:
            assert await client.health() == {"ok": True}
        finally:
            await client.aclose()

    asyncio.run(exercise())
    assert captured["trust_env"] is False
