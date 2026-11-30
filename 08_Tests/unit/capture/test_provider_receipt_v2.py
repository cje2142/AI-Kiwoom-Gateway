from __future__ import annotations

import json

import pytest

from ai_kiwoom_gateway.capture.provider_receipt_v2 import (
    ProviderInstallationReceiptV2Error,
    canonical_receipt_v2_payload,
    load_receipt_v2,
)


def _payload() -> dict:
    digest = "a" * 64
    timestamp = "2026-11-30T10:00:00Z"
    return {
        "schema": "n2e.installation-receipt.v2",
        "receipt_id": "receipt-1",
        "issuer_id": "issuer-1",
        "issued_at": timestamp,
        "approval": {
            "approval_id": "approval-1", "ras_sha256": digest,
            "release_sequence": 1, "trust_bundle_sequence": 1,
        },
        "artifact": {
            "package_name": "example-provider", "package_version": "1.0.0",
            "wheel_sha256": digest, "wheel_size": 10,
            "dependency_lock_sha256": digest,
        },
        "installation": {
            "installation_id": "install-1", "target_id": "target-1",
            "target_context_sha256": digest, "install_sequence": 1,
            "toolchain_sha256": digest,
        },
        "inventory": {
            "schema": "n2e.installed-inventory.v1", "sha256": digest,
            "file_count": 1, "total_bytes": 10,
            "entry_point": {"group": "example", "name": "provider", "value": "pkg:Factory"},
            "generated_at": timestamp,
        },
        "policy": {"policy_id": "policy-1", "revision": 1, "sha256": digest},
        "source": {"source_id": "source-1", "revision": "b" * 40},
        "build": {"build_id": "build-1", "commit": "b" * 40, "provenance_sha256": digest},
        "target": {
            "python_implementation": "CPython", "python_version": "3.12.10",
            "abi": "cp312", "platform": "win_amd64", "install_root_id": "root-1",
        },
        "transaction": {
            "transaction_id": "tx-1", "installer_build_id": "installer-1",
            "toolchain_sha256": digest, "started_at": timestamp,
            "completed_at": timestamp,
        },
        "validity": {"not_before": timestamp, "expires_at": "2026-12-01T10:00:00Z"},
    }


def test_receipt_v2_canonical_payload_is_deterministic() -> None:
    payload = _payload()
    first = canonical_receipt_v2_payload(payload)
    second = canonical_receipt_v2_payload(dict(reversed(list(payload.items()))))
    assert first == second
    assert json.loads(first) == payload


def test_receipt_v2_rejects_unknown_top_level_field() -> None:
    payload = _payload()
    payload["unexpected"] = True
    with pytest.raises(ProviderInstallationReceiptV2Error):
        canonical_receipt_v2_payload(payload)


def test_receipt_v2_rejects_unknown_nested_field() -> None:
    payload = _payload()
    payload["approval"]["unexpected"] = "x"
    with pytest.raises(ProviderInstallationReceiptV2Error):
        canonical_receipt_v2_payload(payload)


def test_receipt_v2_rejects_duplicate_json_keys() -> None:
    raw = '{"payload":{},"payload":{},"envelope":{"algorithm":"Ed25519","key_id":"k","value":"' + ("A" * 86) + '"}}'
    with pytest.raises(ProviderInstallationReceiptV2Error):
        load_receipt_v2(raw)


def test_receipt_v2_requires_payload_envelope_wire_shape() -> None:
    with pytest.raises(ProviderInstallationReceiptV2Error):
        load_receipt_v2('{"schema":"n2e.installation-receipt.v2"}')


def test_receipt_v2_rejects_toolchain_digest_disagreement() -> None:
    payload = _payload()
    payload["transaction"]["toolchain_sha256"] = "d" * 64
    with pytest.raises(ProviderInstallationReceiptV2Error):
        canonical_receipt_v2_payload(payload)


def test_receipt_v2_rejects_naive_timestamp() -> None:
    payload = _payload()
    payload["issued_at"] = "2026-11-30T10:00:00"
    with pytest.raises(ProviderInstallationReceiptV2Error):
        canonical_receipt_v2_payload(payload)


def test_receipt_v2_rejects_float_and_boolean_sequence() -> None:
    payload = _payload()
    payload["artifact"]["wheel_size"] = 10.5
    with pytest.raises(ProviderInstallationReceiptV2Error):
        canonical_receipt_v2_payload(payload)
    payload = _payload()
    payload["approval"]["release_sequence"] = True
    with pytest.raises(ProviderInstallationReceiptV2Error):
        canonical_receipt_v2_payload(payload)


def test_receipt_v2_rejects_malformed_source_revision() -> None:
    payload = _payload()
    payload["source"]["revision"] = "not-a-commit"
    with pytest.raises(ProviderInstallationReceiptV2Error, match="source revision"):
        canonical_receipt_v2_payload(payload)


def test_receipt_v2_requires_source_build_commit_binding() -> None:
    payload = _payload()
    payload["build"]["commit"] = "d" * 40
    with pytest.raises(ProviderInstallationReceiptV2Error, match="source/build"):
        canonical_receipt_v2_payload(payload)



def _signed_trust_bundle_and_ras():
    import base64
    import hashlib
    import json
    from datetime import datetime, timedelta, timezone
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from ai_kiwoom_gateway.capture.provider_receipt_v2 import (
        SignedReleaseApprovalVerifier,
        SignedTrustBundleVerifier,
    )

    now = datetime.now(timezone.utc)

    def stamp(value):
        return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")

    def public_bytes(key):
        return key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )

    def canonical(value):
        return json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode("utf-8")

    root_key = Ed25519PrivateKey.generate()
    receipt_key = Ed25519PrivateKey.generate()
    release_key = Ed25519PrivateKey.generate()
    receipt_public = public_bytes(receipt_key)
    release_public = public_bytes(release_key)
    before = stamp(now - timedelta(minutes=2))
    after = stamp(now + timedelta(days=2))
    policy_sha = "e" * 64

    bundle_payload = {
        "schema": "n2e.trust-bundle.v1",
        "bundle_id": "bundle-1",
        "root_id": "root-1",
        "sequence": 1,
        "issued_at": stamp(now - timedelta(minutes=2)),
        "not_before": before,
        "expires_at": after,
        "previous_bundle_sha256": None,
        "keys": [
            {
                "key_id": "receipt-key",
                "purpose": "INSTALLATION_RECEIPT",
                "algorithm": "Ed25519",
                "public_key": base64.b64encode(receipt_public).decode("ascii"),
                "public_key_sha256": hashlib.sha256(receipt_public).hexdigest(),
                "status": "ACTIVE",
                "not_before": before,
                "not_after": after,
                "issuer_id": "installer-issuer",
                "allowed_operations": ["SIGN_INSTALLATION_RECEIPT"],
            },
            {
                "key_id": "release-key",
                "purpose": "RELEASE_APPROVAL",
                "algorithm": "Ed25519",
                "public_key": base64.b64encode(release_public).decode("ascii"),
                "public_key_sha256": hashlib.sha256(release_public).hexdigest(),
                "status": "ACTIVE",
                "not_before": before,
                "not_after": after,
                "issuer_id": "release-issuer",
                "allowed_operations": ["SIGN_RELEASE_APPROVAL"],
            },
        ],
        "policies": [
            {
                "policy_id": "policy-test",
                "revision": 1,
                "sha256": policy_sha,
                "status": "ACTIVE",
            }
        ],
    }
    bundle_canonical = canonical(bundle_payload)
    root_public = public_bytes(root_key)
    bundle_document = {
        "payload": bundle_payload,
        "envelope": {
            "algorithm": "Ed25519",
            "root_key_id": "root-key",
            "value": base64.urlsafe_b64encode(root_key.sign(bundle_canonical)).decode("ascii").rstrip("="),
        },
    }
    bundle_raw = canonical(bundle_document)

    class BundleSource:
        def read_trust_bundle(self, root_id, sequence):
            assert root_id == "root-1"
            assert sequence == 1
            return bundle_raw

    class SequenceState:
        def __init__(self, checkpoint=(0, None)):
            self.checkpoint = checkpoint

        def get_trust_bundle_checkpoint(self, root_id):
            assert root_id == "root-1"
            return self.checkpoint

    bundle_verifier = SignedTrustBundleVerifier(
        source=BundleSource(),
        state=SequenceState(),
        root_id="root-1",
        root_key_id="root-key",
        root_public_key=root_public,
        root_public_key_sha256=hashlib.sha256(root_public).hexdigest(),
        public_key_decoder=lambda value: base64.b64decode(value, validate=True),
        clock=lambda: now,
    )
    verified_bundle = bundle_verifier.verify_current_bundle(
        expected_root_id="root-1", expected_sequence=1
    )

    ras_payload = {
        "schema": "n2e.release-approval.v1",
        "approval_id": "approval-1",
        "issuer_id": "release-issuer",
        "issued_at": stamp(now - timedelta(minutes=2)),
        "not_before": before,
        "expires_at": after,
        "release_sequence": 3,
        "package": {"name": "example-provider", "version": "1.0.0"},
        "artifact": {
            "filename": "example_provider-1.0.0-py3-none-any.whl",
            "sha256": "a" * 64,
            "size": 123,
        },
        "source": {"source_id": "source-1", "revision": "b" * 40},
        "build": {
            "build_id": "build-1",
            "commit": "b" * 40,
            "provenance_sha256": "c" * 64,
        },
        "dependency_lock": {"sha256": "d" * 64},
        "policy": {"policy_id": "policy-test", "revision": 1, "sha256": policy_sha},
        "entry_point": {
            "group": "ai_kiwoom_gateway.writer_manifest_signer_provider",
            "name": "approved",
            "value": "approved_signer:create_provider",
        },
        "target": {
            "python_implementation": "CPython",
            "python_version": "3.12.10",
            "abi": "cp312",
            "platform": "win_amd64",
        },
        "channel": "stable",
    }
    ras_canonical = canonical(ras_payload)
    ras_digest = hashlib.sha256(ras_canonical).hexdigest()
    ras_document = {
        "payload": ras_payload,
        "envelope": {
            "algorithm": "Ed25519",
            "key_id": "release-key",
            "value": base64.urlsafe_b64encode(release_key.sign(ras_canonical)).decode("ascii").rstrip("="),
        },
    }
    ras_raw = canonical(ras_document)

    class RasSource:
        def read_release_approval(self, requested_digest):
            assert requested_digest == ras_digest
            return ras_raw

    ras_verifier = SignedReleaseApprovalVerifier(
        source=RasSource(), clock=lambda: now
    )
    return {
        "bundle_verifier": bundle_verifier,
        "bundle": verified_bundle,
        "ras_verifier": ras_verifier,
        "ras_digest": ras_digest,
        "ras_payload": ras_payload,
        "ras_raw": ras_raw,
        "root_public": root_public,
        "root_key": root_key,
    }


def test_signed_trust_bundle_and_ras_verify_purpose_policy_and_target():
    fixture = _signed_trust_bundle_and_ras()
    bundle = fixture["bundle"]
    assert bundle.sequence == 1
    assert bundle.get_public_key("receipt-key", "INSTALLATION_RECEIPT") is not None
    assert bundle.get_public_key("receipt-key", "RELEASE_APPROVAL") is None
    assert bundle.has_active_policy("policy-test", 1, "e" * 64)

    verified = fixture["ras_verifier"].verify_release_approval(
        ras_sha256=fixture["ras_digest"],
        approval_id="approval-1",
        trust_snapshot=bundle,
    )
    assert verified.canonical_sha256 == fixture["ras_digest"]
    assert verified.channel == "stable"
    assert verified.target == {
        "python_implementation": "CPython",
        "python_version": "3.12.10",
        "abi": "cp312",
        "platform": "win_amd64",
    }


def test_signed_trust_bundle_rejects_unpinned_root_and_sequence_rollback():
    fixture = _signed_trust_bundle_and_ras()
    from ai_kiwoom_gateway.capture.provider_receipt_v2 import (
        ProviderInstallationReceiptV2Error,
        SignedTrustBundleVerifier,
    )

    verifier = fixture["bundle_verifier"]
    with pytest.raises(ProviderInstallationReceiptV2Error, match="root ID is not pinned"):
        verifier.verify_current_bundle(expected_root_id="other-root", expected_sequence=1)

    class RolledBackState:
        def get_trust_bundle_checkpoint(self, _root_id):
            return 2, "f" * 64

    # The same valid bundle cannot replace a newer accepted checkpoint.
    from datetime import datetime, timezone
    import base64
    import hashlib
    import json
    from cryptography.hazmat.primitives import serialization

    # Reuse the verifier's immutable source and pinned root material through the fixture.
    bundle_source = type("Source", (), {
        "read_trust_bundle": lambda self, _root, _seq: (
            fixture["bundle_verifier"]._source.read_trust_bundle("root-1", 1)
        )
    })()
    root_public = fixture["root_public"]
    rolled_back = SignedTrustBundleVerifier(
        source=bundle_source,
        state=RolledBackState(),
        root_id="root-1",
        root_key_id="root-key",
        root_public_key=root_public,
        root_public_key_sha256=hashlib.sha256(root_public).hexdigest(),
        public_key_decoder=lambda value: base64.b64decode(value, validate=True),
    )
    with pytest.raises(ProviderInstallationReceiptV2Error, match="rollback or sequence gap"):
        rolled_back.verify_current_bundle(expected_root_id="root-1", expected_sequence=1)


def test_signed_ras_rejects_content_digest_mismatch():
    fixture = _signed_trust_bundle_and_ras()
    from ai_kiwoom_gateway.capture.provider_receipt_v2 import ProviderInstallationReceiptV2Error

    with pytest.raises(ProviderInstallationReceiptV2Error, match="RAS digest or approval ID mismatch"):
        fixture["ras_verifier"].verify_release_approval(
            ras_sha256="f" * 64,
            approval_id="approval-1",
            trust_snapshot=fixture["bundle"],
        )


def test_signed_ras_rejects_tampered_signature():
    fixture = _signed_trust_bundle_and_ras()
    from ai_kiwoom_gateway.capture.provider_receipt_v2 import (
        ProviderInstallationReceiptV2Error,
        SignedReleaseApprovalVerifier,
    )
    import json

    tampered = json.loads(fixture["ras_raw"])
    tampered["envelope"]["value"] = "A" * 86
    raw = json.dumps(tampered, sort_keys=True, separators=(",", ":")).encode("utf-8")

    class TamperedRasSource:
        def read_release_approval(self, _digest):
            return raw

    verifier = SignedReleaseApprovalVerifier(source=TamperedRasSource())
    with pytest.raises(ProviderInstallationReceiptV2Error, match="RAS verification failed"):
        verifier.verify_release_approval(
            ras_sha256=fixture["ras_digest"],
            approval_id="approval-1",
            trust_snapshot=fixture["bundle"],
        )
