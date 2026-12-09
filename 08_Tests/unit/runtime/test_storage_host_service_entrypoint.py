import json

import pytest

from ai_kiwoom_gateway.runtime.storage_host_service_entrypoint import (
    StorageHostActivationError,
    parse_activation_json,
    validate_activation_record,
)


IDENTITY = "11111111-1111-4111-8111-111111111111/22222222-2222-4222-8222-222222222222"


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
        "owner_approval_reference": "issue-229-comment-7546845784",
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
        ("owner_approval_reference", "issue-229-unverified-comment", "verified Issue #229 evidence"),
        ("store_factory_capability_id", "other-capability", "reviewed G2 capability"),
    ],
)
def test_activation_manifest_fails_closed_on_gate_mismatch(field, value, message):
    record = activation_record()
    record[field] = value
    with pytest.raises(StorageHostActivationError, match=message):
        validate_activation_record(record, current_identity=IDENTITY)


def test_activation_parser_rejects_duplicate_and_unknown_fields():
    content = json.dumps(activation_record())
    with pytest.raises(StorageHostActivationError, match="unknown"):
        parse_activation_json(content[:-1] + ',"unexpected":true}')
    with pytest.raises(StorageHostActivationError, match="duplicate"):
        parse_activation_json('{"version":"0.1","version":"0.1"}')


@pytest.mark.parametrize("field", ["database_wal_sha256", "database_shm_sha256", "entrypoint_sha256"])
def test_activation_manifest_rejects_malformed_pinned_file_hashes(field):
    record = activation_record()
    record[field] = "not-a-sha256"
    with pytest.raises(StorageHostActivationError, match="SHA-256"):
        validate_activation_record(record, current_identity=IDENTITY)
