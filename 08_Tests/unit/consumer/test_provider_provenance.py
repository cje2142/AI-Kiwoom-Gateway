from __future__ import annotations

from dataclasses import asdict
from types import SimpleNamespace

import pytest

from ai_kiwoom_gateway.capture.provider_provenance import (
    ProviderArtifactAttestation,
    ProviderArtifactPolicy,
    ProviderProvenanceError,
    verify_provider_entry_point_provenance,
)


POLICY = ProviderArtifactPolicy(
    distribution_name="approved-writer-signer",
    distribution_version="1.4.2",
    entry_point_group="ai_kiwoom_gateway.writer_manifest_signer_provider",
    entry_point_name="approved",
    entry_point_value="approved_signer:create_provider",
)

ATTESTATION = ProviderArtifactAttestation(
    distribution_name="approved_writer_signer",
    distribution_version="1.4.2",
    entry_point_group=POLICY.entry_point_group,
    entry_point_name="approved",
    entry_point_value="approved_signer:create_provider",
    artifact_sha256="a" * 64,
    source_id="approved-release-channel",
    installation_id="synthetic-installation",
    policy_revision=3,
)


class _Verifier:
    def __init__(self, result=True):
        self.result = result
        self.calls = 0

    def verify(self, attestation, policy):
        self.calls += 1
        return self.result


class _Distribution:
    metadata = {"Name": "Approved.Writer.Signer"}
    version = "1.4.2"


def _entry_point(**overrides):
    values = {
        "group": POLICY.entry_point_group,
        "name": POLICY.entry_point_name,
        "value": POLICY.entry_point_value,
        "dist": _Distribution(),
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_provider_provenance_accepts_exact_metadata_and_authenticated_attestation():
    verifier = _Verifier()
    verify_provider_entry_point_provenance(
        _entry_point(),
        policy=POLICY,
        attestation=ATTESTATION,
        verifier=verifier,
    )
    assert verifier.calls == 1


@pytest.mark.parametrize(
    "overrides",
    [
        {"group": "unapproved.group"},
        {"name": "unapproved"},
        {"value": "unapproved:factory"},
        {"dist": SimpleNamespace(metadata={"Name": "unapproved"}, version="1.4.2")},
        {"dist": SimpleNamespace(metadata={"Name": "approved-writer-signer"}, version="9.9")},
        {"dist": None},
    ],
)
def test_provider_provenance_rejects_entry_point_or_distribution_mismatch(overrides):
    verifier = _Verifier()
    with pytest.raises(ProviderProvenanceError):
        verify_provider_entry_point_provenance(
            _entry_point(**overrides),
            policy=POLICY,
            attestation=ATTESTATION,
            verifier=verifier,
        )
    assert verifier.calls == 0


def test_provider_provenance_rejects_unauthenticated_attestation():
    verifier = _Verifier(False)
    with pytest.raises(ProviderProvenanceError, match="not authenticated"):
        verify_provider_entry_point_provenance(
            _entry_point(),
            policy=POLICY,
            attestation=ATTESTATION,
            verifier=verifier,
        )
    assert verifier.calls == 1


@pytest.mark.parametrize(
    "changes",
    [
        {"artifact_sha256": "not-a-digest"},
        {"artifact_sha256": "A" * 64},
        {"source_id": ""},
        {"installation_id": ""},
        {"policy_revision": 0},
        {"policy_revision": True},
        {"distribution_version": "9.9"},
        {"entry_point_value": "other:factory"},
    ],
)
def test_provider_provenance_rejects_malformed_or_mismatched_attestation(changes):
    attestation = ProviderArtifactAttestation(**{**asdict(ATTESTATION), **changes})
    verifier = _Verifier()
    with pytest.raises(ProviderProvenanceError):
        verify_provider_entry_point_provenance(
            _entry_point(),
            policy=POLICY,
            attestation=attestation,
            verifier=verifier,
        )
    assert verifier.calls == 0


def test_provider_provenance_fails_closed_when_verifier_raises():
    class BrokenVerifier:
        def verify(self, *_args):
            raise OSError("synthetic verifier failure")

    with pytest.raises(ProviderProvenanceError, match="verification failed"):
        verify_provider_entry_point_provenance(
            _entry_point(),
            policy=POLICY,
            attestation=ATTESTATION,
            verifier=BrokenVerifier(),
        )




def _signed_receipt_loader_dependencies():
    receipt, context, trust, state, *_ = _receipt_fixture()
    class Source:
        def read_receipt(self, _installation_id):
            return receipt
    return context, Source(), trust, state


def test_loader_authenticates_before_entry_point_load(monkeypatch):
    import ai_kiwoom_gateway.capture.manifest_signing as signing

    context, source, trust, state = _signed_receipt_loader_dependencies()
    class FakeEntryPoint:
        group = POLICY.entry_point_group
        name = POLICY.entry_point_name
        value = POLICY.entry_point_value
        dist = _Distribution()
        load_calls = 0
        def load(self):
            self.load_calls += 1
            return lambda: SimpleNamespace(get_manifest_signer=lambda: object())
    ep = FakeEntryPoint()
    monkeypatch.setattr(signing, "entry_points", lambda **_kwargs: [ep])
    invalid_trust = type("InvalidTrust", (), {"get_public_key": lambda self, _key: b"z" * 32})()
    with pytest.raises(signing.ManifestSignerProviderError, match="installation provenance"):
        signing.load_manifest_signer_provider(
            policy=POLICY, installation_context=context, receipt_source=source,
            receipt_trust=invalid_trust, installation_state=state,
        )
    assert ep.load_calls == 0
    assert state.accepted == []


def test_loader_loads_factory_only_after_provenance_success(monkeypatch):
    import ai_kiwoom_gateway.capture.manifest_signing as signing

    context, source, trust, state = _signed_receipt_loader_dependencies()
    provider = SimpleNamespace(get_manifest_signer=lambda: object())
    class FakeEntryPoint:
        group = POLICY.entry_point_group
        name = POLICY.entry_point_name
        value = POLICY.entry_point_value
        dist = _Distribution()
        load_calls = 0
        def load(self):
            self.load_calls += 1
            return lambda: provider
    ep = FakeEntryPoint()
    monkeypatch.setattr(signing, "entry_points", lambda **_kwargs: [ep])
    result = signing.load_manifest_signer_provider(
        policy=POLICY, installation_context=context, receipt_source=source,
        receipt_trust=trust, installation_state=state,
    )
    assert result is provider
    assert ep.load_calls == 1
    assert state.highest == 7
    assert state.accepted == [
        ("installer-authority-test", "deployment-0001", 7, "receipt-0001")
    ]


def test_loader_rejects_provider_with_invalid_interface_without_consuming_receipt(monkeypatch):
    import ai_kiwoom_gateway.capture.manifest_signing as signing

    context, source, trust, state = _signed_receipt_loader_dependencies()
    class FakeEntryPoint:
        group = POLICY.entry_point_group
        name = POLICY.entry_point_name
        value = POLICY.entry_point_value
        dist = _Distribution()
        def load(self):
            return lambda: object()

    monkeypatch.setattr(signing, "entry_points", lambda **_kwargs: [FakeEntryPoint()])
    with pytest.raises(signing.ManifestSignerProviderError, match="invalid interface"):
        signing.load_manifest_signer_provider(
            policy=POLICY, installation_context=context, receipt_source=source,
            receipt_trust=trust, installation_state=state,
        )
    assert state.highest == 6
    assert state.accepted == []


def test_loader_rejects_installed_distribution_mismatch_before_load(monkeypatch):
    import ai_kiwoom_gateway.capture.manifest_signing as signing

    context, source, trust, state = _signed_receipt_loader_dependencies()
    class FakeEntryPoint:
        group = POLICY.entry_point_group
        name = POLICY.entry_point_name
        value = POLICY.entry_point_value
        dist = SimpleNamespace(metadata={"Name": "unapproved-provider"}, version="1.4.2")
        load_calls = 0
        def load(self):
            self.load_calls += 1
            return lambda: SimpleNamespace(get_manifest_signer=lambda: object())
    ep = FakeEntryPoint()
    monkeypatch.setattr(signing, "entry_points", lambda **_kwargs: [ep])
    with pytest.raises(signing.ManifestSignerProviderError, match="installation provenance"):
        signing.load_manifest_signer_provider(
            policy=POLICY, installation_context=context, receipt_source=source,
            receipt_trust=trust, installation_state=state,
        )
    assert ep.load_calls == 0
    assert state.accepted == []


def test_loader_rejects_multiple_entry_points_without_loading(monkeypatch):
    import ai_kiwoom_gateway.capture.manifest_signing as signing

    context, source, trust, state = _signed_receipt_loader_dependencies()
    class FakeEntryPoint:
        group = POLICY.entry_point_group
        name = POLICY.entry_point_name
        value = POLICY.entry_point_value
        dist = _Distribution()
        load_calls = 0
        def load(self):
            self.load_calls += 1
            return lambda: SimpleNamespace(get_manifest_signer=lambda: object())
    first, second = FakeEntryPoint(), FakeEntryPoint()
    monkeypatch.setattr(signing, "entry_points", lambda **_kwargs: [first, second])
    with pytest.raises(signing.ManifestSignerProviderError, match="exactly one"):
        signing.load_manifest_signer_provider(
            policy=POLICY, installation_context=context, receipt_source=source,
            receipt_trust=trust, installation_state=state,
        )
    assert first.load_calls == 0
    assert second.load_calls == 0
    assert state.accepted == []




from datetime import datetime, timedelta, timezone
import base64
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from ai_kiwoom_gateway.capture.provider_provenance import (
    ProviderInstallationContext,
    ProviderInstallationReceipt,
    ProviderInstallationReceiptError,
    canonical_installation_receipt_payload,
    verify_provider_installation_provenance,
)


def _receipt_fixture():
    now = datetime.now(timezone.utc)
    payload = {
        "schema_version": 1,
        "issuer_id": "installer-authority-test",
        "audience": "writer-test-deployment",
        "issued_at": now.isoformat(),
        "not_before": now.isoformat(),
        "expires_at": (now + timedelta(minutes=10)).isoformat(),
        "receipt_id": "receipt-0001",
        "installation_id": "install-0001",
        "deployment_id": "deployment-0001",
        "environment_id": "env-test",
        "distribution_name": POLICY.distribution_name,
        "distribution_version": POLICY.distribution_version,
        "wheel_filename": "approved_writer_signer-1.4.2-py3-none-any.whl",
        "wheel_sha256": "a" * 64,
        "source_id": "approved-release-channel",
        "entry_point_group": POLICY.entry_point_group,
        "entry_point_name": POLICY.entry_point_name,
        "entry_point_value": POLICY.entry_point_value,
        "lock_digest_algorithm": "sha256",
        "dependency_lock_sha256": "b" * 64,
        "build_id": "build-0001",
        "build_commit": "c" * 40,
        "policy_id": "provider-policy",
        "policy_revision": 3,
        "sequence": 7,
    }
    key = Ed25519PrivateKey.generate()
    signature = key.sign(canonical_installation_receipt_payload(payload))
    receipt = ProviderInstallationReceipt(
        payload=payload,
        signature_algorithm="Ed25519",
        signing_key_id="installer-key-01",
        signature=base64.b64encode(signature).decode("ascii"),
    )
    context = ProviderInstallationContext(
        issuer_id="installer-authority-test",
        audience="writer-test-deployment",
        deployment_id="deployment-0001",
        environment_id="env-test",
        installation_id="install-0001",
        policy_id="provider-policy",
        policy_revision=3,
        source_id="approved-release-channel",
        dependency_lock_sha256="b" * 64,
    )
    public = key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )

    class Trust:
        def get_public_key(self, key_id):
            return public if key_id == "installer-key-01" else None

    class State:
        def __init__(self):
            self.highest = 6
            self.accepted = []

        def highest_sequence(self, _issuer, _deployment):
            return self.highest

        def accept_if_newer(self, issuer, deployment, sequence, receipt_id):
            if sequence <= self.highest:
                return False
            self.accepted.append((issuer, deployment, sequence, receipt_id))
            self.highest = sequence
            return True

    return receipt, context, Trust(), State(), key, payload


def test_signed_installation_receipt_accepts_exact_deployment_binding():
    from ai_kiwoom_gateway.capture.provider_provenance import verify_provider_installation_receipt
    receipt, context, trust, state, _key, _payload = _receipt_fixture()
    verify_provider_installation_receipt(
        receipt, policy=POLICY, context=context, trust=trust, state=state
    )
    assert state.highest == 7
    assert state.accepted == [
        ("installer-authority-test", "deployment-0001", 7, "receipt-0001")
    ]


@pytest.mark.parametrize("field,value", [
    ("audience", "other-deployment"),
    ("deployment_id", "other-id"),
    ("environment_id", "other-env"),
    ("installation_id", "other-install"),
    ("source_id", "unapproved-source"),
    ("distribution_version", "9.9"),
    ("entry_point_value", "evil:factory"),
    ("dependency_lock_sha256", "d" * 64),
    ("wheel_sha256", "not-a-digest"),
])
def test_signed_installation_receipt_rejects_changed_or_mismatched_claims(field, value):
    from ai_kiwoom_gateway.capture.provider_provenance import verify_provider_installation_receipt
    receipt, context, trust, state, key, payload = _receipt_fixture()
    changed = dict(payload)
    changed[field] = value
    if field == "wheel_sha256" and value == "not-a-digest":
        # Canonicalization rejects malformed digests before signing is possible.
        with pytest.raises(ProviderInstallationReceiptError, match="digest is invalid"):
            canonical_installation_receipt_payload(changed)
    else:
        signature = key.sign(canonical_installation_receipt_payload(changed))
        bad_receipt = ProviderInstallationReceipt(
            payload=changed, signature_algorithm="Ed25519",
            signing_key_id="installer-key-01",
            signature=base64.b64encode(signature).decode("ascii"),
        )
        with pytest.raises(ProviderInstallationReceiptError):
            verify_provider_installation_receipt(
                bad_receipt, policy=POLICY, context=context, trust=trust, state=state
            )
    assert state.accepted == []


def test_signed_installation_receipt_rejects_tampered_signature():
    from ai_kiwoom_gateway.capture.provider_provenance import verify_provider_installation_receipt
    receipt, context, trust, state, _key, _payload = _receipt_fixture()
    tampered = ProviderInstallationReceipt(
        payload=receipt.payload, signature_algorithm="Ed25519",
        signing_key_id="installer-key-01",
        signature=base64.b64encode(b"x" * 64).decode("ascii"),
    )
    with pytest.raises(ProviderInstallationReceiptError, match="signature verification"):
        verify_provider_installation_receipt(
            tampered, policy=POLICY, context=context, trust=trust, state=state
        )
    assert state.accepted == []


def test_signed_installation_receipt_rejects_replay_and_rollback():
    from ai_kiwoom_gateway.capture.provider_provenance import verify_provider_installation_receipt
    receipt, context, trust, state, *_ = _receipt_fixture()
    state.highest = 7
    with pytest.raises(ProviderInstallationReceiptError, match="replayed or rolled back"):
        verify_provider_installation_receipt(
            receipt, policy=POLICY, context=context, trust=trust, state=state
        )
    assert state.accepted == []


def test_signed_installation_receipt_rejects_expired_receipt():
    from ai_kiwoom_gateway.capture.provider_provenance import verify_provider_installation_receipt
    receipt, context, trust, state, _key, payload = _receipt_fixture()
    expired = dict(payload)
    expired["issued_at"] = (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat()
    expired["not_before"] = (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat()
    expired["expires_at"] = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
    key = _key
    bad_receipt = ProviderInstallationReceipt(
        payload=expired, signature_algorithm="Ed25519",
        signing_key_id="installer-key-01",
        signature=base64.b64encode(key.sign(canonical_installation_receipt_payload(expired))).decode("ascii"),
    )
    with pytest.raises(ProviderInstallationReceiptError, match="stale or outside"):
        verify_provider_installation_receipt(
            bad_receipt, policy=POLICY, context=context, trust=trust, state=state
        )
    assert state.accepted == []


def test_provider_entry_point_is_verified_before_signed_receipt_is_consumed():
    receipt, context, trust, state, *_ = _receipt_fixture()
    ep = _entry_point()
    verify_provider_installation_provenance(
        ep, policy=POLICY, receipt=receipt, context=context, trust=trust,
        state=state, commit_state=False,
    )
    assert state.accepted == []

def test_loader_rejects_signed_receipt_before_entry_point_enumeration(monkeypatch):
    import ai_kiwoom_gateway.capture.manifest_signing as signing

    receipt, context, trust, state, *_ = _receipt_fixture()
    # A valid signed receipt is authenticated before discovery, but discovery
    # is still required to establish that exactly one approved Entry Point exists.
    monkeypatch.setattr(signing, "entry_points", lambda **_kwargs: [])

    class Source:
        def read_receipt(self, _installation_id):
            return receipt

    with pytest.raises(signing.ManifestSignerProviderError, match="exactly one"):
        signing.load_manifest_signer_provider(
            policy=POLICY,
            installation_context=context,
            receipt_source=Source(),
            receipt_trust=trust,
            installation_state=state,
        )
    assert state.accepted == []


def test_loader_rejects_invalid_receipt_before_entry_point_enumeration(monkeypatch):
    import ai_kiwoom_gateway.capture.manifest_signing as signing

    receipt, context, trust, state, *_ = _receipt_fixture()
    invalid = ProviderInstallationReceipt(
        payload=receipt.payload,
        signature_algorithm=receipt.signature_algorithm,
        signing_key_id=receipt.signing_key_id,
        signature=base64.b64encode(b"z" * 64).decode("ascii"),
    )

    class Source:
        def read_receipt(self, _installation_id):
            return invalid

    monkeypatch.setattr(
        signing,
        "entry_points",
        lambda **_kwargs: pytest.fail("Entry Point discovery must not occur for invalid receipt"),
    )
    with pytest.raises(signing.ManifestSignerProviderError, match="installation provenance"):
        signing.load_manifest_signer_provider(
            policy=POLICY,
            installation_context=context,
            receipt_source=Source(),
            receipt_trust=trust,
            installation_state=state,
        )
    assert state.accepted == []


def test_prepare_provider_installation_hashes_real_wheel_and_hands_payload_to_issuer(tmp_path):
    import base64
    from datetime import timedelta, timezone
    from hashlib import sha256
    from zipfile import ZIP_DEFLATED, ZipFile
    from ai_kiwoom_gateway.capture.provider_provenance import (
        ProviderInstallationContext, ProviderInstallationReceipt,
        ProviderInstallationRequest, prepare_provider_installation,
    )

    wheel = tmp_path / "approved_writer_signer-1.4.2-py3-none-any.whl"
    with ZipFile(wheel, "w", ZIP_DEFLATED) as archive:
        archive.writestr(
            "approved_writer_signer-1.4.2.dist-info/METADATA",
            "Metadata-Version: 2.1\nName: approved-writer-signer\nVersion: 1.4.2\n\n",
        )
        archive.writestr(
            "approved_writer_signer-1.4.2.dist-info/WHEEL",
            "Wheel-Version: 1.0\nGenerator: setuptools\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
        )
        archive.writestr(
            "approved_writer_signer-1.4.2.dist-info/entry_points.txt",
            "[ai_kiwoom_gateway.writer_manifest_signer_provider]\napproved = approved_signer:create_provider\n",
        )
    now = datetime.now(timezone.utc)
    context = ProviderInstallationContext(
        issuer_id="issuer-test", audience="writer-test", deployment_id="deploy-test",
        environment_id="env-test", installation_id="install-test", policy_id="policy-test",
        policy_revision=2, source_id="approved-source", dependency_lock_sha256="b" * 64,
    )
    request = ProviderInstallationRequest(
        issuer_id=context.issuer_id, audience=context.audience,
        issued_at=now.isoformat(), not_before=now.isoformat(),
        expires_at=(now + timedelta(minutes=15)).isoformat(),
        receipt_id="receipt-test", installation_id=context.installation_id,
        deployment_id=context.deployment_id, environment_id=context.environment_id,
        source_id=context.source_id, dependency_lock_sha256=context.dependency_lock_sha256,
        build_id="build-test", build_commit="d" * 40, policy_id=context.policy_id,
        policy_revision=context.policy_revision, sequence=3,
    )
    class Issuer:
        payload = None
        def issue(self, payload):
            self.payload = payload
            return ProviderInstallationReceipt(
                payload=payload, signature_algorithm="Ed25519",
                signing_key_id="external-key-1", signature=base64.b64encode(b"x" * 64).decode(),
            )
    issuer = Issuer()
    prepared = prepare_provider_installation(
        wheel, policy=POLICY, context=context, request=request, issuer=issuer
    )
    expected_hash = sha256(wheel.read_bytes()).hexdigest()
    assert prepared.wheel_sha256 == expected_hash
    assert issuer.payload["wheel_sha256"] == expected_hash
    assert issuer.payload["wheel_filename"] == wheel.name
    assert prepared.receipt.payload == issuer.payload


def test_prepare_provider_installation_rejects_wrong_wheel_before_issuer(tmp_path):
    from zipfile import ZipFile
    from ai_kiwoom_gateway.capture.provider_provenance import (
        ProviderInstallationContext, ProviderInstallationRequest,
        prepare_provider_installation,
    )
    wheel = tmp_path / "wrong-1.4.2-py3-none-any.whl"
    with ZipFile(wheel, "w") as archive:
        archive.writestr("wrong-1.4.2.dist-info/METADATA",
                         "Metadata-Version: 2.1\nName: wrong\nVersion: 1.4.2\n")
        archive.writestr("wrong-1.4.2.dist-info/WHEEL", "Wheel-Version: 1.0\n")
    now = datetime.now(timezone.utc)
    context = ProviderInstallationContext(
        issuer_id="i", audience="a", deployment_id="d", environment_id="e",
        installation_id="n", policy_id="p", policy_revision=1, source_id="s",
        dependency_lock_sha256="b" * 64,
    )
    request = ProviderInstallationRequest(
        issuer_id="i", audience="a", issued_at=now.isoformat(),
        not_before=now.isoformat(), expires_at=(now + timedelta(minutes=5)).isoformat(),
        receipt_id="r", installation_id="n", deployment_id="d", environment_id="e",
        source_id="s", dependency_lock_sha256="b" * 64, build_id="b",
        build_commit="c" * 40, policy_id="p", policy_revision=1, sequence=1,
    )
    class Issuer:
        calls = 0
        def issue(self, _payload): self.calls += 1
    issuer = Issuer()
    with pytest.raises(ProviderProvenanceError, match="filename"):
        prepare_provider_installation(wheel, policy=POLICY, context=context,
                                      request=request, issuer=issuer)
    assert issuer.calls == 0


def test_prepare_provider_installation_rejects_context_mismatch_before_issuer(tmp_path):
    from datetime import timedelta, timezone
    from zipfile import ZipFile
    from ai_kiwoom_gateway.capture.provider_provenance import (
        ProviderInstallationContext, ProviderInstallationRequest,
        ProviderInstallationReceiptError, prepare_provider_installation,
    )
    wheel = tmp_path / "approved_writer_signer-1.4.2-py3-none-any.whl"
    with ZipFile(wheel, "w") as archive:
        archive.writestr("approved_writer_signer-1.4.2.dist-info/METADATA",
                         "Metadata-Version: 2.1\nName: approved-writer-signer\nVersion: 1.4.2\n")
        archive.writestr("approved_writer_signer-1.4.2.dist-info/WHEEL", "Wheel-Version: 1.0\n")
        archive.writestr(
            "approved_writer_signer-1.4.2.dist-info/entry_points.txt",
            "[ai_kiwoom_gateway.writer_manifest_signer_provider]\napproved = approved_signer:create_provider\n",
        )
    now = datetime.now(timezone.utc)
    context = ProviderInstallationContext(
        issuer_id="issuer", audience="audience", deployment_id="deployment",
        environment_id="environment", installation_id="installation",
        policy_id="policy", policy_revision=1, source_id="source",
        dependency_lock_sha256="b" * 64,
    )
    request = ProviderInstallationRequest(
        issuer_id="wrong-issuer", audience="audience", issued_at=now.isoformat(),
        not_before=now.isoformat(), expires_at=(now + timedelta(minutes=5)).isoformat(),
        receipt_id="receipt", installation_id="installation",
        deployment_id="deployment", environment_id="environment", source_id="source",
        dependency_lock_sha256="b" * 64, build_id="build", build_commit="c" * 40,
        policy_id="policy", policy_revision=1, sequence=1,
    )
    class Issuer:
        calls = 0
        def issue(self, _payload): self.calls += 1
    issuer = Issuer()
    with pytest.raises(ProviderInstallationReceiptError, match="issuer_id"):
        prepare_provider_installation(wheel, policy=POLICY, context=context,
                                      request=request, issuer=issuer)
    assert issuer.calls == 0


@pytest.mark.parametrize(
    ("entry_points_text", "expected_error"),
    [
        (None, "exactly one METADATA, WHEEL and entry_points.txt"),
        ("[other.group]\napproved = approved_signer:create_provider\n",
         "Entry Point declaration does not match"),
        ("[ai_kiwoom_gateway.writer_manifest_signer_provider]\napproved = wrong:factory\n",
         "Entry Point declaration does not match"),
        ("[ai_kiwoom_gateway.writer_manifest_signer_provider]\napproved = approved_signer:create_provider\napproved = evil:factory\n",
         "could not be inspected"),
    ],
)
def test_prepare_provider_installation_rejects_missing_or_invalid_wheel_entry_point(
    tmp_path, entry_points_text, expected_error
):
    import base64
    from datetime import datetime, timedelta, timezone
    from zipfile import ZipFile
    from ai_kiwoom_gateway.capture.provider_provenance import (
        ProviderInstallationContext, ProviderInstallationReceipt,
        ProviderInstallationRequest, prepare_provider_installation,
    )

    wheel = tmp_path / "approved_writer_signer-1.4.2-py3-none-any.whl"
    with ZipFile(wheel, "w") as archive:
        archive.writestr(
            "approved_writer_signer-1.4.2.dist-info/METADATA",
            "Metadata-Version: 2.1\nName: approved-writer-signer\nVersion: 1.4.2\n",
        )
        archive.writestr(
            "approved_writer_signer-1.4.2.dist-info/WHEEL",
            "Wheel-Version: 1.0\nGenerator: setuptools\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
        )
        if entry_points_text is not None:
            archive.writestr(
                "approved_writer_signer-1.4.2.dist-info/entry_points.txt",
                entry_points_text,
            )

    now = datetime.now(timezone.utc)
    context = ProviderInstallationContext(
        issuer_id="issuer", audience="writer", deployment_id="deployment",
        environment_id="environment", installation_id="installation",
        policy_id="policy", policy_revision=1, source_id="source",
        dependency_lock_sha256="b" * 64,
    )
    request = ProviderInstallationRequest(
        issuer_id="issuer", audience="writer", issued_at=now.isoformat(),
        not_before=now.isoformat(), expires_at=(now + timedelta(minutes=5)).isoformat(),
        receipt_id="receipt", installation_id="installation",
        deployment_id="deployment", environment_id="environment", source_id="source",
        dependency_lock_sha256="b" * 64, build_id="build",
        build_commit="c" * 40, policy_id="policy", policy_revision=1, sequence=1,
    )

    class Issuer:
        calls = 0
        def issue(self, payload):
            self.calls += 1
            return ProviderInstallationReceipt(
                payload=payload, signature_algorithm="Ed25519",
                signing_key_id="test-key",
                signature=base64.b64encode(b"x" * 64).decode("ascii"),
            )

    issuer = Issuer()
    with pytest.raises(ProviderProvenanceError, match=expected_error):
        prepare_provider_installation(
            wheel, policy=POLICY, context=context, request=request, issuer=issuer
        )
    assert issuer.calls == 0




def test_loader_v2_policy_requires_complete_verifier_before_entry_point_discovery(monkeypatch):
    import ai_kiwoom_gateway.capture.manifest_signing as signing

    discovered = {"calls": 0}

    def forbidden_discovery(**_kwargs):
        discovered["calls"] += 1
        pytest.fail("Entry Point discovery must not occur without complete v2 trust adapters")

    monkeypatch.setattr(signing, "entry_points", forbidden_discovery)
    with pytest.raises(signing.ManifestSignerProviderError, match="Receipt v2 verifier"):
        signing.load_manifest_signer_provider(receipt_version=2)
    assert discovered["calls"] == 0


def test_loader_v2_policy_runs_injected_gate_before_any_entry_point_discovery(monkeypatch):
    import ai_kiwoom_gateway.capture.manifest_signing as signing

    calls = []

    def gate():
        calls.append("v2-gate")
        raise ValueError("synthetic RAS/Inventory rejection")

    monkeypatch.setattr(
        signing, "entry_points",
        lambda **_kwargs: pytest.fail("Entry Point discovery must not occur after v2 gate failure"),
    )
    with pytest.raises(signing.ManifestSignerProviderError, match="pre-load verification failed"):
        signing.load_manifest_signer_provider(
            receipt_version=2,
            receipt_v2_verifier=gate,
        )
    assert calls == ["v2-gate"]


def test_loader_v2_loads_provider_only_after_injected_gate_passes(monkeypatch):
    import ai_kiwoom_gateway.capture.manifest_signing as signing

    calls = []
    provider = SimpleNamespace(get_manifest_signer=lambda: object())

    class FakeEntryPoint:
        group = POLICY.entry_point_group
        name = POLICY.entry_point_name
        value = POLICY.entry_point_value
        dist = _Distribution()
        load_calls = 0

        def load(self):
            self.load_calls += 1
            return lambda: provider

    entry_point = FakeEntryPoint()

    def gate():
        calls.append("v2-gate")

    monkeypatch.setattr(signing, "entry_points", lambda **_kwargs: [entry_point])
    result = signing.load_manifest_signer_provider(
        policy=POLICY,
        receipt_version=2,
        receipt_v2_verifier=gate,
    )
    assert calls == ["v2-gate"]
    assert result is provider
    assert entry_point.load_calls == 1
