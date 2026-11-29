from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zipfile import ZipFile

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from ai_kiwoom_gateway.capture.provider_provenance import (
    ProviderArtifactPolicy,
    ProviderInstallationContext,
    ProviderInstallationRequest,
)

import importlib.util

_INSTALLER_PATH = Path(__file__).resolve().parents[1] / "local_installer" / "n2e_synthetic_installer.py"
_INSTALLER_SPEC = importlib.util.spec_from_file_location("n2e_synthetic_installer", _INSTALLER_PATH)
if _INSTALLER_SPEC is None or _INSTALLER_SPEC.loader is None:
    raise ImportError(f"cannot load synthetic installer module from {_INSTALLER_PATH}")
_INSTALLER_MODULE = importlib.util.module_from_spec(_INSTALLER_SPEC)
# dataclasses resolves the module through sys.modules while creating slotted classes.
import sys
sys.modules[_INSTALLER_SPEC.name] = _INSTALLER_MODULE
_INSTALLER_SPEC.loader.exec_module(_INSTALLER_MODULE)

FakeReleaseApprovalVerifier = _INSTALLER_MODULE.FakeReleaseApprovalVerifier
LocalSyntheticInstaller = _INSTALLER_MODULE.LocalSyntheticInstaller
SyntheticInstallerError = _INSTALLER_MODULE.SyntheticInstallerError
SyntheticInstallerRequest = _INSTALLER_MODULE.SyntheticInstallerRequest


class FakeKms:
    def __init__(self):
        self.private = Ed25519PrivateKey.generate()
        self.raw = self.private.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        self.der = self.private.public_key().public_bytes(
            serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
        )
        self.calls = []

    def describe_key(self, **kwargs):
        self.calls.append("describe_key")
        return {"KeyMetadata": {
            "KeySpec": "ECC_NIST_EDWARDS25519",
            "KeyUsage": "SIGN_VERIFY",
            "KeyState": "Enabled",
        }}

    def get_public_key(self, **kwargs):
        self.calls.append("get_public_key")
        return {
            "KeySpec": "ECC_NIST_EDWARDS25519",
            "SigningAlgorithms": ["ED25519_SHA_512"],
            "PublicKey": self.der,
        }

    def sign(self, **kwargs):
        self.calls.append("sign")
        assert kwargs["MessageType"] == "RAW"
        return {"Signature": self.private.sign(kwargs["Message"])}


class FakeS3:
    def __init__(self):
        self.items = {}
        self.puts = []

    def put_object(self, **kwargs):
        self.puts.append(kwargs)
        key = (kwargs["Bucket"], kwargs["Key"])
        if key in self.items and kwargs.get("IfNoneMatch") == "*":
            raise RuntimeError("duplicate receipt object")
        self.items[key] = bytes(kwargs["Body"])
        return {}


def make_wheel(path: Path) -> Path:
    name = "ai_kiwoom_gateway_aws_kms_provider-0.1.0-py3-none-any.whl"
    wheel = path / name
    dist = "ai_kiwoom_gateway_aws_kms_provider-0.1.0.dist-info"
    group = "ai_kiwoom_gateway.writer_manifest_signer_provider"
    with ZipFile(wheel, "w") as z:
        z.writestr(f"{dist}/METADATA",
            "Metadata-Version: 2.1\nName: ai-kiwoom-gateway-aws-kms-provider\nVersion: 0.1.0\n\n")
        z.writestr(f"{dist}/WHEEL",
            "Wheel-Version: 1.0\nGenerator: synthetic\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
        z.writestr(f"{dist}/entry_points.txt",
            f"[{group}]\naws-kms = aws_kms_writer_provider.factory:create_provider\n")
    return wheel


def setup_installer(tmp_path, monkeypatch):
    wheel = make_wheel(tmp_path)
    kms = FakeKms()
    s3 = FakeS3()

    class FakeBoto3:
        def client(self, service):
            if service == "kms":
                return kms
            if service == "s3":
                return s3
            raise AssertionError(f"unexpected service: {service}")

        def resource(self, service):
            raise AssertionError(f"unexpected resource: {service}")

    monkeypatch.setitem(__import__("sys").modules, "boto3", FakeBoto3())
    monkeypatch.setenv("GW_N2E_RECEIPT_KMS_KEY_ARN",
        "arn:aws:kms:local:000000000000:key/synthetic-receipt")
    monkeypatch.setenv("GW_N2E_RECEIPT_KEY_ID", "synthetic-receipt-key")
    monkeypatch.setenv("GW_N2E_RECEIPT_PUBLIC_KEY_SHA256", hashlib.sha256(kms.raw).hexdigest())
    monkeypatch.setenv("GW_N2E_RECEIPT_BUCKET", "synthetic-only")
    monkeypatch.setenv("GW_N2E_RECEIPT_PREFIX", "offline")
    monkeypatch.setenv("GW_N2E_RECEIPT_KEY_STATUS", "ACTIVE")

    policy = ProviderArtifactPolicy(
        distribution_name="ai-kiwoom-gateway-aws-kms-provider",
        distribution_version="0.1.0",
        entry_point_group="ai_kiwoom_gateway.writer_manifest_signer_provider",
        entry_point_name="aws-kms",
        entry_point_value="aws_kms_writer_provider.factory:create_provider",
    )
    lock_hash = "b" * 64
    context = ProviderInstallationContext(
        issuer_id="synthetic-installer",
        audience="synthetic-writer",
        deployment_id="synthetic-deployment",
        environment_id="synthetic-environment",
        installation_id="synthetic-install-001",
        policy_id="synthetic-policy",
        policy_revision=1,
        source_id="synthetic-source",
        dependency_lock_sha256=lock_hash,
    )
    now = datetime.now(timezone.utc)
    receipt_request = ProviderInstallationRequest(
        issuer_id=context.issuer_id,
        audience=context.audience,
        issued_at=(now - timedelta(seconds=1)).isoformat(),
        not_before=now.isoformat(),
        expires_at=(now + timedelta(minutes=15)).isoformat(),
        receipt_id="synthetic-receipt-001",
        installation_id=context.installation_id,
        deployment_id=context.deployment_id,
        environment_id=context.environment_id,
        source_id=context.source_id,
        dependency_lock_sha256=lock_hash,
        build_id="synthetic-build",
        build_commit="c" * 40,
        policy_id=context.policy_id,
        policy_revision=1,
        sequence=1,
    )
    issuer = __import__(
        "aws_kms_writer_provider.provider", fromlist=["create_installer_receipt_issuer"]
    )
    issuer_obj = issuer.create_installer_receipt_issuer()

    installer = LocalSyntheticInstaller(
        policy=policy,
        context=context,
        release_verifier=FakeReleaseApprovalVerifier(),
        receipt_issuer=issuer_obj,
        staging_root=tmp_path / "dedicated-staging",
    )
    req = SyntheticInstallerRequest(
        wheel_path=wheel,
        approved_sha256=hashlib.sha256(wheel.read_bytes()).hexdigest(),
        dependency_lock_sha256=lock_hash,
        source_id=context.source_id,
        build_id="synthetic-build",
        build_commit="c" * 40,
        transaction_id="transaction-001",
    )
    return installer, req, receipt_request, kms, s3, wheel


def test_prepare_installer_copies_identical_approved_wheel_and_receipt(tmp_path, monkeypatch):
    installer, request, receipt_request, kms, s3, wheel = setup_installer(tmp_path, monkeypatch)
    result = installer.prepare(request, receipt_request=receipt_request)

    staged = Path(result.staged_path)
    assert result.state == "PREPARED_NOT_INSTALLED"
    assert staged.read_bytes() == wheel.read_bytes()
    assert hashlib.sha256(staged.read_bytes()).hexdigest() == result.wheel_sha256
    assert result.wheel_sha256 == request.approved_sha256
    assert result.installation_performed is False
    assert result.entry_point_loaded is False
    assert result.provider_executed is False
    manifest = json.loads((staged.parent / "preparation_manifest.json").read_text("utf-8"))
    assert manifest["wheel_sha256"] == result.wheel_sha256
    assert [p["ServerSideEncryption"] for p in s3.puts] == ["aws:kms"]
    assert s3.puts[0]["IfNoneMatch"] == "*"
    assert kms.calls == ["describe_key", "get_public_key", "sign"]


def test_rejects_source_digest_mismatch_before_issuer_or_staging(tmp_path, monkeypatch):
    installer, request, receipt_request, kms, s3, wheel = setup_installer(tmp_path, monkeypatch)
    wheel.write_bytes(wheel.read_bytes() + b"tamper")
    with pytest.raises(SyntheticInstallerError, match="digest"):
        installer.prepare(request, receipt_request=receipt_request)
    assert not (tmp_path / "dedicated-staging").exists()
    assert kms.calls == []
    assert s3.puts == []


def test_rejects_release_approval_false_before_receipt_issue(tmp_path, monkeypatch):
    installer, request, receipt_request, kms, s3, wheel = setup_installer(tmp_path, monkeypatch)

    class RejectVerifier:
        def verify(self, *args, **kwargs):
            return False

    installer._release_verifier = RejectVerifier()
    with pytest.raises(SyntheticInstallerError, match="approval"):
        installer.prepare(request, receipt_request=receipt_request)
    assert kms.calls == []
    assert s3.puts == []
    assert not (tmp_path / "dedicated-staging").exists()


def test_rejects_preexisting_transaction_directory(tmp_path, monkeypatch):
    installer, request, receipt_request, kms, s3, wheel = setup_installer(tmp_path, monkeypatch)
    staging_root = tmp_path / "dedicated-staging"
    (staging_root / "n2e-synthetic-installer-transaction-001").mkdir(parents=True)
    with pytest.raises(SyntheticInstallerError, match="already exists"):
        installer.prepare(request, receipt_request=receipt_request)
    # Refusing a pre-existing transaction occurs before Receipt signing.
    assert kms.calls == []
    assert s3.puts == []
    assert wheel.exists()
    assert not list((staging_root / "n2e-synthetic-installer-transaction-001").iterdir())


def test_refuses_staging_root_outside_temp_directory(tmp_path, monkeypatch):
    wheel = make_wheel(tmp_path)
    kms = FakeKms()
    s3 = FakeS3()

    class FakeBoto3:
        def client(self, service):
            return kms if service == "kms" else s3

    monkeypatch.setitem(__import__("sys").modules, "boto3", FakeBoto3())
    monkeypatch.setenv("GW_N2E_RECEIPT_KMS_KEY_ARN", "synthetic")
    monkeypatch.setenv("GW_N2E_RECEIPT_KEY_ID", "synthetic-key")
    monkeypatch.setenv("GW_N2E_RECEIPT_PUBLIC_KEY_SHA256", hashlib.sha256(kms.raw).hexdigest())
    monkeypatch.setenv("GW_N2E_RECEIPT_BUCKET", "synthetic-only")
    monkeypatch.setenv("GW_N2E_RECEIPT_PREFIX", "offline")
    monkeypatch.setenv("GW_N2E_RECEIPT_KEY_STATUS", "ACTIVE")

    policy = ProviderArtifactPolicy(
        distribution_name="ai-kiwoom-gateway-aws-kms-provider",
        distribution_version="0.1.0",
        entry_point_group="ai_kiwoom_gateway.writer_manifest_signer_provider",
        entry_point_name="aws-kms",
        entry_point_value="aws_kms_writer_provider.factory:create_provider",
    )
    context = ProviderInstallationContext(
        issuer_id="i", audience="a", deployment_id="d", environment_id="e",
        installation_id="x", policy_id="p", policy_revision=1,
        source_id="s", dependency_lock_sha256="b" * 64,
    )
    with pytest.raises(SyntheticInstallerError, match="temp directory"):
        LocalSyntheticInstaller(
            policy=policy,
            context=context,
            release_verifier=FakeReleaseApprovalVerifier(),
            receipt_issuer=object(),
            staging_root=Path("C:/n2e-not-temp"),
        )


def test_rejects_receipt_build_claim_mismatch_before_issuer(tmp_path, monkeypatch):
    installer, request, receipt_request, kms, s3, wheel = setup_installer(tmp_path, monkeypatch)
    bad_receipt_request = replace(receipt_request, build_commit="d" * 40)

    with pytest.raises(SyntheticInstallerError, match="claims differ"):
        installer.prepare(request, receipt_request=bad_receipt_request)

    assert kms.calls == []
    assert s3.puts == []
    assert not (tmp_path / "dedicated-staging").exists()
