from __future__ import annotations

import base64
import hashlib
import io
from datetime import datetime, timezone

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from aws_kms_writer_provider.provider import (
    AwsKmsEd25519Signer,
    AwsKmsInstallationReceiptIssuer,
    AwsKmsProviderError,
    AwsKmsTrustRegistry,
    AwsKmsWriterManifestProvider,
    DynamoDbInstallationState,
)


class FakeS3:
    def __init__(self):
        self.items = {}

    def put_object(self, **kwargs):
        key = (kwargs["Bucket"], kwargs["Key"])
        if kwargs.get("IfNoneMatch") == "*" and key in self.items:
            raise RuntimeError("object already exists")
        self.items[key] = kwargs["Body"]
        return {}

    def get_object(self, **kwargs):
        return {"Body": io.BytesIO(self.items[(kwargs["Bucket"], kwargs["Key"])])}


class FakeKms:
    def __init__(self):
        self.private = Ed25519PrivateKey.generate()
        self.raw = self.private.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        self.der = self.private.public_key().public_bytes(
            serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
        )
        self.sign_requests = []

    def describe_key(self, **_kwargs):
        return {"KeyMetadata": {
            "KeySpec": "ECC_NIST_EDWARDS25519",
            "KeyUsage": "SIGN_VERIFY",
            "KeyState": "Enabled",
        }}

    def get_public_key(self, **_kwargs):
        return {
            "KeySpec": "ECC_NIST_EDWARDS25519",
            "SigningAlgorithms": ["ED25519_SHA_512"],
            "PublicKey": self.der,
        }

    def sign(self, **kwargs):
        assert kwargs["MessageType"] == "RAW"
        assert kwargs["SigningAlgorithm"] == "ED25519_SHA_512"
        self.sign_requests.append(dict(kwargs))
        return {"Signature": self.private.sign(kwargs["Message"])}


def test_kms_signer_preserves_raw_ed25519_contract():
    kms = FakeKms()
    signer = AwsKmsEd25519Signer(kms, "writer-key", "kms-key")
    message = b"challenge"
    signature = signer.sign(message)
    kms.private.public_key().verify(signature, message)
    assert len(signature) == 64


def test_provider_requires_out_of_band_public_key_fingerprint():
    kms = FakeKms()
    provider = AwsKmsWriterManifestProvider(
        kms_client=kms, logical_key_id="writer-key", kms_key_id="kms-key",
        expected_public_key_sha256=hashlib.sha256(kms.raw).hexdigest(),
    )
    assert provider.get_manifest_signer().key_id == "writer-key"

    wrong = AwsKmsWriterManifestProvider(
        kms_client=kms, logical_key_id="writer-key", kms_key_id="kms-key",
        expected_public_key_sha256="0" * 64,
    )
    with pytest.raises(AwsKmsProviderError, match="fingerprint mismatch"):
        wrong.get_manifest_signer()


def test_trust_registry_returns_raw_public_key_for_only_pinned_id():
    kms = FakeKms()
    now = datetime.now(timezone.utc)
    registry = AwsKmsTrustRegistry(
        kms_client=kms, logical_key_id="writer-key", kms_key_id="kms-key",
        fingerprint=hashlib.sha256(kms.raw).hexdigest(),
        not_before=now.replace(year=now.year - 1),
        not_after=now.replace(year=now.year + 1),
        status="ACTIVE",
    )
    assert registry.get_record("writer-key").public_key == kms.raw
    assert registry.get_record("other-key") is None



def test_trust_registry_rejects_inactive_and_out_of_window_keys():
    kms = FakeKms()
    now = datetime.now(timezone.utc)
    common = dict(
        kms_client=kms, logical_key_id="writer-key", kms_key_id="kms-key",
        fingerprint=hashlib.sha256(kms.raw).hexdigest(),
        not_before=now, not_after=now.replace(year=now.year + 1),
    )
    inactive = AwsKmsTrustRegistry(**common, status="INACTIVE", clock=lambda: now)
    expired = AwsKmsTrustRegistry(
        **{**common, "not_before": now.replace(year=now.year - 2),
           "not_after": now.replace(year=now.year - 1)},
        status="ACTIVE", clock=lambda: now,
    )
    future = AwsKmsTrustRegistry(
        **{**common, "not_before": now.replace(year=now.year + 1),
           "not_after": now.replace(year=now.year + 2)},
        status="ACTIVE", clock=lambda: now,
    )
    assert inactive.get_record("writer-key") is None
    assert expired.get_record("writer-key") is None
    assert future.get_record("writer-key") is None


def test_trust_registry_rejects_naive_or_inverted_validity_window():
    kms = FakeKms()
    now = datetime.now(timezone.utc)
    common = dict(
        kms_client=kms, logical_key_id="writer-key", kms_key_id="kms-key",
        fingerprint="a" * 64, status="ACTIVE",
    )
    with pytest.raises(ValueError, match="timezone-aware"):
        AwsKmsTrustRegistry(
            **common, not_before=now.replace(tzinfo=None),
            not_after=now.replace(year=now.year + 1),
        )
    with pytest.raises(ValueError, match="validity window"):
        AwsKmsTrustRegistry(
            **common, not_before=now.replace(year=now.year + 1),
            not_after=now,
        )


def test_s3_receipt_source_rejects_installation_key_payload_mismatch():
    from aws_kms_writer_provider.provider import S3InstallationReceiptSource

    class WrongKeyS3:
        def get_object(self, **_kwargs):
            payload = {
                "schema_version": 1, "issuer_id": "issuer-01", "audience": "writer",
                "issued_at": "2026-01-01T00:00:00+00:00",
                "not_before": "2026-01-01T00:00:00+00:00",
                "expires_at": "2999-01-01T00:00:00+00:00",
                "receipt_id": "receipt-01", "installation_id": "other-install",
                "deployment_id": "deploy-01", "environment_id": "production",
                "distribution_name": "approved-writer-signer", "distribution_version": "1.4.2",
                "wheel_filename": "approved_writer_signer-1.4.2-py3-none-any.whl",
                "wheel_sha256": "a" * 64, "source_id": "release-01",
                "entry_point_group": "ai_kiwoom_gateway.writer_manifest_signer_provider",
                "entry_point_name": "aws-kms",
                "entry_point_value": "aws_kms_writer_provider.factory:create_provider",
                "lock_digest_algorithm": "sha256", "dependency_lock_sha256": "b" * 64,
                "build_id": "build-01", "build_commit": "c" * 40,
                "policy_id": "policy-01", "policy_revision": 1, "sequence": 1,
            }
            envelope = {
                "payload": payload, "signature_algorithm": "Ed25519",
                "signing_key_id": "receipt-key-01", "signature": base64.b64encode(b"x" * 64).decode(),
            }
            import json
            return {"Body": io.BytesIO(json.dumps(envelope).encode())}

    source = S3InstallationReceiptSource(
        s3_client=WrongKeyS3(), bucket="receipt-bucket", prefix="receipts"
    )
    with pytest.raises(AwsKmsProviderError, match="unavailable"):
        source.read_receipt("requested-install")


def test_s3_receipt_source_rejects_malformed_signature_envelope():
    from aws_kms_writer_provider.provider import S3InstallationReceiptSource

    class MalformedS3:
        def get_object(self, **_kwargs):
            return {"Body": io.BytesIO(b'{"payload": {}, "signature": "not-base64"}')}

    source = S3InstallationReceiptSource(
        s3_client=MalformedS3(), bucket="receipt-bucket", prefix="receipts"
    )
    with pytest.raises(AwsKmsProviderError, match="unavailable"):
        source.read_receipt("install-01")


def test_dynamodb_state_uses_conditional_sequence_update():
    class ConditionalCheckFailed(Exception):
        def __init__(self):
            self.response = {"Error": {"Code": "ConditionalCheckFailedException"}}

    class Table:
        def __init__(self):
            self.item = {}

        def get_item(self, **_kwargs):
            return {"Item": self.item}

        def update_item(self, **kwargs):
            sequence = kwargs["ExpressionAttributeValues"][":sequence"]
            if self.item.get("highest_sequence", 0) >= sequence:
                raise ConditionalCheckFailed()
            self.item = {
                "highest_sequence": sequence,
                "receipt_id": kwargs["ExpressionAttributeValues"][":receipt_id"],
            }

    table = Table()
    state = DynamoDbInstallationState(table=table)
    assert state.highest_sequence("issuer", "deployment") == 0
    assert state.accept_if_newer("issuer", "deployment", 1, "receipt-1")
    assert not state.accept_if_newer("issuer", "deployment", 1, "receipt-2")
    assert state.highest_sequence("issuer", "deployment") == 1



def test_receipt_issuer_rejects_existing_object_with_different_signed_body():
    from ai_kiwoom_gateway.capture.provider_provenance import canonical_installation_receipt_payload

    now = datetime.now(timezone.utc).isoformat()
    payload = {
        "schema_version": 1, "issuer_id": "issuer-01", "audience": "writer",
        "issued_at": now, "not_before": now, "expires_at": "2999-01-01T00:00:00+00:00",
        "receipt_id": "receipt-01", "installation_id": "install-conflict",
        "deployment_id": "deploy-01", "environment_id": "production",
        "distribution_name": "approved-writer-signer", "distribution_version": "1.4.2",
        "wheel_filename": "approved_writer_signer-1.4.2-py3-none-any.whl",
        "wheel_sha256": "a" * 64, "source_id": "release-01",
        "entry_point_group": "ai_kiwoom_gateway.writer_manifest_signer_provider",
        "entry_point_name": "aws-kms",
        "entry_point_value": "aws_kms_writer_provider.factory:create_provider",
        "lock_digest_algorithm": "sha256", "dependency_lock_sha256": "b" * 64,
        "build_id": "build-01", "build_commit": "c" * 40,
        "policy_id": "policy-01", "policy_revision": 1, "sequence": 1,
    }
    canonical_installation_receipt_payload(payload)
    kms, s3 = FakeKms(), FakeS3()
    issuer = AwsKmsInstallationReceiptIssuer(
        kms_client=kms, s3_client=s3, kms_key_id="receipt-kms-key",
        logical_key_id="receipt-key-01", fingerprint=hashlib.sha256(kms.raw).hexdigest(),
        bucket="receipt-bucket", prefix="provider-receipts", status="ACTIVE",
    )
    key = ("receipt-bucket", "provider-receipts/install-conflict.json")
    s3.items[key] = b'{"different":"object"}'
    with pytest.raises(AwsKmsProviderError, match="different content"):
        issuer.issue(payload)


def test_receipt_issuer_signs_and_publishes_existing_v1_payload_once():
    from ai_kiwoom_gateway.capture.provider_provenance import (
        canonical_installation_receipt_payload,
    )
    from aws_kms_writer_provider.provider import (
        S3InstallationReceiptSource,
    )

    now = datetime.now(timezone.utc).isoformat()
    payload = {
        "schema_version": 1,
        "issuer_id": "issuer-01",
        "audience": "writer",
        "issued_at": now,
        "not_before": now,
        "expires_at": "2999-01-01T00:00:00+00:00",
        "receipt_id": "receipt-01",
        "installation_id": "install-01",
        "deployment_id": "deploy-01",
        "environment_id": "production",
        "distribution_name": "approved-writer-signer",
        "distribution_version": "1.4.2",
        "wheel_filename": "approved_writer_signer-1.4.2-py3-none-any.whl",
        "wheel_sha256": "a" * 64,
        "source_id": "release-01",
        "entry_point_group": "ai_kiwoom_gateway.writer_manifest_signer_provider",
        "entry_point_name": "aws-kms",
        "entry_point_value": "aws_kms_writer_provider.factory:create_provider",
        "lock_digest_algorithm": "sha256",
        "dependency_lock_sha256": "b" * 64,
        "build_id": "build-01",
        "build_commit": "c" * 40,
        "policy_id": "policy-01",
        "policy_revision": 1,
        "sequence": 1,
    }
    canonical = canonical_installation_receipt_payload(payload)
    kms, s3 = FakeKms(), FakeS3()
    issuer = AwsKmsInstallationReceiptIssuer(
        kms_client=kms,
        s3_client=s3,
        kms_key_id="receipt-kms-key",
        logical_key_id="receipt-key-01",
        fingerprint=hashlib.sha256(kms.raw).hexdigest(),
        bucket="receipt-bucket",
        prefix="provider-receipts",
        status="ACTIVE",
    )
    receipt = issuer.issue(payload)
    raw_signature = base64.b64decode(receipt.signature)
    kms.private.public_key().verify(raw_signature, canonical)

    source = S3InstallationReceiptSource(
        s3_client=s3, bucket="receipt-bucket", prefix="provider-receipts"
    )
    assert source.read_receipt("install-01") == receipt
    # A retry signs deterministically and is accepted only after the existing
    # immutable object is read back byte-for-byte identical.
    assert issuer.issue(payload) == receipt


def test_receipt_key_trust_returns_no_key_when_revoked():
    from aws_kms_writer_provider.provider import AwsKmsReceiptTrust

    kms = FakeKms()
    trust = AwsKmsReceiptTrust(
        kms_client=kms, key_id="receipt-key", kms_key_id="receipt-kms-key",
        fingerprint=hashlib.sha256(kms.raw).hexdigest(), status="REVOKED",
    )
    assert trust.get_public_key("receipt-key") is None


def test_kms_signer_rejects_message_above_api_limit_before_calling_kms():
    kms = FakeKms()
    signer = AwsKmsEd25519Signer(kms, "writer-key", "kms-key")
    with pytest.raises(AwsKmsProviderError, match="1..4096"):
        signer.sign(b"x" * 4097)


def test_writer_composition_builds_complete_dependency_bundle_without_aws(monkeypatch):
    from datetime import datetime, timedelta, timezone
    from aws_kms_writer_provider import provider as module

    calls = []

    class FakeKmsClient:
        pass

    class FakeS3Client:
        pass

    class FakeTable:
        pass

    class FakeDynamoResource:
        def Table(self, name):
            calls.append(("table", name))
            return FakeTable()

    class FakeBoto3:
        def client(self, service):
            calls.append(("client", service))
            return FakeKmsClient() if service == "kms" else FakeS3Client()

        def resource(self, service):
            calls.append(("resource", service))
            return FakeDynamoResource()

    import sys
    monkeypatch.setitem(sys.modules, "boto3", FakeBoto3())

    values = {
        "GW_N2E_MANIFEST_KEY_ID": "manifest-key",
        "GW_N2E_MANIFEST_KMS_KEY_ARN": "arn:aws:kms:region:account:key/manifest",
        "GW_N2E_MANIFEST_PUBLIC_KEY_SHA256": "a" * 64,
        "GW_N2E_MANIFEST_KEY_STATUS": "ACTIVE",
        "GW_N2E_MANIFEST_NOT_BEFORE": (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(),
        "GW_N2E_MANIFEST_NOT_AFTER": (datetime.now(timezone.utc) + timedelta(days=30)).isoformat(),
        "GW_N2E_RECEIPT_KEY_ID": "receipt-key",
        "GW_N2E_RECEIPT_KMS_KEY_ARN": "arn:aws:kms:region:account:key/receipt",
        "GW_N2E_RECEIPT_PUBLIC_KEY_SHA256": "b" * 64,
        "GW_N2E_RECEIPT_KEY_STATUS": "ACTIVE",
        "GW_N2E_RECEIPT_BUCKET": "receipt-bucket",
        "GW_N2E_RECEIPT_PREFIX": "provider-receipts",
        "GW_N2E_RECEIPT_STATE_TABLE": "receipt-state",
    }
    for name, value in values.items():
        monkeypatch.setenv(name, value)

    bundle = module.create_writer_composition()

    from aws_kms_writer_provider.factory import create_provider
    assert bundle.manifest_signer_provider_factory is create_provider
    assert isinstance(bundle.manifest_trust_registry, module.AwsKmsTrustRegistry)
    assert isinstance(bundle.receipt_adapters, module.WriterReceiptVerificationAdapters)
    assert isinstance(bundle.receipt_adapters.receipt_source, module.S3InstallationReceiptSource)
    assert isinstance(bundle.receipt_adapters.receipt_trust, module.AwsKmsReceiptTrust)
    assert isinstance(bundle.receipt_adapters.installation_state, module.DynamoDbInstallationState)
    assert calls.count(("client", "kms")) == 2
    assert calls.count(("client", "s3")) == 1
    assert calls.count(("resource", "dynamodb")) == 1
    assert ("table", "receipt-state") in calls


def test_writer_composition_delegates_provider_loading_and_signer_resolution(monkeypatch):
    from aws_kms_writer_provider import provider as module

    # Keep construction local; no boto3/AWS path is needed for delegation checks.
    adapters = module.WriterReceiptVerificationAdapters(
        receipt_source=object(),
        receipt_trust=object(),
        installation_state=object(),
    )
    registry = object()
    bundle = module.WriterComposition(
        manifest_signer_provider_factory=object(),
        manifest_trust_registry=registry,
        receipt_adapters=adapters,
    )
    calls = {}

    def fake_load(**kwargs):
        calls["load"] = kwargs
        return "provider"

    def fake_resolve(provider, *, trust_registry):
        calls["resolve"] = (provider, trust_registry)
        return "signer"

    import ai_kiwoom_gateway.capture.manifest_signing as signing
    monkeypatch.setattr(signing, "load_manifest_signer_provider", fake_load)
    monkeypatch.setattr(signing, "resolve_manifest_signer", fake_resolve)

    policy = object()
    context = object()
    assert bundle.load_manifest_signer_provider(
        policy=policy, installation_context=context
    ) == "provider"
    assert calls["load"] == {
        "policy": policy,
        "installation_context": context,
        "receipt_source": adapters.receipt_source,
        "receipt_trust": adapters.receipt_trust,
        "installation_state": adapters.installation_state,
    }

    assert bundle.resolve_manifest_signer("provider") == "signer"
    assert calls["resolve"] == ("provider", registry)


def _writer_composition_integration_fixture(monkeypatch, *, tamper_receipt=False):
    """Build the real composition/loader/resolver chain entirely with local doubles."""
    from datetime import timedelta
    from types import SimpleNamespace

    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    from ai_kiwoom_gateway.capture.provider_provenance import (
        ProviderArtifactPolicy,
        ProviderInstallationContext,
        ProviderInstallationReceipt,
        canonical_installation_receipt_payload,
    )
    from aws_kms_writer_provider import provider as provider_module

    now = datetime.now(timezone.utc)
    receipt_private = Ed25519PrivateKey.generate()
    receipt_public = receipt_private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )

    manifest_kms = FakeKms()
    manifest_fingerprint = hashlib.sha256(manifest_kms.raw).hexdigest()

    policy = ProviderArtifactPolicy(
        distribution_name="ai-kiwoom-gateway-aws-kms-provider",
        distribution_version="0.1.0",
        entry_point_group="ai_kiwoom_gateway.writer_manifest_signer_provider",
        entry_point_name="aws-kms",
        entry_point_value="aws_kms_writer_provider.factory:create_provider",
    )
    context = ProviderInstallationContext(
        issuer_id="installer-authority",
        audience="writer-production-contract-test",
        deployment_id="writer-deployment",
        environment_id="offline-test",
        installation_id="writer-installation-001",
        policy_id="aws-kms-provider-policy",
        policy_revision=2,
        source_id="approved-build-channel",
        dependency_lock_sha256="b" * 64,
    )

    payload = {
        "schema_version": 1,
        "issuer_id": context.issuer_id,
        "audience": context.audience,
        "issued_at": (now - timedelta(seconds=5)).isoformat(),
        "not_before": now.isoformat(),
        "expires_at": (now + timedelta(minutes=20)).isoformat(),
        "receipt_id": "writer-receipt-001",
        "installation_id": context.installation_id,
        "deployment_id": context.deployment_id,
        "environment_id": context.environment_id,
        "distribution_name": policy.distribution_name,
        "distribution_version": policy.distribution_version,
        "wheel_filename": "ai_kiwoom_gateway_aws_kms_provider-0.1.0-py3-none-any.whl",
        "wheel_sha256": "a" * 64,
        "source_id": context.source_id,
        "entry_point_group": policy.entry_point_group,
        "entry_point_name": policy.entry_point_name,
        "entry_point_value": policy.entry_point_value,
        "lock_digest_algorithm": "sha256",
        "dependency_lock_sha256": context.dependency_lock_sha256,
        "build_id": "build-writer-integration",
        "build_commit": "c" * 40,
        "policy_id": context.policy_id,
        "policy_revision": context.policy_revision,
        "sequence": 1,
    }
    canonical = canonical_installation_receipt_payload(payload)
    signature = receipt_private.sign(canonical)
    if tamper_receipt:
        signature = b"x" * 64

    receipt = ProviderInstallationReceipt(
        payload=payload,
        signature_algorithm="Ed25519",
        signing_key_id="installer-receipt-key",
        signature=base64.b64encode(signature).decode("ascii"),
    )

    class ReceiptSource:
        def read_receipt(self, installation_id):
            assert installation_id == context.installation_id
            return receipt

    class ReceiptTrust:
        def get_public_key(self, key_id):
            return receipt_public if key_id == "installer-receipt-key" else None

    class InstallationState:
        def __init__(self):
            self.highest = 0
            self.accepted = []

        def highest_sequence(self, issuer_id, deployment_id):
            assert (issuer_id, deployment_id) == (
                context.issuer_id, context.deployment_id
            )
            return self.highest

        def accept_if_newer(self, issuer_id, deployment_id, sequence, receipt_id):
            if sequence <= self.highest:
                return False
            self.highest = sequence
            self.accepted.append((issuer_id, deployment_id, sequence, receipt_id))
            return True

    class ManifestTrustRegistry:
        def get_record(self, key_id):
            assert key_id == "manifest-writer-key"
            from ai_kiwoom_gateway.capture.manifest_signing import ManifestTrustRecord
            return ManifestTrustRecord(
                key_id=key_id,
                algorithm="Ed25519",
                public_key=manifest_kms.raw,
                status="ACTIVE",
                not_before=now - timedelta(days=1),
                not_after=now + timedelta(days=30),
            )

    adapters = provider_module.WriterReceiptVerificationAdapters(
        receipt_source=ReceiptSource(),
        receipt_trust=ReceiptTrust(),
        installation_state=InstallationState(),
    )
    composition = provider_module.WriterComposition(
        manifest_signer_provider_factory=object(),
        manifest_trust_registry=ManifestTrustRegistry(),
        receipt_adapters=adapters,
    )

    # Make the real Entry Point factory's boto3 dependency local and observable.
    calls = []
    class FakeBoto3:
        def client(self, service):
            calls.append(("client", service))
            assert service == "kms"
            return manifest_kms

    fake_boto3 = SimpleNamespace(client=FakeBoto3().client)
    import aws_kms_writer_provider.factory as factory_module
    monkeypatch.setattr(factory_module, "boto3", fake_boto3)

    class FakeDistribution:
        metadata = {"Name": policy.distribution_name}
        version = policy.distribution_version

    class FakeEntryPoint:
        group = policy.entry_point_group
        name = policy.entry_point_name
        value = policy.entry_point_value
        dist = FakeDistribution()

        def __init__(self):
            self.load_calls = 0

        def load(self):
            self.load_calls += 1
            from aws_kms_writer_provider.factory import create_provider
            return create_provider

    entry_point = FakeEntryPoint()
    import ai_kiwoom_gateway.capture.manifest_signing as signing_module
    monkeypatch.setattr(
        signing_module,
        "entry_points",
        lambda **kwargs: [entry_point] if kwargs.get("group") == policy.entry_point_group else [],
    )

    env = {
        "GW_N2E_MANIFEST_KEY_ID": "manifest-writer-key",
        "GW_N2E_MANIFEST_KMS_KEY_ARN": "arn:aws:kms:local:000000000000:key/manifest",
        "GW_N2E_MANIFEST_PUBLIC_KEY_SHA256": manifest_fingerprint,
    }
    for key, value in env.items():
        monkeypatch.setenv(key, value)

    return SimpleNamespace(
        composition=composition,
        policy=policy,
        context=context,
        state=adapters.installation_state,
        entry_point=entry_point,
        manifest_kms=manifest_kms,
        receipt_payload=payload,
        boto_calls=calls,
    )


def test_writer_composition_full_loader_and_manifest_challenge_flow(monkeypatch):
    """Exercise Composition → Receipt gate → Entry Point factory → trust challenge."""
    fixture = _writer_composition_integration_fixture(monkeypatch)
    composition = fixture.composition

    provider = composition.load_manifest_signer_provider(
        policy=fixture.policy,
        installation_context=fixture.context,
    )

    assert fixture.entry_point.load_calls == 1
    assert fixture.state.highest == 1
    assert fixture.state.accepted == [
        ("installer-authority", "writer-deployment", 1, "writer-receipt-001")
    ]
    assert fixture.boto_calls == [("client", "kms")]

    signer = composition.resolve_manifest_signer(provider)
    assert signer.key_id == "manifest-writer-key"
    assert len([entry for entry in fixture.manifest_kms.sign_requests]) == 1


def test_writer_composition_invalid_receipt_stops_before_entry_point_and_state(monkeypatch):
    """An invalid Receipt must fail closed before loading code or consuming sequence."""
    from ai_kiwoom_gateway.capture.manifest_signing import ManifestSignerProviderError

    fixture = _writer_composition_integration_fixture(
        monkeypatch, tamper_receipt=True
    )

    with pytest.raises(ManifestSignerProviderError, match="installation provenance"):
        fixture.composition.load_manifest_signer_provider(
            policy=fixture.policy,
            installation_context=fixture.context,
        )

    assert fixture.entry_point.load_calls == 0
    assert fixture.state.highest == 0
    assert fixture.state.accepted == []
