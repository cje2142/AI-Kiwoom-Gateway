from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace
from dataclasses import replace
from datetime import datetime, timedelta, timezone

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

import pytest

from ai_kiwoom_gateway.consumer.trust_snapshot import (
    ConsumerManifestTrustRecord,
    ConsumerManifestTrustSnapshot,
    ConsumerTrustContext,
    ConsumerTrustError,
    ConsumerTrustPolicy,
    VerifiedConsumerTrustSnapshot,
)
from ai_kiwoom_gateway.storage.db_path import CANONICAL_DB_RELATIVE_PATH, resolve_repo_relative_db_path
from ai_kiwoom_gateway.storage.sqlite_identity import VerifiedDatabaseIdentity


def _runner():
    root = Path(__file__).resolve().parents[3]
    file = root / "09_Validation" / "tools" / "run_consumer_api.py"
    spec = importlib.util.spec_from_file_location("gateway_n2e_runner_test", file)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _args(**overrides):
    values = {
        "bind": "127.0.0.1",
        "port": 18766,
        "adapter_base_url": "http://127.0.0.1:18765",
        "market_capture_db": None,
        "market_capture_manifest": None,
        "market_capture_manifest_trusted_key": [],
        "market_capture_manifest_revoked_key": [],
        "market_capture_max_age_sec": None,
        "market_capture_start_after_sequence": None,
        "market_capture_poll_sec": 1.0,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def _identity(path: Path) -> VerifiedDatabaseIdentity:
    from ai_kiwoom_gateway.storage.sqlite_identity import _verified_database_identity

    return _verified_database_identity(
        {
            "database_name": "main",
            "database_path": str(path.resolve()),
            "identity_method": "WINDOWS_SQLITE_OPEN_HANDLE_VOLUME_SERIAL_FILE_INDEX",
            "volume_serial": "00000001",
            "file_index": "0000000000000002",
            "identity_key": "00000001:0000000000000002",
        }
    )

def _synthetic_context(writer_public: bytes) -> ConsumerTrustContext:
    now = datetime.now(timezone.utc)
    root_private = Ed25519PrivateKey.generate()
    record = ConsumerManifestTrustRecord(
        key_id="test-key",
        algorithm="Ed25519",
        public_key=writer_public,
        status="ACTIVE",
        not_before=now - timedelta(minutes=1),
        not_after=now + timedelta(hours=1),
        provenance="synthetic-runner-test",
    )
    unsigned = ConsumerManifestTrustSnapshot(
        schema_version=1,
        registry_id="synthetic-runner-registry",
        authority_id="synthetic-runner-authority",
        audience="synthetic-runner-consumer",
        revision=1,
        issued_at=now - timedelta(seconds=1),
        expires_at=now + timedelta(minutes=5),
        records=(record,),
        signature_algorithm="Ed25519",
        signing_key_id="synthetic-runner-root",
        signature=b"\x00" * 64,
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
            return root_public if key_id == "synthetic-runner-root" else None

    class RevisionState:
        def accept_revision(self, registry_id, audience, revision):
            return revision == 1

    return ConsumerTrustContext(
        snapshot_source=Source(),
        trust_root=Root(),
        policy=ConsumerTrustPolicy(
            expected_registry_id="synthetic-runner-registry",
            expected_authority_id="synthetic-runner-authority",
            expected_audience="synthetic-runner-consumer",
            maximum_snapshot_age=timedelta(minutes=10),
        ),
        revision_state=RevisionState(),
    )


def test_market_capture_without_trust_context_fails_before_manifest_poller_and_app(monkeypatch):
    runner = _runner()
    events = []

    def forbidden_manifest_loader(path):
        events.append("manifest_loader")
        raise AssertionError("Manifest must not be read without Context")

    def forbidden_poller(*args, **kwargs):
        events.append("poller")
        raise AssertionError("Poller must not be created without Context")

    def forbidden_app(*args, **kwargs):
        events.append("app")
        raise AssertionError("App composition must not occur after trust failure")

    args = _args(
        market_capture_db=CANONICAL_DB_RELATIVE_PATH,
        market_capture_manifest="synthetic/manifest.json",
        market_capture_max_age_sec=300,
        market_capture_start_after_sequence=0,
    )
    with pytest.raises(SystemExit, match="provider is not configured"):
        runner.build_consumer_runtime(
            args,
            manifest_loader=forbidden_manifest_loader,
            poller_factory=forbidden_poller,
            app_factory=forbidden_app,
        )
    assert events == []


def test_market_capture_invalid_context_type_fails_before_manifest(monkeypatch):
    runner = _runner()
    called = []

    with pytest.raises(SystemExit, match="invalid context"):
        runner.build_consumer_runtime(
            _args(
                market_capture_db=CANONICAL_DB_RELATIVE_PATH,
                market_capture_manifest="synthetic/manifest.json",
                market_capture_max_age_sec=300,
                market_capture_start_after_sequence=0,
            ),
            trust_context_factory=lambda: object(),
            manifest_loader=lambda path: called.append(path),
        )
    assert called == []


def test_snapshot_outage_fails_before_manifest_poller_and_app():
    runner = _runner()
    events = []
    writer_private = Ed25519PrivateKey.generate()
    writer_public = writer_private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    context = _synthetic_context(writer_public)

    class BrokenSource:
        def read_snapshot(self):
            events.append("snapshot")
            raise RuntimeError("snapshot source unavailable")

    writer_private = Ed25519PrivateKey.generate()
    writer_public = writer_private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    context = _synthetic_context(writer_public)
    context.snapshot_source = BrokenSource()

    with pytest.raises(SystemExit, match="snapshot source read failed"):
        runner.build_consumer_runtime(
            _args(
                market_capture_db=CANONICAL_DB_RELATIVE_PATH,
                market_capture_manifest="synthetic/manifest.json",
                market_capture_max_age_sec=300,
                market_capture_start_after_sequence=0,
            ),
            trust_context_factory=lambda: context,
            manifest_loader=lambda path: events.append("manifest"),
            poller_factory=lambda *args, **kwargs: events.append("poller"),
            app_factory=lambda *args, **kwargs: events.append("app"),
        )
    assert events == ["snapshot"]


def test_legacy_pinned_key_arguments_cannot_activate_n2e_market_capture():
    runner = _runner()
    events = []

    with pytest.raises(SystemExit, match="legacy pinned Writer keys cannot authorize"):
        runner.build_consumer_runtime(
            _args(
                market_capture_db=CANONICAL_DB_RELATIVE_PATH,
                market_capture_manifest="synthetic/manifest.json",
                market_capture_manifest_trusted_key=["legacy=synthetic.pub"],
                market_capture_max_age_sec=300,
                market_capture_start_after_sequence=0,
            ),
            trust_context_factory=lambda: events.append("context"),
            manifest_loader=lambda path: events.append("manifest"),
        )
    assert events == []


def test_no_market_capture_preserves_read_only_app_path_without_trust(monkeypatch):
    runner = _runner()
    observed = {}

    class FakeRuntime:
        pass

    class FakeApp:
        class State:
            pass
        def __init__(self):
            self.state = self.State()
            self.startup = None
            self.shutdown = None
        def on_event(self, name):
            def register(fn):
                setattr(self, name, fn)
                return fn
            return register

    class FakeBridge:
        def __init__(self, *args, **kwargs):
            self.stopped = False
        async def run(self):
            return None
        def stop(self):
            self.stopped = True

    fake_app = FakeApp()
    def app_factory(runtime, **kwargs):
        observed["app_context"] = kwargs["trust_context"]
        observed["verified"] = kwargs["verified_consumer_trust"]
        return fake_app

    app, bridge, stock, poller = runner.build_consumer_runtime(
        _args(),
        runtime_factory=FakeRuntime,
        app_factory=app_factory,
    )
    assert app is fake_app
    assert observed == {"app_context": None, "verified": None}
    assert poller is None
    assert app.state.market_capture_poller is None
    assert app.state.market_capture_ingestor is None


def test_success_path_uses_same_context_and_verified_snapshot_and_orders_poller_after_identity(monkeypatch, tmp_path):
    runner = _runner()
    events = []
    db_path = Path(__file__).resolve().parents[3] / CANONICAL_DB_RELATIVE_PATH
    identity = _identity(db_path)
    writer_private = Ed25519PrivateKey.generate()
    writer_public = writer_private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    context = _synthetic_context(writer_public)

    class CountingSource:
        def read_snapshot(self):
            events.append("snapshot")
            return context_snapshot

    context_snapshot = context.snapshot_source.read_snapshot()
    context.snapshot_source = CountingSource()
    snapshot = None
    manifest = {"synthetic": "manifest"}

    class FakeRuntime:
        pass

    class FakeApp:
        class State:
            pass
        def __init__(self):
            self.state = self.State()
        def on_event(self, name):
            def register(fn):
                setattr(self, name, fn)
                return fn
            return register

    class FakeBridge:
        def __init__(self, *args, **kwargs):
            pass
        async def run(self):
            return None
        def stop(self):
            pass

    app = FakeApp()
    app_observed = {}
    def app_factory(runtime, **kwargs):
        app_observed.update(kwargs)
        return app

    monkeypatch.setattr(runner, "OpenApiFuturesConsumerBridge", FakeBridge)
    monkeypatch.setattr(runner, "OpenApiStockConsumerBridge", FakeBridge)

    def manifest_loader(path):
        events.append("manifest_loader")
        assert path == "synthetic/manifest.json"
        return manifest

    def fake_verify(manifest_arg, *, trust_context, verified_consumer_trust, expected_database_path):
        nonlocal snapshot
        events.append("manifest_verify")
        assert manifest_arg is manifest
        assert trust_context is context
        assert Path(expected_database_path) == db_path.resolve()
        snapshot = verified_consumer_trust
        assert isinstance(snapshot, VerifiedConsumerTrustSnapshot)
        return identity

    monkeypatch.setattr(runner, "verify_writer_manifest", fake_verify)

    def fake_poller(*args, **kwargs):
        events.append("poller")
        assert kwargs["expected_database_identity"] is identity
        return object()

    args = _args(
        market_capture_db=CANONICAL_DB_RELATIVE_PATH,
        market_capture_manifest="synthetic/manifest.json",
        market_capture_max_age_sec=300,
        market_capture_start_after_sequence=0,
    )
    built_app, _, _, poller = runner.build_consumer_runtime(
        args,
        trust_context_factory=lambda: context,
        runtime_factory=FakeRuntime,
        app_factory=app_factory,
        poller_factory=fake_poller,
        manifest_loader=manifest_loader,
    )

    assert built_app is app
    assert poller is not None
    assert app_observed["trust_context"] is context
    assert app_observed["verified_consumer_trust"] is snapshot
    assert snapshot.snapshot.revision == 1
    assert events == ["snapshot", "manifest_loader", "manifest_verify", "poller"]


def test_manifest_failure_prevents_poller_and_app(monkeypatch):
    runner = _runner()
    events = []
    writer_private = Ed25519PrivateKey.generate()
    writer_public = writer_private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    context = _synthetic_context(writer_public)

    def fail_verify(*args, **kwargs):
        events.append("verify")
        raise runner.ManifestVerificationError("invalid manifest")

    monkeypatch.setattr(runner, "verify_writer_manifest", fail_verify)
    with pytest.raises(SystemExit, match="failed Consumer trust"):
        runner.build_consumer_runtime(
            _args(
                market_capture_db=CANONICAL_DB_RELATIVE_PATH,
                market_capture_manifest="synthetic/manifest.json",
                market_capture_max_age_sec=300,
                market_capture_start_after_sequence=0,
            ),
            trust_context_factory=lambda: context,
            manifest_loader=lambda path: {},
            app_factory=lambda *args, **kwargs: events.append("app"),
            poller_factory=lambda *args, **kwargs: events.append("poller"),
        )
    assert events == ["verify"]


def test_db_path_mismatch_prevents_revision_cas_poller_and_app(monkeypatch):
    runner = _runner()
    events = []
    writer_private = Ed25519PrivateKey.generate()
    writer_public = writer_private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    context = _synthetic_context(writer_public)
    other_path = Path(__file__).resolve().parents[3] / "synthetic" / "wrong-writer.sqlite3"

    def reject_before_cas(*args, **kwargs):
        events.append(("verify", kwargs.get("expected_database_path")))
        raise runner.ManifestVerificationError(
            "Writer manifest database path does not match expected Consumer database path"
        )

    monkeypatch.setattr(runner, "verify_writer_manifest", reject_before_cas)

    with pytest.raises(SystemExit, match="failed Consumer trust"):
        runner.build_consumer_runtime(
            _args(
                market_capture_db=CANONICAL_DB_RELATIVE_PATH,
                market_capture_manifest="synthetic/manifest.json",
                market_capture_max_age_sec=300,
                market_capture_start_after_sequence=0,
            ),
            trust_context_factory=lambda: context,
            manifest_loader=lambda path: {},
            app_factory=lambda *args, **kwargs: events.append("app"),
            poller_factory=lambda *args, **kwargs: events.append("poller"),
        )
    assert events == [
        ("verify", Path(__file__).resolve().parents[3] / CANONICAL_DB_RELATIVE_PATH)
    ]


def test_main_does_not_call_uvicorn_when_market_capture_context_missing(monkeypatch):
    runner = _runner()
    calls = []

    def fake_uvicorn(*args, **kwargs):
        calls.append((args, kwargs))

    with pytest.raises(SystemExit, match="Trust provider is not configured"):
        runner.main(
            argv=[
                "--market-capture-db", "synthetic/raw.sqlite3",
                "--market-capture-manifest", "synthetic/manifest.json",
                "--market-capture-max-age-sec", "300",
                "--market-capture-start-after-sequence", "0",
            ],
            app_runner=fake_uvicorn,
        )
    assert calls == []


def test_main_invokes_uvicorn_for_non_capture_read_only_mode(monkeypatch):
    runner = _runner()
    calls = []

    class FakeRuntime:
        pass

    class FakeApp:
        class State:
            pass
        def __init__(self):
            self.state = self.State()
        def on_event(self, name):
            def register(fn):
                setattr(self, name, fn)
                return fn
            return register

    app = FakeApp()
    class FakeBridge:
        def __init__(self, *args, **kwargs):
            pass
        async def run(self):
            return None
        def stop(self):
            pass

    monkeypatch.setattr(runner, "OpenApiFuturesConsumerBridge", FakeBridge)
    monkeypatch.setattr(runner, "OpenApiStockConsumerBridge", FakeBridge)
    monkeypatch.setattr(runner, "ConsumerRuntime", FakeRuntime)
    monkeypatch.setattr(runner, "create_app", lambda runtime, **kwargs: app)
    runner.main(
        argv=["--bind", "127.0.0.1", "--port", "18766"],
        app_runner=lambda *args, **kwargs: calls.append((args, kwargs)),
    )
    assert len(calls) == 1
    assert calls[0][1]["host"] == "127.0.0.1"
    assert calls[0][1]["port"] == 18766


def test_db_path_resolver_only_accepts_approved_canonical_path():
    root = Path.cwd() / "synthetic" / "repository"
    assert resolve_repo_relative_db_path(root, CANONICAL_DB_RELATIVE_PATH) == (
        Path(root) / CANONICAL_DB_RELATIVE_PATH
    )
