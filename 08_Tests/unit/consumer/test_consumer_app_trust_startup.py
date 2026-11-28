from __future__ import annotations

from fastapi.testclient import TestClient

from ai_kiwoom_gateway.consumer.app import create_app


def test_app_starts_without_consumer_trust_but_reports_unavailable_and_disables_ingest():
    app = create_app()
    client = TestClient(app)

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["consumer_trust_status"] == "UNAVAILABLE"
    assert health.json()["consumer_trust_required"] is True

    diagnostics = client.get("/v1/diagnostics/market-ingest")
    assert diagnostics.status_code == 200
    assert diagnostics.json()["status"] == "DISABLED"
    assert diagnostics.json()["reason"] == "consumer_trust_unavailable"


def test_app_rejects_wrong_trust_context_type():
    try:
        create_app(trust_context=object())
    except TypeError as exc:
        assert "ConsumerTrustContext" in str(exc)
    else:
        raise AssertionError("invalid trust context unexpectedly accepted")


def test_app_with_valid_consumer_trust_context_reports_verified():
    from dataclasses import replace
    from datetime import datetime, timedelta, timezone

    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    from ai_kiwoom_gateway.consumer.trust_snapshot import (
        ConsumerManifestTrustRecord,
        ConsumerManifestTrustSnapshot,
        ConsumerTrustContext,
        ConsumerTrustPolicy,
    )

    now = datetime.now(timezone.utc)
    root_private = Ed25519PrivateKey.generate()
    writer_private = Ed25519PrivateKey.generate()
    writer_public = writer_private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    record = ConsumerManifestTrustRecord(
        key_id="synthetic-writer-key",
        algorithm="Ed25519",
        public_key=writer_public,
        status="ACTIVE",
        not_before=now - timedelta(minutes=1),
        not_after=now + timedelta(hours=1),
        provenance="synthetic-test",
    )
    unsigned = ConsumerManifestTrustSnapshot(
        schema_version=1,
        registry_id="synthetic-registry",
        authority_id="synthetic-authority",
        audience="synthetic-consumer",
        revision=1,
        issued_at=now - timedelta(seconds=1),
        expires_at=now + timedelta(minutes=5),
        records=(record,),
        signature_algorithm="Ed25519",
        signing_key_id="synthetic-root",
        signature=b"\\x00" * 64,
    )
    signed = replace(
        unsigned,
        signature=root_private.sign(
            b"ai-kiwoom-gateway-consumer-trust-snapshot-v1:" + unsigned.canonical_bytes()
        ),
    )
    root_public = root_private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )

    class Source:
        def read_snapshot(self):
            return signed

    class Root:
        def get_public_key(self, key_id):
            return root_public if key_id == "synthetic-root" else None

    class RevisionState:
        def accept_revision(self, registry_id, audience, revision):
            return True

    context = ConsumerTrustContext(
        snapshot_source=Source(),
        trust_root=Root(),
        policy=ConsumerTrustPolicy(
            expected_registry_id="synthetic-registry",
            expected_authority_id="synthetic-authority",
            expected_audience="synthetic-consumer",
            maximum_snapshot_age=timedelta(minutes=10),
        ),
        revision_state=RevisionState(),
    )

    client = TestClient(create_app(trust_context=context))
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["consumer_trust_status"] == "SNAPSHOT_AUTHENTICATED"
