from __future__ import annotations

import copy
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import apsw
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from ai_kiwoom_gateway.capture.manifest_signing import (
    ManifestVerificationError,
    load_manifest_json,
    verify_writer_manifest,
)
from ai_kiwoom_gateway.storage.sqlite_identity import VerifiedDatabaseIdentity
from ai_kiwoom_gateway.consumer.trust_snapshot import (
    ConsumerTrustContext,
    ConsumerManifestTrustRecord,
    ConsumerManifestTrustSnapshot,
    ConsumerTrustPolicy,
)
from n2e_manifest_test_support import signed_manifest_for, consumer_trust_for


pytestmark = pytest.mark.skipif(__import__("os").name != "nt", reason="Windows handle identity API")


def test_signed_writer_manifest_verifies_and_mints_identity(tmp_path):
    path = tmp_path / "raw.sqlite3"
    connection = apsw.Connection(str(path))
    connection.close()
    manifest, public, _ = signed_manifest_for(path)
    snapshot, root, policy, revision_state = consumer_trust_for(public)
    verified = verify_writer_manifest(
        manifest, trust_snapshot=snapshot, trust_root=root,
        trust_policy=policy, revision_state=revision_state,
    )
    assert isinstance(verified, VerifiedDatabaseIdentity)
    assert verified["database_name"] == "main"


@pytest.mark.parametrize("mutation", ["payload", "signature", "missing_signature"])
def test_manifest_tampering_and_missing_signature_are_rejected(tmp_path, mutation):
    path = tmp_path / "raw.sqlite3"
    connection = apsw.Connection(str(path))
    connection.close()
    manifest, public, _ = signed_manifest_for(path)
    changed = copy.deepcopy(manifest)
    if mutation == "payload":
        changed["writer_code_identity"] = "forged"
    elif mutation == "signature":
        changed["manifest_signature"]["signature"] = "A" * 88
    else:
        del changed["manifest_signature"]
    snapshot, root, policy, revision_state = consumer_trust_for(public)
    with pytest.raises(ManifestVerificationError):
        verify_writer_manifest(
            changed, trust_snapshot=snapshot, trust_root=root,
            trust_policy=policy, revision_state=revision_state,
        )


def test_wrong_and_revoked_public_key_are_rejected(tmp_path):
    path = tmp_path / "raw.sqlite3"
    connection = apsw.Connection(str(path))
    connection.close()
    manifest, public, _ = signed_manifest_for(path)
    wrong = Ed25519PrivateKey.generate().public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    wrong_snapshot, wrong_root, wrong_policy, wrong_state = consumer_trust_for(wrong)
    with pytest.raises(ManifestVerificationError, match="verification failed"):
        verify_writer_manifest(
            manifest, trust_snapshot=wrong_snapshot, trust_root=wrong_root,
            trust_policy=wrong_policy, revision_state=wrong_state,
        )

    now = datetime.now(timezone.utc)
    revoked_record = ConsumerManifestTrustRecord(
        key_id="test-key", algorithm="Ed25519", public_key=public,
        status="REVOKED", not_before=now - timedelta(minutes=1),
        not_after=now + timedelta(minutes=1), provenance="synthetic-revocation",
    )
    root_private = Ed25519PrivateKey.generate()
    unsigned = ConsumerManifestTrustSnapshot(
        schema_version=1, registry_id="consumer-test-registry",
        authority_id="consumer-test-authority", audience="consumer-test-deployment",
        revision=1, issued_at=now - timedelta(seconds=1),
        expires_at=now + timedelta(minutes=5), records=(revoked_record,),
        signature_algorithm="Ed25519", signing_key_id="consumer-root-test",
        signature=b"\x00" * 64,
    )
    from ai_kiwoom_gateway.consumer.trust_snapshot import ConsumerTrustPolicy
    from n2e_manifest_test_support import _SyntheticConsumerTrustRoot, _SyntheticConsumerRevisionState
    revoked_snapshot = replace(
        unsigned,
        signature=root_private.sign(
            b"ai-kiwoom-gateway-consumer-trust-snapshot-v1:" + unsigned.canonical_bytes()
        ),
    )
    root_public = root_private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    policy = ConsumerTrustPolicy(
        expected_registry_id="consumer-test-registry",
        expected_authority_id="consumer-test-authority",
        expected_audience="consumer-test-deployment",
        maximum_snapshot_age=timedelta(minutes=10),
    )
    with pytest.raises(ManifestVerificationError, match="verification failed"):
        verify_writer_manifest(
            manifest, trust_snapshot=revoked_snapshot,
            trust_root=_SyntheticConsumerTrustRoot(root_public),
            trust_policy=policy, revision_state=_SyntheticConsumerRevisionState(),
        )


def test_rotation_accepts_new_key_only_when_in_snapshot(tmp_path):
    path = tmp_path / "raw.sqlite3"
    connection = apsw.Connection(str(path))
    connection.close()
    old_manifest, old_public, _ = signed_manifest_for(path, key_id="old")
    new_manifest, new_public, _ = signed_manifest_for(path, key_id="new")
    combined_snapshot, root, policy, state = consumer_trust_for(old_public)
    records = (
        *combined_snapshot.records,
        ConsumerManifestTrustRecord(
            key_id="new", algorithm="Ed25519", public_key=new_public,
            status="ACTIVE", not_before=datetime.now(timezone.utc)-timedelta(minutes=1),
            not_after=datetime.now(timezone.utc)+timedelta(hours=1),
            provenance="synthetic-rotation-successor",
        ),
    )
    unsigned = replace(combined_snapshot, records=records, signature=b"\x00" * 64)
    root_private = Ed25519PrivateKey.generate()
    combined = replace(
        unsigned,
        signature=root_private.sign(
            b"ai-kiwoom-gateway-consumer-trust-snapshot-v1:" + unsigned.canonical_bytes()
        ),
    )
    root_public = root_private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    class Root:
        def get_public_key(self, key_id):
            return root_public if key_id == "consumer-root-test" else None
    from ai_kiwoom_gateway.consumer.trust_snapshot import ConsumerTrustPolicy
    policy = ConsumerTrustPolicy(
        expected_registry_id="consumer-test-registry",
        expected_authority_id="consumer-test-authority",
        expected_audience="consumer-test-deployment",
        maximum_snapshot_age=timedelta(minutes=10),
    )
    assert verify_writer_manifest(
        new_manifest, trust_snapshot=combined, trust_root=Root(),
        trust_policy=policy, revision_state=state,
    )["identity_key"]


def test_manifest_json_rejects_duplicate_keys():
    with pytest.raises(ManifestVerificationError, match="duplicate"):
        load_manifest_json('{"status":"safe","status":"forged"}')


def test_verified_consumer_snapshot_is_reused_without_second_source_read(tmp_path):
    path = tmp_path / "raw.sqlite3"
    connection = apsw.Connection(str(path))
    connection.close()
    manifest, public, _ = signed_manifest_for(path)
    snapshot, root, policy, revision_state = consumer_trust_for(public)
    source = type("Source", (), {"read_snapshot": lambda self: snapshot})()
    context = ConsumerTrustContext(
        snapshot_source=source,
        trust_root=root,
        policy=policy,
        revision_state=revision_state,
    )
    verified = context.read_verified_snapshot()
    reads = 1

    class CountingSource:
        def read_snapshot(self):
            nonlocal reads
            reads += 1
            return snapshot

    context.snapshot_source = CountingSource()
    identity = verify_writer_manifest(
        manifest,
        trust_context=context,
        verified_consumer_trust=verified,
    )
    assert isinstance(identity, VerifiedDatabaseIdentity)
    assert reads == 1
    assert revision_state.highest == snapshot.revision


def test_verified_consumer_snapshot_requires_its_context(tmp_path):
    path = tmp_path / "raw.sqlite3"
    connection = apsw.Connection(str(path))
    connection.close()
    manifest, public, _ = signed_manifest_for(path)
    snapshot, root, policy, revision_state = consumer_trust_for(public)
    context = ConsumerTrustContext(
        snapshot_source=type("Source", (), {"read_snapshot": lambda self: snapshot})(),
        trust_root=root,
        policy=policy,
        revision_state=revision_state,
    )
    verified = context.read_verified_snapshot()
    with pytest.raises(ManifestVerificationError, match="Consumer trust snapshot rejected Manifest key"):
        verify_writer_manifest(manifest, verified_consumer_trust=verified)


def test_database_path_mismatch_rejected_before_revision_cas(tmp_path):
    path = tmp_path / "raw.sqlite3"
    connection = apsw.Connection(str(path))
    connection.close()
    manifest, public, _ = signed_manifest_for(path)
    snapshot, root, policy, revision_state = consumer_trust_for(public)

    with pytest.raises(
        ManifestVerificationError,
        match="database path does not match expected Consumer database path",
    ):
        verify_writer_manifest(
            manifest,
            trust_snapshot=snapshot,
            trust_root=root,
            trust_policy=policy,
            revision_state=revision_state,
            expected_database_path=tmp_path / "different.sqlite3",
        )

    assert revision_state.highest == 0

