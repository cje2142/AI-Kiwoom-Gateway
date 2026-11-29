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



def test_staged_wheel_preparation_uses_real_aws_receipt_factory_with_fake_clients(
    tmp_path, monkeypatch
):
    """Exercise the actual Installer handoff through the actual AWS issuer factory.

    All KMS/S3 operations are served by local fakes. No real boto3 client,
    credentials, network, package installation, or AWS resource is used.
    """
    import base64
    import json
    import sys
    from datetime import timedelta
    from hashlib import sha256
    from zipfile import ZipFile

    from ai_kiwoom_gateway.capture.provider_provenance import (
        ProviderArtifactPolicy,
        ProviderInstallationContext,
        ProviderInstallationRequest,
        ProviderInstallationReceipt,
        canonical_installation_receipt_payload,
        prepare_provider_installation,
    )
    from aws_kms_writer_provider import provider as provider_module

    kms = FakeKms()

    class RecordingKms:
        def __init__(self):
            self.calls = []

        def describe_key(self, **kwargs):
            self.calls.append(("describe_key", kwargs))
            return {
                "KeyMetadata": {
                    "KeySpec": "ECC_NIST_EDWARDS25519",
                    "KeyUsage": "SIGN_VERIFY",
                    "KeyState": "Enabled",
                }
            }

        def get_public_key(self, **kwargs):
            self.calls.append(("get_public_key", kwargs))
            return {
                "KeySpec": "ECC_NIST_EDWARDS25519",
                "SigningAlgorithms": ["ED25519_SHA_512"],
                "PublicKey": kms.der,
            }

        def sign(self, **kwargs):
            self.calls.append(("sign", kwargs))
            assert kwargs["MessageType"] == "RAW"
            assert kwargs["SigningAlgorithm"] == "ED25519_SHA_512"
            return {"Signature": kms.private.sign(kwargs["Message"])}

    class RecordingS3:
        def __init__(self):
            self.items = {}
            self.put_calls = []
            self.get_calls = []

        def put_object(self, **kwargs):
            self.put_calls.append(kwargs)
            key = (kwargs["Bucket"], kwargs["Key"])
            if kwargs.get("IfNoneMatch") == "*" and key in self.items:
                raise RuntimeError("object already exists")
            self.items[key] = bytes(kwargs["Body"])
            return {}

        def get_object(self, **kwargs):
            self.get_calls.append(kwargs)
            return {"Body": io.BytesIO(self.items[(kwargs["Bucket"], kwargs["Key"])])}

    fake_kms = RecordingKms()
    fake_s3 = RecordingS3()
    boto3_calls = []

    class FakeBoto3:
        def client(self, service):
            boto3_calls.append(("client", service))
            if service == "kms":
                return fake_kms
            if service == "s3":
                return fake_s3
            raise AssertionError(f"unexpected AWS service: {service}")

        def resource(self, service):
            raise AssertionError(f"unexpected AWS resource: {service}")

    # The Provider module imports boto3 lazily in this factory. Replace the
    # module in-process so any real SDK client construction is impossible.
    monkeypatch.setitem(sys.modules, "boto3", FakeBoto3())

    env = {
        "GW_N2E_RECEIPT_KMS_KEY_ARN": "arn:aws:kms:local:000000000000:key/test-receipt",
        "GW_N2E_RECEIPT_KEY_ID": "receipt-test-key",
        "GW_N2E_RECEIPT_PUBLIC_KEY_SHA256": hashlib.sha256(kms.raw).hexdigest(),
        "GW_N2E_RECEIPT_BUCKET": "n2e-test-receipts",
        "GW_N2E_RECEIPT_PREFIX": "offline-tests",
        "GW_N2E_RECEIPT_KEY_STATUS": "ACTIVE",
    }
    for name, value in env.items():
        monkeypatch.setenv(name, value)

    # Create a structurally valid synthetic staged Wheel with the exact
    # approved distribution identity and Entry Point declaration.
    distribution = "ai-kiwoom-gateway-aws-kms-provider"
    version = "0.1.0"
    wheel_name = "ai_kiwoom_gateway_aws_kms_provider-0.1.0-py3-none-any.whl"
    wheel = tmp_path / wheel_name
    dist_info = "ai_kiwoom_gateway_aws_kms_provider-0.1.0.dist-info"
    group = "ai_kiwoom_gateway.writer_manifest_signer_provider"
    entry_point_name = "aws-kms"
    entry_point_value = "aws_kms_writer_provider.factory:create_provider"
    with ZipFile(wheel, "w") as archive:
        archive.writestr(
            f"{dist_info}/METADATA",
            "Metadata-Version: 2.1\\n"
            f"Name: {distribution}\\n"
            f"Version: {version}\\n\\n",
        )
        archive.writestr(
            f"{dist_info}/WHEEL",
            "Wheel-Version: 1.0\\nGenerator: test\\n"
            "Root-Is-Purelib: true\\nTag: py3-none-any\\n",
        )
        archive.writestr(
            f"{dist_info}/entry_points.txt",
            f"[{group}]\\n{entry_point_name} = {entry_point_value}\\n",
        )

    policy = ProviderArtifactPolicy(
        distribution_name=distribution,
        distribution_version=version,
        entry_point_group=group,
        entry_point_name=entry_point_name,
        entry_point_value=entry_point_value,
    )
    now = datetime.now(timezone.utc)
    context = ProviderInstallationContext(
        issuer_id="test-installer",
        audience="test-writer",
        deployment_id="test-deployment",
        environment_id="test-environment",
        installation_id="test-installation-001",
        policy_id="test-provider-policy",
        policy_revision=1,
        source_id="local-test-fixture",
        dependency_lock_sha256="b" * 64,
    )
    request = ProviderInstallationRequest(
        issuer_id=context.issuer_id,
        audience=context.audience,
        issued_at=(now - timedelta(seconds=5)).isoformat(),
        not_before=now.isoformat(),
        expires_at=(now + timedelta(minutes=30)).isoformat(),
        receipt_id="test-receipt-001",
        installation_id=context.installation_id,
        deployment_id=context.deployment_id,
        environment_id=context.environment_id,
        source_id=context.source_id,
        dependency_lock_sha256=context.dependency_lock_sha256,
        build_id="test-build-001",
        build_commit="c" * 40,
        policy_id=context.policy_id,
        policy_revision=context.policy_revision,
        sequence=1,
    )

    # Exercise the real factory function rather than directly constructing
    # AwsKmsInstallationReceiptIssuer in the test.
    issuer = provider_module.create_installer_receipt_issuer()
    assert isinstance(issuer, AwsKmsInstallationReceiptIssuer)

    prepared = prepare_provider_installation(
        wheel,
        policy=policy,
        context=context,
        request=request,
        issuer=issuer,
    )

    expected_hash = sha256(wheel.read_bytes()).hexdigest()
    assert prepared.wheel_sha256 == expected_hash
    assert prepared.receipt.payload["wheel_filename"] == wheel.name
    assert prepared.receipt.payload["wheel_sha256"] == expected_hash
    assert len(prepared.receipt.payload) == 25
    canonical = canonical_installation_receipt_payload(prepared.receipt.payload)

    # The captured KMS signature must authenticate the exact canonical
    # Receipt payload delivered by prepare_provider_installation().
    signature = base64.b64decode(prepared.receipt.signature, validate=True)
    kms.private.public_key().verify(signature, canonical)
    assert [name for name, _ in fake_kms.calls] == [
        "describe_key", "get_public_key", "sign"
    ]

    # The factory's real S3 adapter must publish exactly one conditional,
    # SSE-KMS-protected object at the installation-specific key.
    assert len(fake_s3.put_calls) == 1
    put = fake_s3.put_calls[0]
    assert put["Bucket"] == "n2e-test-receipts"
    assert put["Key"] == "offline-tests/test-installation-001.json"
    assert put["IfNoneMatch"] == "*"
    assert put["ServerSideEncryption"] == "aws:kms"
    assert json.loads(fake_s3.items[(put["Bucket"], put["Key"])]) == {
        "payload": prepared.receipt.payload,
        "signature_algorithm": "Ed25519",
        "signing_key_id": "receipt-test-key",
        "signature": prepared.receipt.signature,
    }
    assert boto3_calls == [("client", "kms"), ("client", "s3")]
    assert fake_s3.get_calls == []
