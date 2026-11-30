from __future__ import annotations

from datetime import datetime, timezone

import argparse
import asyncio
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from ai_kiwoom_gateway.capture.manifest_signing import (
    ManifestSignerProviderError,
    ManifestTrustRecord,
    resolve_manifest_signer,
    Ed25519ManifestSigner,
    load_manifest_signer_provider,
    verify_writer_manifest,
)
from ai_kiwoom_gateway.consumer.market_rest_bridge import (
    MarketCaptureConsumerIngestor,
    SQLiteMarketCapturePoller,
)
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime
def _writer_cli():
    root = Path(__file__).resolve().parents[3]
    source = root / "09_Validation" / "tools" / "capture_market_snapshot_production_readonly.py"
    spec = importlib.util.spec_from_file_location("n2e_writer_cli_test", source)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _args(tmp_path: Path) -> argparse.Namespace:
    return argparse.Namespace(
        ack_read_only_production=True,
        writer_code_identity="synthetic-test-build",
        secret_provider="synthetic-test-only",
        db=str(tmp_path / "synthetic.sqlite3"),
        manifest=str(tmp_path / "manifest.json"),
    )


def test_writer_run_without_provider_fails_before_any_side_effect(tmp_path, monkeypatch):
    cli = _writer_cli()
    args = _args(tmp_path)

    def forbidden(*_args, **_kwargs):
        raise AssertionError("side effect occurred before signer-provider validation")

    monkeypatch.setattr(cli, "create_secret_provider", forbidden)
    monkeypatch.setattr(cli.SQLiteStore, "open", forbidden)
    monkeypatch.setattr(cli, "HttpxRestTransport", forbidden)
    with pytest.raises(SystemExit, match="provider is required; fail closed"):
        asyncio.run(cli.run(
            args,
            manifest_signer_provider=None,
            manifest_trust_registry=_SyntheticTrustRegistry(None),
        ))
    assert not Path(args.db).exists()
    assert not Path(args.manifest).exists()


@pytest.mark.parametrize(
    "provider",
    [
        object(),
        SimpleNamespace(get_manifest_signer=lambda: object()),
        SimpleNamespace(
            get_manifest_signer=lambda: SimpleNamespace(
                key_id="bad-test-key", sign=lambda _payload: b"bad"
            )
        ),
    ],
)
def test_writer_run_rejects_invalid_provider_before_side_effect(tmp_path, monkeypatch, provider):
    cli = _writer_cli()
    args = _args(tmp_path)

    def forbidden(*_args, **_kwargs):
        raise AssertionError("side effect occurred before signer validation")

    monkeypatch.setattr(cli, "create_secret_provider", forbidden)
    monkeypatch.setattr(cli.SQLiteStore, "open", forbidden)
    if getattr(provider, "get_manifest_signer", None) is not None:
        signer = provider.get_manifest_signer()
        if getattr(signer, "key_id", None) == "bad-test-key":
            trusted_public = Ed25519PrivateKey.generate().public_key().public_bytes(
                serialization.Encoding.Raw,
                serialization.PublicFormat.Raw,
            )
            registry = _SyntheticTrustRegistry(
                _trust_record("bad-test-key", trusted_public)
            )
        else:
            registry = _SyntheticTrustRegistry(None)
    else:
        registry = _SyntheticTrustRegistry(None)

    with pytest.raises(SystemExit, match="invalid interface|64-byte|challenge verification"):
        asyncio.run(cli.run(
            args,
            manifest_signer_provider=provider,
            manifest_trust_registry=registry,
        ))
    assert not Path(args.db).exists()


def test_main_fails_closed_when_no_external_provider_is_installed(monkeypatch, tmp_path):
    cli = _writer_cli()
    monkeypatch.setattr(cli, "parse_args", lambda: _args(tmp_path))
    monkeypatch.setattr(
        cli,
        "load_manifest_signer_provider",
        lambda **_kwargs: (_ for _ in ()).throw(
            ManifestSignerProviderError(
                "exactly one protected Writer manifest signer provider must be installed"
            )
        ),
    )
    monkeypatch.setattr(
        cli.asyncio,
        "run",
        lambda *_args, **_kwargs: pytest.fail("run must not start"),
    )
    policy, context, receipt_source, receipt_trust, installation_state = _synthetic_provider_provenance()
    with pytest.raises(SystemExit, match="exactly one protected Writer"):
        cli.main(
            manifest_trust_registry=_SyntheticTrustRegistry(None),
            provider_artifact_policy=policy,
            provider_installation_context=context,
            provider_installation_receipt_source=receipt_source,
            provider_installation_receipt_trust=receipt_trust,
            provider_installation_state=installation_state,
        )
    assert not Path(_args(tmp_path).db).exists()


def test_main_loads_synthetic_provider_only_after_provenance_verification(tmp_path, monkeypatch):
    import ai_kiwoom_gateway.capture.manifest_signing as signing

    cli = _writer_cli()
    args = _args(tmp_path)
    monkeypatch.setattr(cli, "parse_args", lambda: args)
    monkeypatch.setattr(
        cli.asyncio, "run", lambda coroutine: (coroutine.close(), 0)[1]
    )

    policy, context, receipt_source, receipt_trust, installation_state = _synthetic_provider_provenance()
    provider = _SyntheticProvider(object())
    loaded = {"factory": 0, "load": 0}

    class FakeEntryPoint:
        group = policy.entry_point_group
        name = policy.entry_point_name
        value = policy.entry_point_value
        dist = SimpleNamespace(
            metadata={"Name": policy.distribution_name},
            version=policy.distribution_version,
        )

        def load(self):
            loaded["load"] += 1
            return self.factory

        @staticmethod
        def factory():
            loaded["factory"] += 1
            return provider

    entry_point = FakeEntryPoint()
    monkeypatch.setattr(signing, "entry_points", lambda **_kwargs: [entry_point])

    result = cli.main(
        manifest_trust_registry=_SyntheticTrustRegistry(None),
        provider_artifact_policy=policy,
        provider_installation_context=context,
        provider_installation_receipt_source=receipt_source,
        provider_installation_receipt_trust=receipt_trust,
        provider_installation_state=installation_state,
    )
    assert result == 0
    assert loaded == {"factory": 1, "load": 1}
    assert provider.calls == 0
    assert installation_state.highest == 1


def test_main_rejects_invalid_installation_receipt_before_provider_load(tmp_path, monkeypatch):
    import ai_kiwoom_gateway.capture.manifest_signing as signing
    from ai_kiwoom_gateway.capture.provider_provenance import ProviderInstallationReceipt

    cli = _writer_cli()
    monkeypatch.setattr(cli, "parse_args", lambda: _args(tmp_path))
    policy, context, receipt_source, receipt_trust, installation_state = _synthetic_provider_provenance()
    receipt = receipt_source.read_receipt(context.installation_id)
    receipt_source.read_receipt = lambda _installation_id: ProviderInstallationReceipt(
        payload=receipt.payload,
        signature_algorithm="Ed25519",
        signing_key_id=receipt.signing_key_id,
        signature="eA==" * 20,
    )
    monkeypatch.setattr(
        signing, "entry_points",
        lambda **_kwargs: pytest.fail("Entry Point discovery must not occur before receipt authentication"),
    )
    with pytest.raises(SystemExit, match="installation provenance"):
        cli.main(
            manifest_trust_registry=_SyntheticTrustRegistry(None),
            provider_artifact_policy=policy,
            provider_installation_context=context,
            provider_installation_receipt_source=receipt_source,
            provider_installation_receipt_trust=receipt_trust,
            provider_installation_state=installation_state,
        )
    assert installation_state.highest == 0
    assert not Path(_args(tmp_path).db).exists()


class _SyntheticProvider:
    def __init__(self, signer):
        self.signer = signer
        self.calls = 0

    def get_manifest_signer(self):
        self.calls += 1
        return self.signer


class _SyntheticTransport:
    async def aclose(self):
        return None


class _SyntheticWriter:
    async def start(self):
        return None

    async def stop(self):
        return None


class _SyntheticCollector:
    async def collect(self, request):
        return SimpleNamespace(
            status="PERSISTED",
            capture_id=f"synthetic-{request.source_endpoint}",
            store_sequence=1,
            error_code=None,
        )


def _synthetic_provider_provenance():
    import base64
    from datetime import timedelta
    from ai_kiwoom_gateway.capture.provider_provenance import (
        ProviderArtifactPolicy,
        ProviderInstallationContext,
        ProviderInstallationReceipt,
        canonical_installation_receipt_payload,
    )

    policy = ProviderArtifactPolicy(
        distribution_name="synthetic-provider",
        distribution_version="1.0.0",
        entry_point_group="ai_kiwoom_gateway.writer_manifest_signer_provider",
        entry_point_name="synthetic",
        entry_point_value="synthetic_provider:create_provider",
    )
    now = datetime.now(timezone.utc)
    payload = {
        "schema_version": 1, "issuer_id": "synthetic-installer",
        "audience": "synthetic-writer", "issued_at": now.isoformat(),
        "not_before": now.isoformat(),
        "expires_at": (now + timedelta(minutes=10)).isoformat(),
        "receipt_id": "synthetic-receipt", "installation_id": "synthetic-installation",
        "deployment_id": "synthetic-deployment", "environment_id": "synthetic-env",
        "distribution_name": policy.distribution_name, "distribution_version": policy.distribution_version,
        "wheel_filename": "synthetic_provider-1.0.0-py3-none-any.whl",
        "wheel_sha256": "a" * 64, "source_id": "synthetic-source",
        "entry_point_group": policy.entry_point_group, "entry_point_name": policy.entry_point_name,
        "entry_point_value": policy.entry_point_value, "lock_digest_algorithm": "sha256",
        "dependency_lock_sha256": "b" * 64, "build_id": "synthetic-build",
        "build_commit": "c" * 40, "policy_id": "synthetic-policy",
        "policy_revision": 1, "sequence": 1,
    }
    key = Ed25519PrivateKey.generate()
    signature = base64.b64encode(
        key.sign(canonical_installation_receipt_payload(payload))
    ).decode("ascii")
    receipt = ProviderInstallationReceipt(payload, "Ed25519", "synthetic-key", signature)
    context = ProviderInstallationContext(
        issuer_id="synthetic-installer", audience="synthetic-writer",
        deployment_id="synthetic-deployment", environment_id="synthetic-env",
        installation_id="synthetic-installation", policy_id="synthetic-policy",
        policy_revision=1, source_id="synthetic-source", dependency_lock_sha256="b" * 64,
    )
    public = key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    class Trust:
        def get_public_key(self, key_id):
            return public if key_id == "synthetic-key" else None
    class State:
        def __init__(self): self.highest = 0
        def highest_sequence(self, _issuer, _deployment): return self.highest
        def accept_if_newer(self, _issuer, _deployment, sequence, _receipt_id):
            if sequence <= self.highest: return False
            self.highest = sequence
            return True
    class Source:
        def read_receipt(self, _installation_id): return receipt
    return policy, context, Source(), Trust(), State()


def test_provider_discovery_requires_exactly_one_entry_point(monkeypatch):
    import ai_kiwoom_gateway.capture.manifest_signing as signing

    monkeypatch.setattr(signing, "entry_points", lambda **_kwargs: [])
    policy, context, receipt_source, receipt_trust, installation_state = _synthetic_provider_provenance()
    with pytest.raises(ManifestSignerProviderError, match="exactly one"):
        load_manifest_signer_provider(
            policy=policy, installation_context=context, receipt_source=receipt_source,
            receipt_trust=receipt_trust, installation_state=installation_state
        )


from datetime import datetime, timezone
from ai_kiwoom_gateway.capture.manifest_signing import (
    ManifestTrustRecord,
    resolve_manifest_signer,
)

class _SyntheticTrustRegistry:
    def __init__(self, record):
        self.record = record

    def get_record(self, key_id):
        if self.record is None or self.record.key_id != key_id:
            return None
        return self.record


def _trust_record(key_id, public_key, *, status="ACTIVE"):
    now = datetime.now(timezone.utc)
    return ManifestTrustRecord(
        key_id=key_id,
        algorithm="Ed25519",
        public_key=public_key,
        status=status,
        not_before=now.replace(year=now.year - 1),
        not_after=now.replace(year=now.year + 1),
    )


def test_provider_self_check_verifies_signature_with_independent_public_key():
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    signer = Ed25519ManifestSigner("synthetic-key", private)
    resolved = resolve_manifest_signer(
        _SyntheticProvider(signer),
        trust_registry=_SyntheticTrustRegistry(_trust_record("synthetic-key", public)),
    )
    assert resolved is signer


def test_provider_self_check_rejects_forged_64_byte_signature():
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    forged = SimpleNamespace(key_id="synthetic-key", sign=lambda _message: b"x" * 64)
    with pytest.raises(ManifestSignerProviderError, match="challenge verification"):
        resolve_manifest_signer(
            _SyntheticProvider(forged),
            trust_registry=_SyntheticTrustRegistry(_trust_record("synthetic-key", public)),
        )


@pytest.mark.parametrize("status", ["REVOKED", "INACTIVE"])
def test_provider_self_check_rejects_non_active_key(status):
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    signer = Ed25519ManifestSigner("synthetic-key", private)
    with pytest.raises(ManifestSignerProviderError, match="trust policy"):
        resolve_manifest_signer(
            _SyntheticProvider(signer),
            trust_registry=_SyntheticTrustRegistry(
                _trust_record("synthetic-key", public, status=status)
            ),
        )


def test_provider_self_check_rejects_unknown_key():
    private = Ed25519PrivateKey.generate()
    signer = Ed25519ManifestSigner("unknown-key", private)
    with pytest.raises(ManifestSignerProviderError, match="not registered"):
        resolve_manifest_signer(
            _SyntheticProvider(signer),
            trust_registry=_SyntheticTrustRegistry(None),
        )


def test_provider_self_check_rejects_untrusted_public_key():
    private = Ed25519PrivateKey.generate()
    wrong_public = Ed25519PrivateKey.generate().public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    signer = Ed25519ManifestSigner("synthetic-key", private)
    with pytest.raises(ManifestSignerProviderError, match="challenge verification"):
        resolve_manifest_signer(
            _SyntheticProvider(signer),
            trust_registry=_SyntheticTrustRegistry(
                _trust_record("synthetic-key", wrong_public)
            ),
        )


def test_provider_discovery_rejects_multiple_entry_points(monkeypatch):
    import ai_kiwoom_gateway.capture.manifest_signing as signing

    class FakeEntryPoint:
        group = "ai_kiwoom_gateway.writer_manifest_signer_provider"
        name = "synthetic"
        value = "synthetic_provider:create_provider"
        dist = SimpleNamespace(
            metadata={"Name": "synthetic-provider"},
            version="1.0.0",
        )
        load_calls = 0

        def load(self):
            self.load_calls += 1
            return lambda: _SyntheticProvider(object())

    first = FakeEntryPoint()
    second = FakeEntryPoint()
    monkeypatch.setattr(signing, "entry_points", lambda **_kwargs: [first, second])
    policy, context, receipt_source, receipt_trust, installation_state = _synthetic_provider_provenance()
    with pytest.raises(ManifestSignerProviderError, match="exactly one"):
        load_manifest_signer_provider(
            policy=policy, installation_context=context, receipt_source=receipt_source,
            receipt_trust=receipt_trust, installation_state=installation_state
        )
    assert first.load_calls == 0
    assert second.load_calls == 0

def test_provider_discovery_rejects_non_callable_factory(monkeypatch):
    import ai_kiwoom_gateway.capture.manifest_signing as signing

    class FakeEntryPoint:
        group = "ai_kiwoom_gateway.writer_manifest_signer_provider"
        name = "synthetic"
        value = "synthetic_provider:create_provider"
        dist = SimpleNamespace(
            metadata={"Name": "synthetic-provider"},
            version="1.0.0",
        )
        load_calls = 0

        def load(self):
            self.load_calls += 1
            return object()

    entry_point = FakeEntryPoint()
    monkeypatch.setattr(signing, "entry_points", lambda **_kwargs: [entry_point])
    policy, context, receipt_source, receipt_trust, installation_state = _synthetic_provider_provenance()
    with pytest.raises(ManifestSignerProviderError, match="could not be created"):
        load_manifest_signer_provider(
            policy=policy, installation_context=context, receipt_source=receipt_source,
            receipt_trust=receipt_trust, installation_state=installation_state
        )
    assert entry_point.load_calls == 1



def test_writer_main_receipt_v2_requires_explicit_loader_without_v1_fallback(tmp_path, monkeypatch):
    cli = _writer_cli()
    args = _args(tmp_path)
    args.provider_receipt_version = 2
    monkeypatch.setattr(cli, "parse_args", lambda: args)
    monkeypatch.setattr(
        cli.asyncio,
        "run",
        lambda *_args, **_kwargs: pytest.fail("Writer runtime must not start without Receipt v2 loader"),
    )
    with pytest.raises(SystemExit, match="v1 fallback is forbidden"):
        cli.main(manifest_trust_registry=_SyntheticTrustRegistry(None))
    assert not Path(args.db).exists()
    assert not Path(args.manifest).exists()


def test_writer_main_receipt_v2_uses_injected_verified_loader_before_runtime(tmp_path, monkeypatch):
    cli = _writer_cli()
    args = _args(tmp_path)
    args.provider_receipt_version = 2
    monkeypatch.setattr(cli, "parse_args", lambda: args)

    provider = _SyntheticProvider(object())
    calls = []

    def provider_loader():
        calls.append("verified-v2-provider")
        return provider

    async def fake_run(
        received_args,
        *,
        manifest_signer_provider=None,
        manifest_trust_registry=None,
    ):
        calls.append(("runtime", received_args, manifest_signer_provider, manifest_trust_registry))
        return 0

    monkeypatch.setattr(cli, "run", fake_run)
    result = cli.main(
        manifest_trust_registry=_SyntheticTrustRegistry(None),
        provider_loader=provider_loader,
    )
    assert result == 0
    assert calls[0] == "verified-v2-provider"
    assert calls[1][0] == "runtime"
    assert calls[1][2] is provider


def test_writer_main_receipt_v2_calls_explicit_composition_before_runtime(tmp_path, monkeypatch):
    cli = _writer_cli()
    args = _args(tmp_path)
    args.provider_receipt_version = 2
    monkeypatch.setattr(cli, "parse_args", lambda: args)

    provider = _SyntheticProvider(object())
    calls = []
    context = {
        "provider_policy": object(),
        "installation_id": "install-1",
        "target_id": "target-1",
        "install_root": str(tmp_path),
        "deployment_id": "deployment-1",
        "environment_id": "test",
        "expected_target": {
            "python_implementation": "CPython", "python_version": "3.12.10",
            "abi": "cp312", "platform": "win_amd64",
        },
        "expected_install_root_id": "root-1",
        "expected_inventory_target": {
            "python_implementation": "CPython", "python_version": "3.12.10",
            "abi": "cp312", "platform": "win_amd64", "os_build": "test",
            "filesystem_identity": "synthetic-volume",
        },
        "trust_root_id": "root-1",
        "filesystem_root_binding": object(),
    }

    class Composition:
        def load_manifest_signer_provider_v2(self, **kwargs):
            calls.append(("composition-v2", kwargs))
            return provider

    async def fake_run(received_args, *, manifest_signer_provider=None,
                       manifest_trust_registry=None):
        calls.append(("runtime", received_args, manifest_signer_provider))
        return 0

    monkeypatch.setattr(cli, "run", fake_run)
    result = cli.main(
        manifest_trust_registry=_SyntheticTrustRegistry(None),
        writer_v2_composition=Composition(),
        writer_v2_context=context,
    )
    assert result == 0
    assert calls[0] == ("composition-v2", context)
    assert calls[1][0] == "runtime"
    assert calls[1][2] is provider


def test_writer_main_receipt_v2_rejects_incomplete_composition_context_before_runtime(
    tmp_path, monkeypatch
):
    cli = _writer_cli()
    args = _args(tmp_path)
    args.provider_receipt_version = 2
    monkeypatch.setattr(cli, "parse_args", lambda: args)
    composition = SimpleNamespace(
        load_manifest_signer_provider_v2=lambda **_kwargs: pytest.fail(
            "incomplete context must fail before composition"
        )
    )
    with pytest.raises(SystemExit, match="context is incomplete"):
        cli.main(
            manifest_trust_registry=_SyntheticTrustRegistry(None),
            writer_v2_composition=composition,
            writer_v2_context={"installation_id": "install-1"},
        )
    assert not Path(args.db).exists()
    assert not Path(args.manifest).exists()


def test_receipt_v2_preload_guard_runs_after_metadata_check_and_before_entry_point_load(monkeypatch):
    import ai_kiwoom_gateway.capture.manifest_signing as signing

    policy, _context, _receipt_source, _receipt_trust, _installation_state = (
        _synthetic_provider_provenance()
    )
    events = []

    class FakeEntryPoint:
        group = policy.entry_point_group
        name = policy.entry_point_name
        value = policy.entry_point_value
        dist = SimpleNamespace(
            metadata={"Name": policy.distribution_name},
            version=policy.distribution_version,
        )

        def load(self):
            events.append("entry-point-load")
            return lambda: _SyntheticProvider(object())

    monkeypatch.setattr(signing, "entry_points", lambda **_kwargs: [FakeEntryPoint()])
    result = signing.load_manifest_signer_provider(
        policy=policy,
        receipt_version=2,
        receipt_v2_verifier=lambda: events.append("receipt-verification"),
        receipt_v2_preload_guard=lambda: events.append("filesystem-preload-guard"),
    )
    assert isinstance(result, _SyntheticProvider)
    assert events == [
        "receipt-verification",
        "filesystem-preload-guard",
        "entry-point-load",
    ]
