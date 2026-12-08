from __future__ import annotations

import json
from dataclasses import FrozenInstanceError, replace

import pytest

from ai_kiwoom_gateway.runtime.openapi_futures_config import (
    ExistingDatabaseOpenEvidence,
    OpenApiFuturesConfigError,
    OpenApiFuturesConfigSnapshot,
    StorageActivationEvidence,
    authorize_existing_storage_open,
    authorize_storage_activation,
    StorageEnvironment,
    parse_openapi_futures_config_json,
    resolve_openapi_futures_config,
)
from ai_kiwoom_gateway.runtime.storage_path_policy import (
    StoragePathError,
    StorageTargetPaths,
    StorageTargetState,
    validate_storage_target,
)


ROOT = r"D:\ApprovedStorage"
DB = ROOT + r"\storage_raw.sqlite3"
SEGMENTS = ROOT + r"\raw_segments"
SCHEMA_SHA = "b3875222347ad71d43ffc62a5744a1719940655b"
IDENTITY = "00000000-0000-4000-8000-0000000000aa/00000000-0000-4000-8000-0000000000a1"


class FakeInspector:
    def __init__(self, *, root=ROOT, database_exists=False, realtime_root_exists=False):
        import ntpath

        self._norm = lambda value: ntpath.normcase(ntpath.normpath(str(value)))
        self.root = self._norm(root)
        self.database_path = self._norm(ntpath.join(root, "storage_raw.sqlite3"))
        self.realtime_root = self._norm(ntpath.join(root, "raw_segments"))
        self.database_exists = database_exists
        self.realtime_root_exists = realtime_root_exists

    def is_directory(self, path):
        value = self._norm(path)
        return value == self.root or (
            value == self.realtime_root and self.realtime_root_exists
        )

    def exists(self, path):
        value = self._norm(path)
        return (
            value == self.root
            or (value == self.database_path and self.database_exists)
            or (value == self.realtime_root and self.realtime_root_exists)
        )

    def is_reparse_point(self, path):
        return False

    def volume_identity(self, path):
        return "SYNTHETIC-VOLUME"


def target(*, state=StorageTargetState.ABSENT_REQUIRES_ACTIVATION,
           database_exists=False, realtime_root_exists=False):
    if state is StorageTargetState.EXISTS_REQUIRES_GATE_A:
        database_exists = True
    return validate_storage_target(
        environment="VALIDATION",
        approved_root=ROOT,
        repository_root=r"D:\\repo",
        forbidden_database_paths=(r"D:\\legacy\\market_raw.sqlite3",),
        expected_volume_identity="SYNTHETIC-VOLUME",
        inspector=FakeInspector(
            database_exists=database_exists,
            realtime_root_exists=realtime_root_exists,
        ),
    )


def valid_mapping():
    return {
        "version": "0.1",
        "environment": "VALIDATION",
        "collector_id": "kiwoom-openapi-windows-futures",
        "host_instance_id": "host-test-1",
        "config_hash": "sha256:synthetic-config",
        "queue_maxsize": 32,
        "sequence_range_size": 64,
        "execution_enabled": False,
        "orders_authorized": False,
        "market_capture_enabled": False,
        "auto_start": False,
    }


def resolve(mapping=None, **kwargs):
    return resolve_openapi_futures_config(
        valid_mapping() if mapping is None else mapping,
        storage_target=kwargs.pop("storage_target", target()),
        schema_path=r"D:\\repo\\04_Core\\storage\\schema_v0.2.sql",
        schema_git_blob_sha=SCHEMA_SHA,
        source_identity=IDENTITY,
        release_evidence_id="release-evidence-test",
        storage_target_id="storage-target-test",
        **kwargs,
    )


def test_valid_config_resolves_one_frozen_snapshot_without_io():
    result = resolve()
    assert isinstance(result, OpenApiFuturesConfigSnapshot)
    assert result.environment is StorageEnvironment.VALIDATION
    assert result.storage_target is not None
    assert result.schema_version == "0.2"
    assert result.execution_enabled is False
    assert result.orders_authorized is False
    assert result.market_capture_enabled is False
    assert result.auto_start is False


def test_snapshot_is_immutable():
    result = resolve()
    with pytest.raises(FrozenInstanceError):
        result.host_instance_id = "changed"


@pytest.mark.parametrize("field", ["version", "environment", "collector_id", "host_instance_id", "config_hash"])
def test_missing_required_field_fails_closed(field):
    mapping = valid_mapping()
    mapping.pop(field)
    with pytest.raises(OpenApiFuturesConfigError, match="missing"):
        resolve(mapping)


def test_unknown_config_key_fails_closed():
    mapping = valid_mapping()
    mapping["unexpected"] = True
    with pytest.raises(OpenApiFuturesConfigError, match="unknown"):
        resolve(mapping)


def test_unsupported_environment_fails_closed():
    mapping = valid_mapping()
    mapping["environment"] = "PROD_GUESS"
    with pytest.raises(OpenApiFuturesConfigError, match="environment"):
        resolve(mapping)


@pytest.mark.parametrize("flag", ["execution_enabled", "orders_authorized", "market_capture_enabled", "auto_start"])
def test_safety_flags_must_remain_false(flag):
    mapping = valid_mapping()
    mapping[flag] = True
    with pytest.raises(OpenApiFuturesConfigError, match=flag):
        resolve(mapping)


@pytest.mark.parametrize("field", ["queue_maxsize", "sequence_range_size"])
def test_numeric_limits_reject_bool_and_non_integer(field):
    for value in (True, 1.5, "10"):
        mapping = valid_mapping()
        mapping[field] = value
        with pytest.raises(OpenApiFuturesConfigError, match=field):
            resolve(mapping)


def test_duplicate_json_keys_are_rejected():
    content = json.dumps(valid_mapping())[:-1] + ',"auto_start":false,"auto_start":true}'
    with pytest.raises(OpenApiFuturesConfigError, match="duplicate"):
        parse_openapi_futures_config_json(
            content,
            storage_target=target(),
            schema_path="schema_v0.2.sql",
            schema_git_blob_sha=SCHEMA_SHA,
            source_identity=IDENTITY,
            release_evidence_id="release-evidence-test",
            storage_target_id="storage-target-test",
        )


def test_existing_database_snapshot_is_inert_until_gate_a_capability():
    result = resolve(storage_target=target(state=StorageTargetState.EXISTS_REQUIRES_GATE_A))
    assert result.storage_target.database_exists is True
    assert result.storage_target.state is StorageTargetState.EXISTS_REQUIRES_GATE_A


@pytest.mark.parametrize("identity", ["", "installation-only", "/epoch", "installation/"])
def test_missing_or_malformed_source_identity_rejected(identity):
    with pytest.raises(OpenApiFuturesConfigError, match="source_identity"):
        OpenApiFuturesConfigSnapshot(
            environment=StorageEnvironment.VALIDATION,
            storage_target=target(),
            schema_path="schema_v0.2.sql",
            schema_version="0.2",
            schema_git_blob_sha=SCHEMA_SHA,
            source_identity=identity,
            collector_id="kiwoom-openapi-windows-futures",
            host_instance_id="host-test-1",
            release_evidence_id="release-evidence-test",
            storage_target_id="storage-target-test",
            config_hash="config-test",
        )


def test_wrong_schema_version_or_git_blob_sha_rejected():
    mapping = valid_mapping()
    with pytest.raises(OpenApiFuturesConfigError, match="schema_git_blob_sha"):
        OpenApiFuturesConfigSnapshot(
            environment=StorageEnvironment.VALIDATION,
            storage_target=target(),
            schema_path="schema_v0.2.sql",
            schema_version="0.2",
            schema_git_blob_sha="not-a-git-sha",
            source_identity=IDENTITY,
            collector_id=mapping["collector_id"],
            host_instance_id=mapping["host_instance_id"],
            release_evidence_id="release-evidence-test",
            storage_target_id="storage-target-test",
            config_hash=mapping["config_hash"],
        )


def test_derived_paths_cannot_be_overridden():
    class BadTargetInspector(FakeInspector):
        pass

    valid = target()
    bad_target = replace(
        valid,
        database_path=r"E:\\other.sqlite",
    )
    # A modified target must lose its policy provenance before it can be
    # mistaken for an Inspector-produced immutable target.
    with pytest.raises(StoragePathError, match="produced by validate_storage_target"):
        replace(bad_target, validation_marker="")


def activation_evidence(*, volume="SYNTHETIC-VOLUME"):
    return StorageActivationEvidence(
        approval_id="approval-test-only",
        storage_target_id="storage-target-test",
        volume_identity=volume,
        db_creation_authorization_id="db-create-test-only",
        store_factory_capability_id="store-factory-capability-test",
    )


def existing_open_evidence(**overrides):
    fields = {
        "database_open_authorization_id": "open-approval-test-only",
        "storage_target_id": "storage-target-test",
        "volume_identity": "SYNTHETIC-VOLUME",
        "store_factory_capability_id": "existing-store-capability-test",
        "database_sha256": "a" * 64,
        "schema_version": "0.2",
        "schema_git_blob_sha": SCHEMA_SHA,
        "integrity_evidence_id": "integrity-test-only",
        "backup_restore_evidence_id": "backup-restore-test-only",
        "acl_write_probe_evidence_id": "acl-probe-test-only",
        "service_identity": r"NT AUTHORITY\LOCAL SERVICE",
    }
    fields.update(overrides)
    return ExistingDatabaseOpenEvidence(**fields)


def test_store_factory_capability_is_inert_and_bound_to_uncreated_target():
    calls = []

    def factory(path):
        calls.append(path)
        raise AssertionError("capability construction must not invoke Store Factory")

    capability = authorize_storage_activation(
        config=resolve(),
        evidence=activation_evidence(),
        store_factory=factory,
    )
    assert capability.target.database_path == DB
    assert capability.factory is factory
    assert capability.capability_id == "store-factory-capability-test"
    assert calls == []


def test_store_factory_capability_rejects_wrong_volume_evidence():
    def factory(_path):
        raise AssertionError("factory must not be called")

    with pytest.raises(OpenApiFuturesConfigError, match="volume identity"):
        authorize_storage_activation(
            config=resolve(),
            evidence=activation_evidence(volume="OTHER-VOLUME"),
            store_factory=factory,
        )


def test_store_factory_capability_rejects_wrong_target_reference():
    evidence = StorageActivationEvidence(
        approval_id="approval-test-only",
        storage_target_id="another-target",
        volume_identity="SYNTHETIC-VOLUME",
        db_creation_authorization_id="db-create-test-only",
        store_factory_capability_id="store-factory-capability-test",
    )
    with pytest.raises(OpenApiFuturesConfigError, match="target reference"):
        authorize_storage_activation(
            config=resolve(),
            evidence=evidence,
            store_factory=lambda _path: None,
        )


def test_store_factory_capability_rejects_existing_database_state():
    with pytest.raises(OpenApiFuturesConfigError, match="Gate A open evidence"):
        authorize_storage_activation(
            config=resolve(storage_target=target(state=StorageTargetState.EXISTS_REQUIRES_GATE_A)),
            evidence=activation_evidence(),
            store_factory=lambda _path: None,
        )


def test_existing_database_capability_requires_explicit_gate_a_evidence_and_is_inert():
    target_with_db = target(state=StorageTargetState.EXISTS_REQUIRES_GATE_A)
    config = resolve(storage_target=target_with_db)
    calls = []

    def factory(path):
        calls.append(path)
        raise AssertionError("capability construction must not invoke Store Factory")

    capability = authorize_existing_storage_open(
        config=config,
        evidence=existing_open_evidence(),
        store_factory=factory,
    )
    assert capability.target is target_with_db
    assert capability.factory is factory
    assert capability.evidence.database_sha256 == "a" * 64
    assert calls == []


@pytest.mark.parametrize(
    "overrides,match",
    [
        ({"database_open_authorization_id": ""}, "database_open_authorization_id"),
        ({"database_sha256": "not-a-sha"}, "database_sha256"),
        ({"schema_version": "0.1"}, "schema version"),
        ({"backup_restore_evidence_id": ""}, "backup_restore_evidence_id"),
        ({"service_identity": "NT AUTHORITY\\SYSTEM"}, "LOCAL SERVICE"),
    ],
)
def test_existing_database_gate_a_evidence_rejects_incomplete_or_unsupported_values(overrides, match):
    with pytest.raises(OpenApiFuturesConfigError, match=match):
        existing_open_evidence(**overrides)


def test_existing_database_capability_rejects_wrong_schema_evidence():
    config = resolve(storage_target=target(state=StorageTargetState.EXISTS_REQUIRES_GATE_A))
    with pytest.raises(OpenApiFuturesConfigError, match="schema version"):
        authorize_existing_storage_open(
            config=config,
            evidence=existing_open_evidence(schema_version="0.1"),
            store_factory=lambda _path: None,
        )


def test_store_factory_capability_rejects_missing_factory():
    with pytest.raises(OpenApiFuturesConfigError, match="callable"):
        authorize_storage_activation(
            config=resolve(),
            evidence=activation_evidence(),
            store_factory=None,
        )

def test_store_factory_capability_rejects_preexisting_segment_root():
    with pytest.raises(OpenApiFuturesConfigError, match="pre-existing realtime root"):
        authorize_storage_activation(
            config=resolve(storage_target=target(realtime_root_exists=True)),
            evidence=activation_evidence(),
            store_factory=lambda _path: None,
        )


def test_config_rejects_direct_unvalidated_storage_target():
    with pytest.raises(StoragePathError, match="produced by validate_storage_target"):
        StorageTargetPaths(
            environment="VALIDATION",
            canonical_root=ROOT,
            database_path=DB,
            realtime_root=SEGMENTS,
            volume_identity="SYNTHETIC-VOLUME",
            database_exists=False,
            realtime_root_exists=False,
            state=StorageTargetState.ABSENT_REQUIRES_ACTIVATION,
        )
