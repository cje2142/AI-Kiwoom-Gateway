from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from ai_kiwoom_gateway.consumer.trust_snapshot import (
    commit_consumer_trust_revision,
    ConsumerManifestTrustRecord,
    ConsumerManifestTrustSnapshot,
    ConsumerTrustError,
    ConsumerTrustPolicy,
    parse_consumer_trust_snapshot,
    resolve_consumer_manifest_key,
    verify_consumer_trust_snapshot,
    validate_consumer_trust_policy,
    ConsumerTrustContext,
)


class FakeTrustRoot:
    def __init__(self, public_key: bytes):
        self.public_key = public_key

    def get_public_key(self, key_id: str) -> bytes | None:
        return self.public_key if key_id == "consumer-root-test" else None


class FakeSnapshotSource:
    def __init__(self, snapshot):
        self.snapshot = snapshot
        self.reads = 0

    def read_snapshot(self):
        self.reads += 1
        return self.snapshot


class FakeRevisionState:
    def __init__(self, highest: int = 0):
        self.highest = highest

    def accept_revision(self, registry_id: str, audience: str, revision: int) -> bool:
        if revision <= self.highest:
            return False
        self.highest = revision
        return True


def _fixture(now: datetime | None = None):
    current = now or datetime.now(timezone.utc)
    root = Ed25519PrivateKey.generate()
    manifest_key = Ed25519PrivateKey.generate()
    public = manifest_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    record = ConsumerManifestTrustRecord(
        key_id="writer-key-01",
        algorithm="Ed25519",
        public_key=public,
        status="ACTIVE",
        not_before=current - timedelta(minutes=1),
        not_after=current + timedelta(hours=1),
        provenance="synthetic-approval-record",
    )
    unsigned = ConsumerManifestTrustSnapshot(
        schema_version=1,
        registry_id="consumer-registry-test",
        authority_id="consumer-authority-test",
        audience="consumer-test-deployment",
        revision=1,
        issued_at=current - timedelta(seconds=5),
        expires_at=current + timedelta(minutes=5),
        records=(record,),
        signature_algorithm="Ed25519",
        signing_key_id="consumer-root-test",
        signature=b"\x00" * 64,
    )
    signature = root.sign(
        b"ai-kiwoom-gateway-consumer-trust-snapshot-v1:" + unsigned.canonical_bytes()
    )
    snapshot = replace(unsigned, signature=signature)
    policy = ConsumerTrustPolicy(
        expected_registry_id="consumer-registry-test",
        expected_authority_id="consumer-authority-test",
        expected_audience="consumer-test-deployment",
        maximum_snapshot_age=timedelta(minutes=10),
    )
    public_root = root.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    return current, snapshot, FakeTrustRoot(public_root), FakeRevisionState(), policy, record


def test_valid_consumer_snapshot_authenticates_and_resolves_active_manifest_key():
    now, snapshot, root, state, policy, record = _fixture()
    records = verify_consumer_trust_snapshot(
        snapshot, trust_root=root, policy=policy, now=now
    )
    assert resolve_consumer_manifest_key(record.key_id, records, now=now) == record.public_key
    assert state.highest == 0


@pytest.mark.parametrize(
    "mutation",
    [
        {"audience": "other"},
        {"authority_id": "other"},
        {"registry_id": "other"},
        {"signature": b"\x01" * 64},
        {"expires_at": datetime(2000, 1, 1, tzinfo=timezone.utc)},
        {"issued_at": datetime(2099, 1, 1, tzinfo=timezone.utc)},
        {"revision": 0},
    ],
)
def test_consumer_snapshot_invalid_claim_or_signature_fails_closed(mutation):
    now, snapshot, root, state, policy, _ = _fixture()
    changed = replace(snapshot, **mutation)
    with pytest.raises(ConsumerTrustError):
        verify_consumer_trust_snapshot(
            changed, trust_root=root, policy=policy, now=now
        )


def test_consumer_snapshot_rejects_revision_rollback_and_replay():
    now, snapshot, root, state, policy, _ = _fixture()
    verify_consumer_trust_snapshot(
        snapshot, trust_root=root, policy=policy, now=now
    )
    commit_consumer_trust_revision(snapshot, state)
    with pytest.raises(ConsumerTrustError, match="rollback, replay"):
        commit_consumer_trust_revision(snapshot, state)


@pytest.mark.parametrize("status", ["INACTIVE", "REVOKED"])
def test_consumer_manifest_key_must_be_active(status):
    now, snapshot, root, state, policy, record = _fixture()
    records = {record.key_id: replace(record, status=status)}
    with pytest.raises(ConsumerTrustError, match="inactive, revoked"):
        resolve_consumer_manifest_key(record.key_id, records, now=now)


def test_consumer_manifest_key_validity_is_enforced():
    now, snapshot, root, state, policy, record = _fixture()
    records = {
        record.key_id: replace(
            record, not_after=now - timedelta(seconds=1)
        )
    }
    with pytest.raises(ConsumerTrustError, match="outside validity"):
        resolve_consumer_manifest_key(record.key_id, records, now=now)


def test_consumer_snapshot_parser_rejects_duplicate_json_keys():
    with pytest.raises(ConsumerTrustError, match="JSON is invalid"):
        parse_consumer_trust_snapshot('{"schema_version":1,"schema_version":1}')


def test_consumer_snapshot_revision_is_committed_only_after_full_acceptance():
    now, snapshot, root, state, policy, _ = _fixture()
    records = verify_consumer_trust_snapshot(
        snapshot, trust_root=root, policy=policy, now=now
    )
    assert records
    assert state.highest == 0
    commit_consumer_trust_revision(snapshot, state)
    assert state.highest == 1
    with pytest.raises(ConsumerTrustError, match="rollback, replay"):
        commit_consumer_trust_revision(snapshot, state)


@pytest.mark.parametrize(
    "mutation",
    [
        {"schema_version": True},
        {"registry_id": 17},
        {"audience": ""},
        {"signature": "not-bytes"},
        {"records": []},
        {"issued_at": "not-a-datetime"},
    ],
)
def test_direct_snapshot_model_rejects_invalid_scalar_types(mutation):
    now, snapshot, root, state, policy, _ = _fixture()
    changed = replace(snapshot, **mutation)
    with pytest.raises(ConsumerTrustError):
        verify_consumer_trust_snapshot(changed, trust_root=root, policy=policy, now=now)


@pytest.mark.parametrize(
    "policy_change",
    [
        {"maximum_snapshot_age": timedelta(0)},
        {"maximum_snapshot_age": timedelta(seconds=-1)},
        {"maximum_clock_skew": timedelta(0)},
        {"expected_audience": ""},
    ],
)
def test_invalid_consumer_trust_policy_fails_closed(policy_change):
    now, snapshot, root, state, policy, _ = _fixture()
    changed = replace(policy, **policy_change)
    with pytest.raises(ConsumerTrustError):
        validate_consumer_trust_policy(changed)



def test_consumer_trust_context_reads_and_verifies_snapshot_once():
    now, snapshot, root, state, policy, _ = _fixture()
    source = FakeSnapshotSource(snapshot)
    context = ConsumerTrustContext(
        snapshot_source=source,
        trust_root=root,
        policy=policy,
        revision_state=state,
    )
    verified = context.read_verified_snapshot()
    assert source.reads == 1
    assert verified.snapshot is snapshot
    assert "writer-key-01" in verified.records


def test_consumer_trust_context_fails_closed_when_source_is_unavailable():
    now, snapshot, root, state, policy, _ = _fixture()

    class BrokenSource:
        def read_snapshot(self):
            raise OSError("offline")

    context = ConsumerTrustContext(
        snapshot_source=BrokenSource(),
        trust_root=root,
        policy=policy,
        revision_state=state,
    )
    with pytest.raises(ConsumerTrustError, match="source read failed"):
        context.read_verified_snapshot()


def test_consumer_trust_context_rejects_unverified_snapshot_type():
    now, snapshot, root, state, policy, _ = _fixture()

    class WrongSource:
        def read_snapshot(self):
            return {"snapshot": "not-typed"}

    context = ConsumerTrustContext(
        snapshot_source=WrongSource(),
        trust_root=root,
        policy=policy,
        revision_state=state,
    )
    with pytest.raises(ConsumerTrustError, match="invalid snapshot type"):
        context.read_verified_snapshot()


def test_consumer_trust_context_rejects_missing_root_or_revision_state():
    now, snapshot, root, state, policy, _ = _fixture()
    with pytest.raises(ConsumerTrustError, match="trust root is unavailable"):
        ConsumerTrustContext(
            snapshot_source=FakeSnapshotSource(snapshot),
            trust_root=object(),
            policy=policy,
            revision_state=state,
        )
    with pytest.raises(ConsumerTrustError, match="revision state is unavailable"):
        ConsumerTrustContext(
            snapshot_source=FakeSnapshotSource(snapshot),
            trust_root=root,
            policy=policy,
            revision_state=object(),
        )
