"""Ephemeral signing helpers for N2-E synthetic tests only."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import apsw
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from ai_kiwoom_gateway.capture.manifest_signing import (
    Ed25519ManifestSigner,
    sign_writer_manifest,
    verify_writer_manifest,
)
from ai_kiwoom_gateway.storage.sqlite_identity import sqlite_main_file_identity
from ai_kiwoom_gateway.consumer.trust_snapshot import (
    ConsumerManifestTrustRecord,
    ConsumerManifestTrustSnapshot,
    ConsumerTrustPolicy,
)


def signed_manifest_for(path: Path, key: Ed25519PrivateKey | None = None, key_id: str = "test-key"):
    """Create a synthetic signed manifest using an ephemeral key."""
    connection = apsw.Connection(str(path))
    try:
        identity = sqlite_main_file_identity(connection)
    finally:
        connection.close()
    key = key or Ed25519PrivateKey.generate()
    public_bytes = key.public_key().public_bytes(
        serialization.Encoding.Raw,
        serialization.PublicFormat.Raw,
    )
    now = datetime.now(timezone.utc).isoformat()
    payload = {
        "manifest_schema_version": 1,
        "status": "MARKET_SNAPSHOT_RAW_PERSISTENCE_PASS",
        "environment": "PRODUCTION",
        "read_only": True,
        "execution_enabled": False,
        "direct_runtime_auto_promotion": False,
        "session_id": "synthetic-session",
        "capture_date_kst": "20261126",
        "created_at": now,
        "db_path": identity["database_path"],
        "database_identity": identity,
        "writer_code_identity": "synthetic-test-build",
        "payload_content_readback": False,
        "captures": [{"capture_id": "synthetic-capture", "store_sequence": 1}],
    }
    signed = sign_writer_manifest(payload, Ed25519ManifestSigner(key_id, key))
    return signed, public_bytes, key


class _SyntheticConsumerTrustRoot:
    def __init__(self, public_key: bytes):
        self.public_key = public_key

    def get_public_key(self, key_id: str) -> bytes | None:
        return self.public_key if key_id == "consumer-root-test" else None


class _SyntheticConsumerRevisionState:
    def __init__(self):
        self.highest = 0

    def highest_accepted_revision(self, registry_id: str, audience: str) -> int:
        return self.highest

    def accept_revision(self, registry_id: str, audience: str, revision: int) -> bool:
        if revision <= self.highest:
            return False
        self.highest = revision
        return True


def consumer_trust_for(public_bytes: bytes):
    now = datetime.now(timezone.utc)
    root = Ed25519PrivateKey.generate()
    record = ConsumerManifestTrustRecord(
        key_id="test-key",
        algorithm="Ed25519",
        public_key=public_bytes,
        status="ACTIVE",
        not_before=now - __import__("datetime").timedelta(minutes=1),
        not_after=now + __import__("datetime").timedelta(hours=1),
        provenance="ephemeral-test-fixture",
    )
    unsigned = ConsumerManifestTrustSnapshot(
        schema_version=1,
        registry_id="consumer-test-registry",
        authority_id="consumer-test-authority",
        audience="consumer-test-deployment",
        revision=1,
        issued_at=now - __import__("datetime").timedelta(seconds=1),
        expires_at=now + __import__("datetime").timedelta(minutes=5),
        records=(record,),
        signature_algorithm="Ed25519",
        signing_key_id="consumer-root-test",
        signature=b"\\x00" * 64,
    )
    signature = root.sign(
        b"ai-kiwoom-gateway-consumer-trust-snapshot-v1:" + unsigned.canonical_bytes()
    )
    snapshot = __import__("dataclasses").replace(unsigned, signature=signature)
    root_public = root.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    policy = ConsumerTrustPolicy(
        expected_registry_id="consumer-test-registry",
        expected_authority_id="consumer-test-authority",
        expected_audience="consumer-test-deployment",
        maximum_snapshot_age=__import__("datetime").timedelta(minutes=10),
    )
    return snapshot, _SyntheticConsumerTrustRoot(root_public), policy, _SyntheticConsumerRevisionState()


def verified_identity_for(path: Path):
    from ai_kiwoom_gateway.capture.manifest_signing import verify_writer_manifest

    signed, public_bytes, _ = signed_manifest_for(path)
    snapshot, root, policy, revision_state = consumer_trust_for(public_bytes)
    return verify_writer_manifest(
        signed,
        trust_snapshot=snapshot,
        trust_root=root,
        trust_policy=policy,
        revision_state=revision_state,
    )
