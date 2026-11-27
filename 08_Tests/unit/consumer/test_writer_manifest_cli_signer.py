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
            ManifestSignerProviderError("exactly one protected Writer manifest signer provider must be installed")
        ),
    )
    monkeypatch.setattr(cli.asyncio, "run", lambda *_args, **_kwargs: pytest.fail("run must not start"))
    trust_registry = _SyntheticTrustRegistry(None)
    with pytest.raises(SystemExit, match="exactly one protected Writer"):
        cli.main(manifest_trust_registry=trust_registry)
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


def test_main_injects_synthetic_provider_and_poller_accepts_signed_manifest(tmp_path, monkeypatch, capsys):
    cli = _writer_cli()
    private_key = Ed25519PrivateKey.generate()
    public_bytes = private_key.public_key().public_bytes(
        serialization.Encoding.Raw,
        serialization.PublicFormat.Raw,
    )
    provider = _SyntheticProvider(Ed25519ManifestSigner("synthetic-key", private_key))
    args = _args(tmp_path)
    monkeypatch.setattr(cli, "parse_args", lambda: args)
    monkeypatch.setattr(cli, "create_secret_provider", lambda _selector: object())
    monkeypatch.setattr(cli, "HttpxRestTransport", _SyntheticTransport)
    monkeypatch.setattr(cli, "KiwoomTokenIssuer", lambda **_kwargs: object())
    monkeypatch.setattr(cli, "TokenManager", lambda *_args, **_kwargs: object())
    monkeypatch.setattr(cli, "StoreSequenceAllocator", lambda *_args, **_kwargs: object())
    monkeypatch.setattr(cli, "StorageWriter", lambda *_args, **_kwargs: _SyntheticWriter())
    monkeypatch.setattr(cli, "BaseRestCollector", lambda **_kwargs: _SyntheticCollector())
    monkeypatch.setattr(cli.platform, "node", lambda: "synthetic-host")

    trust_registry = _SyntheticTrustRegistry(
        _trust_record("synthetic-key", public_bytes)
    )
    assert cli.main(
        manifest_signer_provider_factory=lambda: provider,
        manifest_trust_registry=trust_registry,
    ) == 0
    capsys.readouterr()
    assert provider.calls == 1

    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    expected_identity = verify_writer_manifest(
        manifest,
        pinned_public_keys={"synthetic-key": public_bytes},
    )
    assert expected_identity["database_path"] == str(Path(args.db).resolve())

    poller = SQLiteMarketCapturePoller(
        MarketCaptureConsumerIngestor(ConsumerRuntime()),
        database_path=args.db,
        max_age_seconds=30,
        start_after_sequence=0,
        poll_interval_seconds=0.2,
        expected_database_identity=expected_identity,
    )
    assert poller.diagnostics()["database_identity_handshake_status"] == "MATCH"
    assert poller._read_batch() == []


def _synthetic_provider_provenance():
    from ai_kiwoom_gateway.capture.provider_provenance import (
        ProviderArtifactAttestation,
        ProviderArtifactPolicy,
    )

    policy = ProviderArtifactPolicy(
        distribution_name="synthetic-provider",
        distribution_version="1.0.0",
        entry_point_group="ai_kiwoom_gateway.writer_manifest_signer_provider",
        entry_point_name="synthetic",
        entry_point_value="synthetic_provider:create_provider",
    )
    attestation = ProviderArtifactAttestation(
        distribution_name="synthetic-provider",
        distribution_version="1.0.0",
        entry_point_group=policy.entry_point_group,
        entry_point_name=policy.entry_point_name,
        entry_point_value=policy.entry_point_value,
        artifact_sha256="a" * 64,
        source_id="synthetic-source",
        installation_id="synthetic-installation",
        policy_revision=1,
    )
    class Verifier:
        def verify(self, _attestation, _policy):
            return True
    return policy, attestation, Verifier()


def test_provider_discovery_requires_exactly_one_entry_point(monkeypatch):
    import ai_kiwoom_gateway.capture.manifest_signing as signing

    monkeypatch.setattr(signing, "entry_points", lambda **_kwargs: [])
    policy, attestation, verifier = _synthetic_provider_provenance()
    with pytest.raises(ManifestSignerProviderError, match="exactly one"):
        load_manifest_signer_provider(
            policy=policy, attestation=attestation, verifier=verifier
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
        def load(self):
            return lambda: _SyntheticProvider(object())

    monkeypatch.setattr(signing, "entry_points", lambda **_kwargs: [FakeEntryPoint(), FakeEntryPoint()])
    with pytest.raises(ManifestSignerProviderError, match="exactly one"):
        load_manifest_signer_provider()


def test_provider_discovery_rejects_non_callable_factory(monkeypatch):
    import ai_kiwoom_gateway.capture.manifest_signing as signing

    class FakeEntryPoint:
        def load(self):
            return object()

    monkeypatch.setattr(signing, "entry_points", lambda **_kwargs: [FakeEntryPoint()])
    with pytest.raises(ManifestSignerProviderError, match="could not be created"):
        load_manifest_signer_provider()



@pytest.mark.parametrize("explicit", ["both", "db_only", "manifest_only", "neither"])
def test_writer_path_selection_isolated_under_temp_working_directory(tmp_path, monkeypatch, explicit):
    cli = _writer_cli()
    monkeypatch.chdir(tmp_path)
    args = _args(tmp_path)
    if explicit == "db_only":
        args.manifest = None
    elif explicit == "manifest_only":
        args.db = None
    elif explicit == "neither":
        args.db = None
        args.manifest = None

    captured = {}
    class FakeTransport:
        async def aclose(self): pass
    class FakeStore:
        connection = object()
        def main_database_identity(self):
            return {
                "database_path": str((tmp_path / "synthetic.sqlite3").resolve()),
                "database_name": "main",
                "identity_method": "WINDOWS_SQLITE_OPEN_HANDLE_VOLUME_SERIAL_FILE_INDEX",
                "volume_serial": "00000001",
                "file_index": "0000000000000001",
                "identity_key": "00000001:0000000000000001",
            }
        def initialize_schema(self, *_args): pass
        def create_session(self, **_kwargs): pass
        def finish_session(self, **_kwargs): pass
        def close(self): pass
    class FakeWriter:
        async def start(self): pass
        async def stop(self): pass
    class FakeCollector:
        async def collect(self, request):
            return SimpleNamespace(status="PERSISTED", capture_id="synthetic-"+request.source_endpoint, store_sequence=1)
    class FakeSigner:
        key_id = "synthetic-key"
        def sign(self, payload): return b"s" * 64

    def fake_open(path):
        captured["db"] = Path(path)
        return FakeStore()
    class FakePath(type(Path())):
        pass
    original_write_text = Path.write_text
    def record_write_text(path, data, *args, **kwargs):
        captured["manifest"] = Path(path)
        return len(data)
    monkeypatch.setattr(cli.SQLiteStore, "open", fake_open)
    monkeypatch.setattr(Path, "write_text", record_write_text)
    monkeypatch.setattr(cli, "create_secret_provider", lambda *_args: object())
    monkeypatch.setattr(cli, "HttpxRestTransport", FakeTransport)
    monkeypatch.setattr(cli, "KiwoomTokenIssuer", lambda **_kwargs: object())
    monkeypatch.setattr(cli, "TokenManager", lambda *_args, **_kwargs: object())
    monkeypatch.setattr(cli, "StoreSequenceAllocator", lambda *_args, **_kwargs: object())
    monkeypatch.setattr(cli, "StorageWriter", lambda *_args, **_kwargs: FakeWriter())
    monkeypatch.setattr(cli, "BaseRestCollector", lambda **_kwargs: FakeCollector())
    monkeypatch.setattr(cli.platform, "node", lambda: "synthetic-host")
    signer = FakeSigner()
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    now = datetime.now(timezone.utc)
    trust = ManifestTrustRecord(
        key_id="synthetic-key",
        algorithm="Ed25519",
        public_key=public,
        status="ACTIVE",
        not_before=now.replace(year=now.year-1),
        not_after=now.replace(year=now.year+1),
    )
    registry = _SyntheticTrustRegistry(trust)
    monkeypatch.setattr(cli, "resolve_manifest_signer", lambda *_args, **_kwargs: signer)

    assert asyncio.run(cli.run(
        args,
        manifest_signer_provider=_SyntheticProvider(signer),
        manifest_trust_registry=registry,
    )) == 0
    assert captured["db"].name in {"synthetic.sqlite3", "raw.sqlite3"}
    assert captured["manifest"].name == "manifest.json"
    if explicit == "both":
        assert captured["db"] == Path(args.db)
        assert captured["manifest"] == Path(args.manifest)
        assert not (tmp_path / "runtime_data").exists()
    elif explicit == "db_only":
        assert captured["db"] == Path(args.db)
        assert captured["manifest"].name == "manifest.json"
        assert captured["manifest"].parent.name.startswith("market_snapshot_production_")
    elif explicit == "manifest_only":
        assert captured["manifest"] == Path(args.manifest)
        assert captured["db"].name == "raw.sqlite3"
    else:
        assert captured["db"].name == "raw.sqlite3"
        assert captured["manifest"].name == "manifest.json"
