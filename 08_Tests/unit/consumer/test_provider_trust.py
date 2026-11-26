from __future__ import annotations

import argparse
import asyncio
import hashlib
import importlib.util
import sys
from importlib import metadata
from pathlib import Path
from types import SimpleNamespace

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from ai_kiwoom_gateway.capture.manifest_signing import Ed25519ManifestSigner
from ai_kiwoom_gateway.capture.provider_trust import (
    ApprovedProviderDistribution,
    ApprovedSignerKey,
    ProviderTrustError,
    PROVIDER_CHALLENGE,
    load_trusted_manifest_signer,
    verify_provider_distribution,
    verify_signer_challenge,
)


class _Distribution:
    def __init__(self, *, name: str, version: str, entry_points, files, root: Path):
        self.metadata = {"Name": name}
        self.version = version
        self.entry_points = entry_points
        self.files = files
        self._root = root

    def locate_file(self, file):
        return self._root / file


def _distribution_fixture(tmp_path: Path, *, version="1.2.3", module_bytes=b"provider module"):
    package = tmp_path / "trusted_signer"
    package.mkdir()
    module = package / "__init__.py"
    module.write_bytes(module_bytes)
    file = Path("trusted_signer/__init__.py")
    entry_point = SimpleNamespace(
        group="ai_kiwoom_gateway.writer_manifest_signer_provider",
        value="trusted_signer:factory",
    )
    dist = _Distribution(
        name="trusted-signer-provider",
        version=version,
        entry_points=[entry_point],
        files=[file],
        root=tmp_path,
    )
    digest = hashlib.sha256()
    digest.update(str(file).encode("utf-8"))
    digest.update(b"\0")
    digest.update(module_bytes)
    digest.update(b"\0")
    return dist, digest.hexdigest()


def _public_record(key_id: str, private_key: Ed25519PrivateKey) -> ApprovedSignerKey:
    public_bytes = private_key.public_key().public_bytes(
        serialization.Encoding.Raw,
        serialization.PublicFormat.Raw,
    )
    return ApprovedSignerKey(
        key_id=key_id,
        public_key_bytes=public_bytes,
        public_key_sha256=hashlib.sha256(public_bytes).hexdigest(),
    )


def test_provider_distribution_requires_exact_name_version_and_hash(tmp_path):
    dist, digest = _distribution_fixture(tmp_path)
    approved = ApprovedProviderDistribution(
        distribution_name="trusted-signer-provider",
        version="1.2.3",
        artifact_sha256=digest,
    )
    assert verify_provider_distribution(
        approved, distributions={"trusted-signer-provider": dist}
    ) is dist


@pytest.mark.parametrize(
    "approved",
    [
        ApprovedProviderDistribution("different-provider", "1.2.3", "a" * 64),
        ApprovedProviderDistribution("trusted-signer-provider", "9.9.9", "a" * 64),
        ApprovedProviderDistribution("trusted-signer-provider", "1.2.3", "b" * 64),
    ],
)
def test_provider_distribution_rejects_unapproved_release(tmp_path, approved):
    dist, _ = _distribution_fixture(tmp_path)
    with pytest.raises(ProviderTrustError):
        verify_provider_distribution(
            approved, distributions={"trusted-signer-provider": dist}
        )


def test_provider_distribution_rejects_multiple_entry_points(tmp_path):
    dist, digest = _distribution_fixture(tmp_path)
    dist.entry_points.append(dist.entry_points[0])
    approved = ApprovedProviderDistribution("trusted-signer-provider", "1.2.3", digest)
    with pytest.raises(ProviderTrustError, match="exactly one"):
        verify_provider_distribution(
            approved, distributions={"trusted-signer-provider": dist}
        )


def test_signer_challenge_matches_independent_pinned_public_key():
    private_key = Ed25519PrivateKey.generate()
    approved = _public_record("synthetic-key-01", private_key)
    signer = Ed25519ManifestSigner("synthetic-key-01", private_key)
    verify_signer_challenge(signer, approved_keys={approved.key_id: approved})


def test_signer_challenge_rejects_same_length_signature_from_wrong_key():
    expected = Ed25519PrivateKey.generate()
    wrong = Ed25519PrivateKey.generate()
    approved = _public_record("synthetic-key-01", expected)
    signer = Ed25519ManifestSigner("synthetic-key-01", wrong)
    with pytest.raises(ProviderTrustError, match="does not match"):
        verify_signer_challenge(signer, approved_keys={approved.key_id: approved})


def test_signer_challenge_rejects_unpinned_key_id():
    private_key = Ed25519PrivateKey.generate()
    signer = Ed25519ManifestSigner("unknown-key", private_key)
    with pytest.raises(ProviderTrustError, match="not independently approved"):
        verify_signer_challenge(signer, approved_keys={})


def test_public_key_fingerprint_is_verified_at_configuration_time():
    private_key = Ed25519PrivateKey.generate()
    public_bytes = private_key.public_key().public_bytes(
        serialization.Encoding.Raw,
        serialization.PublicFormat.Raw,
    )
    with pytest.raises(ValueError, match="fingerprint"):
        ApprovedSignerKey(
            key_id="synthetic-key-01",
            public_key_bytes=public_bytes,
            public_key_sha256="0" * 64,
        )


def _writer_cli():
    root = Path(__file__).resolve().parents[3]
    source = root / "09_Validation" / "tools" / "capture_market_snapshot_production_readonly.py"
    spec = importlib.util.spec_from_file_location("n2e_writer_trusted_provider_cli", source)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _writer_args(tmp_path: Path) -> argparse.Namespace:
    return argparse.Namespace(
        ack_read_only_production=True,
        writer_code_identity="synthetic-build-identity",
        secret_provider="synthetic-only",
        db=str(tmp_path / "synthetic.sqlite3"),
        manifest=str(tmp_path / "manifest.json"),
        signer_trusted_public_key=[],
    )


@pytest.mark.parametrize("failure_mode", ["missing-provider-policy", "missing-key-policy"])
def test_writer_cli_trust_policy_failure_precedes_credentials_transport_and_database(
    tmp_path, monkeypatch, failure_mode
):
    cli = _writer_cli()
    args = _writer_args(tmp_path)

    def forbidden(*_args, **_kwargs):
        raise AssertionError("side effect setup occurred before signer trust validation")

    monkeypatch.setattr(cli, "create_secret_provider", forbidden)
    monkeypatch.setattr(cli, "HttpxRestTransport", forbidden)
    monkeypatch.setattr(cli.SQLiteStore, "open", forbidden)
    monkeypatch.setattr(cli.asyncio, "run", forbidden)

    import sys
    if failure_mode == "missing-provider-policy":
        monkeypatch.setitem(sys.modules, "ai_kiwoom_gateway_writer_trust_policy", None)
    elif failure_mode == "missing-key-policy":
        args.signer_trusted_public_key = []

    with pytest.raises(SystemExit):
        cli.main()
    assert not Path(args.db).exists()
    assert not Path(args.manifest).exists()


def test_load_trusted_signer_verifies_distribution_and_challenge_before_return(
    tmp_path, monkeypatch
):
    import ai_kiwoom_gateway.capture.provider_trust as trust

    private_key = Ed25519PrivateKey.generate()
    approved_key = _public_record("synthetic-key-01", private_key)
    signer = Ed25519ManifestSigner("synthetic-key-01", private_key)
    provider = SimpleNamespace(get_manifest_signer=lambda: signer)
    dist, digest = _distribution_fixture(tmp_path)
    approved_dist = ApprovedProviderDistribution(
        "trusted-signer-provider", "1.2.3", digest
    )
    monkeypatch.setattr(trust, "verify_provider_distribution", lambda _approved: dist)
    monkeypatch.setattr(trust, "load_manifest_signer_provider", lambda: provider)
    result = load_trusted_manifest_signer(
        approved_provider=approved_dist,
        approved_keys={approved_key.key_id: approved_key},
    )
    assert result is signer
    assert PROVIDER_CHALLENGE.startswith(
        b"AI-KIWOOM-GATEWAY:WRITER-MANIFEST-PROVIDER-IDENTITY:v1:"
    )

def test_writer_cli_wrong_challenge_key_fails_before_writer_setup(tmp_path, monkeypatch):
    cli = _writer_cli()
    args = _writer_args(tmp_path)
    import ai_kiwoom_gateway.capture.provider_trust as trust

    expected_private = Ed25519PrivateKey.generate()
    wrong_private = Ed25519PrivateKey.generate()
    expected_public = _public_record("synthetic-key-01", expected_private)
    wrong_signer = Ed25519ManifestSigner("synthetic-key-01", wrong_private)
    approved_provider = ApprovedProviderDistribution(
        "trusted-signer-provider", "1.2.3", "a" * 64
    )
    monkeypatch.setattr(cli, "_load_approved_provider_policy", lambda: approved_provider)
    monkeypatch.setattr(
        cli, "_load_approved_signer_keys",
        lambda _specifications: {expected_public.key_id: expected_public},
    )
    monkeypatch.setattr(
        cli, "load_trusted_manifest_signer",
        lambda **_kwargs: trust.verify_signer_challenge(
            wrong_signer, approved_keys={expected_public.key_id: expected_public}
        ),
    )

    def forbidden(*_args, **_kwargs):
        raise AssertionError("Writer setup began before challenge verification")

    monkeypatch.setattr(cli, "create_secret_provider", forbidden)
    monkeypatch.setattr(cli, "HttpxRestTransport", forbidden)
    monkeypatch.setattr(cli.SQLiteStore, "open", forbidden)
    monkeypatch.setattr(cli.asyncio, "run", forbidden)

    with pytest.raises(ProviderTrustError, match="does not match"):
        cli.main()
    assert not Path(args.db).exists()
    assert not Path(args.manifest).exists()
