from __future__ import annotations

import base64
import hashlib
import io
from datetime import datetime, timezone

import pytest
from types import SimpleNamespace
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from aws_kms_writer_provider import provider as provider_module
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



def test_v2_s3_sources_use_content_addressed_keys_and_reject_unsafe_inventory_ref():
    import io
    from aws_kms_writer_provider.provider import (
        S3InventoryV2Source,
        S3ReceiptV2Source,
        S3ReleaseApprovalSource,
        S3TrustBundleSource,
        AwsKmsProviderError,
    )

    class FakeS3:
        def __init__(self):
            self.calls = []

        def get_object(self, *, Bucket, Key):
            self.calls.append((Bucket, Key))
            return {"Body": io.BytesIO(b"synthetic-object")}

    s3 = FakeS3()
    trust = S3TrustBundleSource(s3_client=s3, bucket="trust-bucket", prefix="bundles")
    ras = S3ReleaseApprovalSource(s3_client=s3, bucket="ras-bucket", prefix="releases")
    receipt = S3ReceiptV2Source(s3_client=s3, bucket="receipt-bucket", prefix="receipts")
    inventory = S3InventoryV2Source(s3_client=s3, bucket="inventory-bucket", prefix="inventories")

    assert trust.read_trust_bundle("root-1", 4) == b"synthetic-object"
    assert ras.read_release_approval("a" * 64) == b"synthetic-object"
    assert receipt.read_receipt_v2("install-1") == b"synthetic-object"
    assert inventory.read_inventory("install-1/inventory.json", "b" * 64) == b"synthetic-object"
    assert s3.calls == [
        ("trust-bucket", "bundles/root-1/4.json"),
        ("ras-bucket", f"releases/{'a' * 64}.json"),
        ("receipt-bucket", "receipts/install-1.json"),
        ("inventory-bucket", "inventories/install-1/inventory.json"),
    ]
    with pytest.raises(AwsKmsProviderError, match="safe object key"):
        inventory.read_inventory("../outside.json", "b" * 64)


def test_v2_dynamodb_sequence_state_reads_checkpoint_and_transacts_independent_scopes():
    import hashlib
    from aws_kms_writer_provider.provider import DynamoDbReceiptV2SequenceState

    class FakeDynamo:
        def __init__(self):
            self.items = {}
            self.transaction = None

        def get_item(self, **kwargs):
            key = kwargs["Key"]["state_id"]["S"]
            return {"Item": self.items.get(key, {})}

        def transact_write_items(self, *, TransactItems):
            self.transaction = TransactItems
            for item in TransactItems:
                state_id = item["Put"]["Item"]["state_id"]["S"]
                self.items[state_id] = item["Put"]["Item"]

    client = FakeDynamo()
    state = DynamoDbReceiptV2SequenceState(client=client, table_name="v2-sequence-state")
    assert state.get_trust_bundle_checkpoint("root-1") == (0, None)

    accepted = state.accept_verified(
        root_id="root-1",
        trust_bundle_sequence=2,
        trust_bundle_sha256="a" * 64,
        release_scope="stable:example-provider",
        release_sequence=5,
        release_approval_sha256="b" * 64,
        install_scope="install-1:target-1",
        install_sequence=9,
        receipt_id="receipt-1",
        receipt_sha256="c" * 64,
    )
    assert accepted is True
    assert len(client.transaction) == 4
    state_ids = [item["Put"]["Item"]["state_id"]["S"] for item in client.transaction]
    assert state_ids == [
        "v2#trust#root-1",
        "v2#release#" + hashlib.sha256(b"stable:example-provider").hexdigest(),
        "v2#install#" + hashlib.sha256(b"install-1:target-1").hexdigest(),
        "v2#receipt#receipt-1",
    ]
    assert state.get_trust_bundle_checkpoint("root-1") == (2, "a" * 64)
    assert all(
        "attribute_not_exists(#sequence)" in item["Put"]["ConditionExpression"]
        or "attribute_not_exists(#digest)" in item["Put"]["ConditionExpression"]
        for item in client.transaction
    )


def test_v2_dynamodb_sequence_state_returns_false_for_conditional_replay():
    from aws_kms_writer_provider.provider import DynamoDbReceiptV2SequenceState

    class ConditionalFailure(Exception):
        response = {
            "Error": {"Code": "TransactionCanceledException"},
            "CancellationReasons": [
                {"Code": "ConditionalCheckFailed"},
                {"Code": "None"},
                {"Code": "None"},
                {"Code": "None"},
            ],
        }

    class FakeDynamo:
        def transact_write_items(self, **_kwargs):
            raise ConditionalFailure()

    state = DynamoDbReceiptV2SequenceState(
        client=FakeDynamo(), table_name="v2-sequence-state"
    )
    assert state.accept_verified(
        root_id="root-1",
        trust_bundle_sequence=1,
        trust_bundle_sha256="a" * 64,
        release_scope="stable:example-provider",
        release_sequence=1,
        release_approval_sha256="b" * 64,
        install_scope="install-1:target-1",
        install_sequence=1,
        receipt_id="receipt-1",
        receipt_sha256="c" * 64,
    ) is False



def test_v2_writer_composition_rejects_v1_provider_load_path(monkeypatch):
    from aws_kms_writer_provider import provider as module
    import ai_kiwoom_gateway.capture.manifest_signing as signing

    bundle = module.WriterComposition(
        manifest_signer_provider_factory=object(),
        manifest_trust_registry=object(),
        receipt_adapters=object(),
        receipt_v2_adapters=object(),
    )
    monkeypatch.setattr(
        signing,
        "load_manifest_signer_provider",
        lambda **_kwargs: pytest.fail("v1 Entry Point loading must not run in v2 composition"),
    )
    with pytest.raises(module.AwsKmsProviderError, match="disabled in a Receipt v2 Writer composition"):
        bundle.load_manifest_signer_provider(policy=object(), installation_context=object())


def test_v2_writer_composition_fails_before_provider_loader_when_adapters_missing(monkeypatch):
    from aws_kms_writer_provider import provider as module
    import ai_kiwoom_gateway.capture.manifest_signing as signing

    bundle = module.WriterComposition(
        manifest_signer_provider_factory=object(),
        manifest_trust_registry=object(),
        receipt_adapters=None,
        receipt_v2_adapters=None,
    )
    monkeypatch.setattr(
        signing,
        "load_manifest_signer_provider",
        lambda **_kwargs: pytest.fail("provider loader must not run without v2 adapters"),
    )
    with pytest.raises(module.AwsKmsProviderError, match="Receipt v1 adapters are not configured"):
        bundle.load_manifest_signer_provider(policy=object(), installation_context=object())

def test_create_writer_composition_selects_v2_without_v1_adapters(monkeypatch):
    from aws_kms_writer_provider import provider as module

    calls = []
    monkeypatch.setattr(
        module, "create_writer_receipt_v2_adapters",
        lambda **kwargs: calls.append(("v2", kwargs)) or object(),
    )
    monkeypatch.setattr(
        module, "create_writer_manifest_trust_registry",
        lambda: calls.append(("trust", None)) or object(),
    )
    monkeypatch.setattr(
        module, "create_writer_receipt_verification_adapters",
        lambda: pytest.fail("Receipt v1 adapters must not be constructed for v2"),
    )

    decoder = lambda value: b"decoded"
    composition = module.create_writer_composition(
        receipt_version=2,
        trust_root_id="root-1",
        trust_root_key_id="root-key",
        trust_root_public_key=b"r" * 32,
        trust_root_public_key_sha256="a" * 64,
        trust_bundle_public_key_decoder=decoder,
    )
    assert composition.receipt_v2_adapters is not None
    assert composition.receipt_adapters is None
    assert [call[0] for call in calls] == ["v2", "trust"]
    assert calls[0][1]["trust_bundle_public_key_decoder"] is decoder


def test_create_writer_composition_v2_requires_all_pinned_root_inputs(monkeypatch):
    from aws_kms_writer_provider import provider as module

    monkeypatch.setattr(
        module, "create_writer_receipt_v2_adapters",
        lambda **_kwargs: pytest.fail("incomplete Trust Root must fail before adapter creation"),
    )
    with pytest.raises(module.AwsKmsProviderError, match="all pinned Trust Bundle"):
        module.create_writer_composition(
            receipt_version=2,
            trust_root_id="root-1",
        )


def test_create_writer_composition_rejects_v1_with_v2_trust_bootstrap(monkeypatch):
    from aws_kms_writer_provider import provider as module

    monkeypatch.setattr(
        module, "create_writer_receipt_verification_adapters",
        lambda: object(),
    )
    monkeypatch.setattr(
        module, "create_writer_manifest_trust_registry",
        lambda: object(),
    )
    with pytest.raises(module.AwsKmsProviderError, match="only for Receipt v2"):
        module.create_writer_composition(
            receipt_version=1,
            trust_root_id="root-1",
        )


def test_writer_receipt_v2_blocks_before_receipt_read_without_windows_identity_proof(monkeypatch, tmp_path):
    from aws_kms_writer_provider import provider as module

    class ReceiptSource:
        def read_receipt_v2(self, _installation_id):
            pytest.fail("Receipt must not be read before host identity/ACL proof")

    class Adapters:
        receipt_source = ReceiptSource()

    composition = module.WriterComposition(
        manifest_signer_provider_factory=object(),
        manifest_trust_registry=object(),
        receipt_adapters=None,
        receipt_v2_adapters=Adapters(),
    )
    monkeypatch.setattr(
        module,
        "observe_windows_target",
        lambda _root: SimpleNamespace(
            expected_target={
                "python_implementation": "CPython",
                "python_version": "3.12.10",
                "abi": "cp312-win_amd64",
                "platform": "win_amd64",
            },
            expected_inventory_target={
                "python_implementation": "CPython",
                "python_version": "3.12.10",
                "abi": "cp312-win_amd64",
                "platform": "win_amd64",
                "os_build": "22631",
                "filesystem_identity": "UNPROVEN",
            },
            install_root_observation="a" * 64,
        ),
    )

    with pytest.raises(module.AwsKmsProviderError, match="identity/ACL proof is not implemented"):
        composition.load_manifest_signer_provider_v2(
            provider_policy=object(),
            installation_id="install-1",
            target_id="target-1",
            install_root=str(tmp_path),
            deployment_id="deployment-1",
            environment_id="test",
            expected_target={
                "python_implementation": "CPython",
                "python_version": "3.12.10",
                "abi": "cp312-win_amd64",
                "platform": "win_amd64",
            },
            expected_install_root_id="authenticated-root-1",
            expected_inventory_target={
                "python_implementation": "CPython",
                "python_version": "3.12.10",
                "abi": "cp312-win_amd64",
                "platform": "win_amd64",
                "os_build": "22631",
                "filesystem_identity": "UNPROVEN",
            },
            trust_root_id="offline-root-1",
        )


def test_writer_receipt_v2_rejects_caller_host_context_mismatch(monkeypatch, tmp_path):
    from aws_kms_writer_provider import provider as module

    class ReceiptSource:
        def read_receipt_v2(self, _installation_id):
            pytest.fail("Receipt must not be read after host context mismatch")

    class Adapters:
        receipt_source = ReceiptSource()

    composition = module.WriterComposition(
        manifest_signer_provider_factory=object(),
        manifest_trust_registry=object(),
        receipt_adapters=None,
        receipt_v2_adapters=Adapters(),
    )
    monkeypatch.setattr(
        module,
        "observe_windows_target",
        lambda _root: SimpleNamespace(
            expected_target={
                "python_implementation": "CPython",
                "python_version": "3.12.10",
                "abi": "cp312-win_amd64",
                "platform": "win_amd64",
            },
            expected_inventory_target={
                "python_implementation": "CPython",
                "python_version": "3.12.10",
                "abi": "cp312-win_amd64",
                "platform": "win_amd64",
                "os_build": "22631",
                "filesystem_identity": "UNPROVEN",
            },
            install_root_observation="a" * 64,
        ),
    )
    with pytest.raises(module.AwsKmsProviderError, match="differs from independently observed"):
        composition.load_manifest_signer_provider_v2(
            provider_policy=object(),
            installation_id="install-1",
            target_id="target-1",
            install_root=str(tmp_path),
            deployment_id="deployment-1",
            environment_id="test",
            expected_target={"python_implementation": "CallerControlled"},
            expected_install_root_id="authenticated-root-1",
            expected_inventory_target={"filesystem_identity": "UNPROVEN"},
            trust_root_id="offline-root-1",
        )


def test_writer_receipt_v2_blocks_before_receipt_read_without_windows_identity_proof(
    monkeypatch, tmp_path
):
    class ReceiptSource:
        def read_receipt_v2(self, _installation_id):
            pytest.fail("Receipt must not be read before host identity/ACL proof")

    class Adapters:
        receipt_source = ReceiptSource()

    composition = provider_module.WriterComposition(
        manifest_signer_provider_factory=object(),
        manifest_trust_registry=object(),
        receipt_adapters=None,
        receipt_v2_adapters=Adapters(),
    )
    monkeypatch.setattr(
        provider_module,
        "observe_windows_target",
        lambda _root: SimpleNamespace(
            expected_target={
                "python_implementation": "CPython",
                "python_version": "3.12.10",
                "abi": "cp312-win_amd64",
                "platform": "win_amd64",
            },
            expected_inventory_target={
                "python_implementation": "CPython",
                "python_version": "3.12.10",
                "abi": "cp312-win_amd64",
                "platform": "win_amd64",
                "os_build": "22631",
                "filesystem_identity": "UNPROVEN",
            },
            install_root_observation="a" * 64,
        ),
    )
    with pytest.raises(
        AwsKmsProviderError, match="identity/ACL proof is not implemented"
    ):
        composition.load_manifest_signer_provider_v2(
            provider_policy=object(),
            installation_id="install-1",
            target_id="target-1",
            install_root=str(tmp_path),
            deployment_id="deployment-1",
            environment_id="test",
            expected_target={
                "python_implementation": "CPython",
                "python_version": "3.12.10",
                "abi": "cp312-win_amd64",
                "platform": "win_amd64",
            },
            expected_install_root_id="authenticated-root-1",
            expected_inventory_target={
                "python_implementation": "CPython",
                "python_version": "3.12.10",
                "abi": "cp312-win_amd64",
                "platform": "win_amd64",
                "os_build": "22631",
                "filesystem_identity": "UNPROVEN",
            },
            trust_root_id="offline-root-1",
        )


def test_writer_receipt_v2_rejects_caller_host_context_mismatch(monkeypatch, tmp_path):
    class ReceiptSource:
        def read_receipt_v2(self, _installation_id):
            pytest.fail("Receipt must not be read after host context mismatch")

    class Adapters:
        receipt_source = ReceiptSource()

    composition = provider_module.WriterComposition(
        manifest_signer_provider_factory=object(),
        manifest_trust_registry=object(),
        receipt_adapters=None,
        receipt_v2_adapters=Adapters(),
    )
    monkeypatch.setattr(
        provider_module,
        "observe_windows_target",
        lambda _root: SimpleNamespace(
            expected_target={
                "python_implementation": "CPython",
                "python_version": "3.12.10",
                "abi": "cp312-win_amd64",
                "platform": "win_amd64",
            },
            expected_inventory_target={
                "python_implementation": "CPython",
                "python_version": "3.12.10",
                "abi": "cp312-win_amd64",
                "platform": "win_amd64",
                "os_build": "22631",
                "filesystem_identity": "UNPROVEN",
            },
            install_root_observation="a" * 64,
        ),
    )
    with pytest.raises(
        AwsKmsProviderError, match="differs from independently observed"
    ):
        composition.load_manifest_signer_provider_v2(
            provider_policy=object(),
            installation_id="install-1",
            target_id="target-1",
            install_root=str(tmp_path),
            deployment_id="deployment-1",
            environment_id="test",
            expected_target={"python_implementation": "CallerControlled"},
            expected_install_root_id="authenticated-root-1",
            expected_inventory_target={"filesystem_identity": "UNPROVEN"},
            trust_root_id="offline-root-1",
        )
