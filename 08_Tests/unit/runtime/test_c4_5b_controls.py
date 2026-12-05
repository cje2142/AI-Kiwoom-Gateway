from __future__ import annotations

import base64
from datetime import datetime, timezone

import pytest

from ai_kiwoom_gateway.runtime.c4_5b_approval_auth import (
    ApprovalAuthenticationError, TrustedOperator,
    authenticate_signed_approval, canonical_approval_payload,
)
from ai_kiwoom_gateway.runtime.c4_5b_run_claim import (
    RunClaimError, claim_single_run,
)
from ai_kiwoom_gateway.runtime.c4_5b_fake_graph import (
    FakeGraphError, verify_fake_dependency_graph,
)


NOW = datetime(2026, 12, 4, 8, 0, tzinfo=timezone.utc)
REPO = "cje2142/AI-Kiwoom-Gateway"
COMMIT = "a" * 40
MANIFEST = "b" * 64


def _signing_material():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives import serialization
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return key, public


def _payload():
    return {
        "schema": "C4-5B-SIGNED-APPROVAL-1",
        "operator_id": "operator-test-01",
        "manifest_sha256": MANIFEST,
        "repository": REPO,
        "commit_sha": COMMIT,
        "run_id": "c45b-run-test-001",
        "approval_id": "c45b-approval-test-001",
        "approved_action": "ONE_LOCAL_SYNTHETIC_TEST_RUN",
        "max_runs": 1,
        "approved_at_utc": "2026-12-04T07:00:00Z",
        "expires_at_utc": "2026-12-04T09:00:00Z",
    }


def test_ed25519_approval_binds_operator_manifest_commit_and_run():
    key, public = _signing_material()
    payload = _payload()
    signature = base64.urlsafe_b64encode(
        key.sign(canonical_approval_payload(payload))
    ).decode().rstrip("=")
    result = authenticate_signed_approval(
        approval_payload=payload, signature_b64url=signature,
        operator_id="operator-test-01",
        trusted_operators={"operator-test-01": TrustedOperator(
            "operator-test-01", public, frozenset({"ONE_LOCAL_SYNTHETIC_TEST_RUN"})
        )},
        expected_manifest_sha256=MANIFEST, expected_repository=REPO,
        expected_commit_sha=COMMIT, expected_run_id=payload["run_id"],
        expected_approval_id=payload["approval_id"], validation_time_utc=NOW,
    )
    assert result.authenticated is True
    assert result.operator_id == "operator-test-01"


def test_ed25519_rejects_unknown_actor_wrong_digest_and_bad_signature():
    key, public = _signing_material()
    payload = _payload()
    signature = base64.urlsafe_b64encode(
        key.sign(canonical_approval_payload(payload))
    ).decode().rstrip("=")
    common = dict(
        approval_payload=payload, signature_b64url=signature,
        operator_id="operator-test-01",
        trusted_operators={"operator-test-01": TrustedOperator(
            "operator-test-01", public, frozenset({"ONE_LOCAL_SYNTHETIC_TEST_RUN"})
        )},
        expected_manifest_sha256=MANIFEST, expected_repository=REPO,
        expected_commit_sha=COMMIT, expected_run_id=payload["run_id"],
        expected_approval_id=payload["approval_id"], validation_time_utc=NOW,
    )
    with pytest.raises(ApprovalAuthenticationError, match="APPROVER_NOT_TRUSTED"):
        authenticate_signed_approval(**{**common, "operator_id": "untrusted"})
    with pytest.raises(ApprovalAuthenticationError, match="APPROVAL_BINDING_MISMATCH"):
        authenticate_signed_approval(**{**common, "expected_manifest_sha256": "c" * 64})
    with pytest.raises(ApprovalAuthenticationError, match="APPROVAL_SIGNATURE_INVALID"):
        authenticate_signed_approval(**{**common, "signature_b64url": base64.urlsafe_b64encode(b"\\x00" * 64).decode().rstrip("=")})


def _manifest_files(tmp_path):
    # Reuse the exact C4-5A fixture contract; this validator call is read-only.
    from ai_kiwoom_gateway.runtime.c4_5a_manifest_validator import (
        APPROVAL_SCHEMA, MANIFEST_SCHEMA, canonical_json_bytes,
    )
    import hashlib, json, os, platform, sys
    from pathlib import Path

    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    parent = tmp_path / "runs"
    parent.mkdir()
    input_dir = tmp_path / "input"
    input_dir.mkdir()

    def write_identity(name: str, data: bytes):
        path = repo_root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return name, hashlib.sha256(data).hexdigest()

    harness_path, harness_hash = write_identity("tests/harness.py", b"test harness")
    schema_path, schema_hash = write_identity("schema/storage.sql", b"CREATE TABLE t(x);")
    config_path, config_hash = write_identity("config/synthetic.json", b'{"mode":"SYNTHETIC_ONLY"}')
    manifest = {
        "schema": MANIFEST_SCHEMA,
        "run_id": "c45b-test-run-0001",
        "repository": REPO,
        "commit_sha": COMMIT,
        "harness_path": harness_path,
        "harness_sha256": harness_hash,
        "python_executable": str(Path(sys.executable).absolute()),
        "python_version": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "python_architecture": "64" if sys.maxsize > 2**32 else "32",
        "test_root_parent": str(parent.absolute()),
        "session_id": "c45b-session-0001",
        "host_instance_id": "c45b-host-0001",
        "sqlite_relative_path": "storage/raw.sqlite3",
        "realtime_root_relative_path": "segments",
        "schema_path": schema_path,
        "schema_sha256": schema_hash,
        "config_path": config_path,
        "config_sha256": config_hash,
        "mode": "SYNTHETIC_ONLY",
        "transport_profile": "FAKE_ONLY",
        "transport_classes": ["FakeRestTransport", "FakeRealtimeTransport"],
        "safety": {
            "production_path_allowed": False, "network_start_allowed": False,
            "oauth_allowed": False, "credential_lookup_allowed": False,
            "live_subscription_allowed": False, "adapter_consumer_access_allowed": False,
            "production_db_allowed": False, "execution_enabled": False,
            "orders_authorized": False, "auto_recovery_allowed": False,
            "retention_apply_allowed": False, "ops_integration_allowed": False,
        },
        "limits": {
            "queue_maxsize": 8, "sequence_range_size": 8,
            "realtime_max_events": 10, "max_rest_requests": 2,
            "max_realtime_frames": 1,
        },
        "disk_free_floor_bytes": 1024 * 1024 * 1024,
        "expected_files": ["storage/raw.sqlite3", "segments"],
        "timeouts": {"startup_sec": 10, "operation_sec": 10, "shutdown_sec": 10},
        "approval_id": "approval-0001",
        "evidence_relative_path": "evidence",
        "non_interference_statement": "NO_LIVE_PROCESSES_NETWORK_CREDENTIALS_PRODUCTION_DB_OR_ORDERS",
    }
    digest = hashlib.sha256(canonical_json_bytes(manifest)).hexdigest()
    approval = {
        "schema": APPROVAL_SCHEMA,
        "approval_id": manifest["approval_id"],
        "manifest_sha256": digest, "repository": REPO, "commit_sha": COMMIT,
        "run_id": manifest["run_id"],
        "approved_action": "ONE_LOCAL_SYNTHETIC_TEST_RUN", "max_runs": 1,
        "approved_by": "legacy-attribution-only",
        "approved_at_utc": "2026-12-04T00:00:00Z",
        "expires_at_utc": "2026-12-04T01:00:00Z",
    }
    signed_approval = {
        "schema": "C4-5B-SIGNED-APPROVAL-1",
        "operator_id": "operator-01",
        "manifest_sha256": digest, "repository": REPO, "commit_sha": COMMIT,
        "run_id": manifest["run_id"], "approval_id": manifest["approval_id"],
        "approved_action": "ONE_LOCAL_SYNTHETIC_TEST_RUN", "max_runs": 1,
        "approved_at_utc": "2026-12-04T00:00:00Z",
        "expires_at_utc": "2026-12-04T01:00:00Z",
    }
    manifest_path = input_dir / "manifest.json"
    approval_path = input_dir / "approval.json"
    signed_approval_path = input_dir / "signed-approval.json"
    manifest_path.write_bytes(canonical_json_bytes(manifest))
    approval_path.write_bytes(canonical_json_bytes(approval))
    signed_approval_path.write_bytes(canonical_json_bytes(signed_approval))
    return repo_root, parent, manifest_path, approval_path, signed_approval_path, digest, manifest


def _authenticated_claim_fixture(tmp_path):
    repo_root, parent, manifest_path, approval_path, signed_approval_path, digest, manifest = _manifest_files(tmp_path)
    payload = {
        "schema": "C4-5B-SIGNED-APPROVAL-1",
        "operator_id": "operator-01",
        "manifest_sha256": digest,
        "repository": REPO,
        "commit_sha": COMMIT,
        "run_id": manifest["run_id"],
        "approval_id": manifest["approval_id"],
        "approved_action": "ONE_LOCAL_SYNTHETIC_TEST_RUN",
        "max_runs": 1,
        "approved_at_utc": "2026-12-04T00:00:00Z",
        "expires_at_utc": "2026-12-04T01:00:00Z",
    }
    key, public = _signing_material()
    signature = base64.urlsafe_b64encode(
        key.sign(canonical_approval_payload(payload))
    ).decode().rstrip("=")
    approval = authenticate_signed_approval(
        approval_payload=payload, signature_b64url=signature,
        operator_id="operator-01",
        trusted_operators={"operator-01": TrustedOperator(
            "operator-01", public, frozenset({"ONE_LOCAL_SYNTHETIC_TEST_RUN"})
        )},
        expected_manifest_sha256=digest, expected_repository=REPO,
        expected_commit_sha=COMMIT, expected_run_id=manifest["run_id"],
        expected_approval_id=manifest["approval_id"],
        validation_time_utc=datetime(2026, 12, 4, 0, 30, tzinfo=timezone.utc),
    )
    signed_approval_path.write_bytes(canonical_approval_payload(payload))
    return approval, repo_root, parent, manifest_path, approval_path, signed_approval_path, key, public, digest, manifest

def test_claim_revalidates_c4_5a_and_blocks_replay(tmp_path):
    approval, repo_root, parent, manifest_path, approval_path, signed_approval_path, key, public, digest, manifest = _authenticated_claim_fixture(tmp_path)
    payload = json.loads(signed_approval_path.read_text(encoding="utf-8"))
    signature = base64.urlsafe_b64encode(key.sign(canonical_approval_payload(payload))).decode().rstrip("=")
    args = dict(
        approved=approval, approved_parent=parent, code_sha=COMMIT,
        manifest_path=manifest_path, approval_path=approval_path,
        signed_approval_path=signed_approval_path, signature_b64url=signature,
        trusted_operators={"operator-01": TrustedOperator(
            "operator-01", public, frozenset({"ONE_LOCAL_SYNTHETIC_TEST_RUN"})
        )},
        repository_root=repo_root, expected_repository=REPO,
        expected_manifest_sha256=digest, expected_run_id=manifest["run_id"],
    )
    first = claim_single_run(**args)
    assert first.claim_path.exists()
    with pytest.raises(RunClaimError, match="ALREADY_CONSUMED"):
        claim_single_run(**args)

def test_claim_rejects_parent_not_bound_to_manifest(tmp_path):
    approval, repo_root, parent, manifest_path, approval_path, signed_path, key, public, digest, manifest = _authenticated_claim_fixture(tmp_path)
    unrelated_parent = tmp_path / "unrelated-runs"
    unrelated_parent.mkdir()
    payload = json.loads(signed_path.read_text(encoding="utf-8"))
    signature = base64.urlsafe_b64encode(
        key.sign(canonical_approval_payload(payload))
    ).decode().rstrip("=")
    with pytest.raises(RunClaimError, match="CLAIM_PARENT_MANIFEST_BINDING_MISMATCH"):
        claim_single_run(
            approved=approval, approved_parent=unrelated_parent, code_sha=COMMIT,
            manifest_path=manifest_path, approval_path=approval_path,
            signed_approval_path=signed_path, signature_b64url=signature,
            trusted_operators={"operator-01": TrustedOperator(
                "operator-01", public, frozenset({"ONE_LOCAL_SYNTHETIC_TEST_RUN"})
            )},
            repository_root=repo_root, expected_repository=REPO,
            expected_manifest_sha256=digest, expected_run_id=manifest["run_id"],
        )



def test_claim_rejects_unauthenticated_actor_and_changed_manifest(tmp_path):
    from dataclasses import replace
    approval, repo_root, parent, manifest_path, approval_path, signed_approval_path, key, public, digest, manifest = _authenticated_claim_fixture(tmp_path)
    forged = replace(approval, authenticated=False, _authentication_seal=b"")
    args = dict(
        approved=forged,
        approved_parent=parent, code_sha=COMMIT,
        manifest_path=manifest_path, approval_path=approval_path,
        signed_approval_path=signed_approval_path,
        signature_b64url="invalid",
        trusted_operators={"operator-01": TrustedOperator(
            "operator-01", public, frozenset({"ONE_LOCAL_SYNTHETIC_TEST_RUN"})
        )},
        repository_root=repo_root, expected_repository=REPO,
        expected_manifest_sha256=digest, expected_run_id=manifest["run_id"],
    )
    with pytest.raises(RunClaimError, match="NOT_AUTHENTICATED"):
        claim_single_run(**args)
    args["approved"] = approval
    args["expected_manifest_sha256"] = "d" * 64
    with pytest.raises(RunClaimError, match="DIGEST_BINDING_MISMATCH"):
        claim_single_run(**args)


def test_claim_rejects_tampered_signed_approval_file(tmp_path):
    approval, repo_root, parent, manifest_path, approval_path, signed_path, key, public, digest, manifest = _authenticated_claim_fixture(tmp_path)
    payload = json.loads(signed_path.read_text(encoding="utf-8"))
    signature = base64.urlsafe_b64encode(key.sign(canonical_approval_payload(payload))).decode().rstrip("=")
    payload["operator_id"] = "other-operator"
    signed_path.write_bytes(canonical_approval_payload(payload))
    with pytest.raises(RunClaimError, match="SIGNED_APPROVAL_AUTHENTICATION_FAILED"):
        claim_single_run(
            approved=approval, approved_parent=parent, code_sha=COMMIT,
            manifest_path=manifest_path, approval_path=approval_path,
            signed_approval_path=signed_path, signature_b64url=signature,
            trusted_operators={"operator-01": TrustedOperator(
                "operator-01", public, frozenset({"ONE_LOCAL_SYNTHETIC_TEST_RUN"})
            )},
            repository_root=repo_root, expected_repository=REPO,
            expected_manifest_sha256=digest, expected_run_id=manifest["run_id"],
        )

def test_fake_graph_inspector_rejects_unknown_composition():
    with pytest.raises(FakeGraphError, match="COMPOSITION_TYPE_UNSUPPORTED"):
        verify_fake_dependency_graph(object())



def test_fake_graph_verifies_concrete_synthetic_rest_graph():
    from ai_kiwoom_gateway.auth.token_manager import TokenManager
    from ai_kiwoom_gateway.collectors.rest.base import BaseRestCollector
    from ai_kiwoom_gateway.runtime.c4_5b_test_fakes import FakeTokenIssuer
    from ai_kiwoom_gateway.runtime.storage_ingestion import StorageIngestionConfig
    from ai_kiwoom_gateway.runtime.synthetic_application import (
        RestCollectorSpec, build_synthetic_application,
    )
    from ai_kiwoom_gateway.transport.fake_transport import FakeRestTransport
    from ai_kiwoom_gateway.storage.writer import StorageWriter

    rest_transport = FakeRestTransport()
    issuer_transport = FakeRestTransport()
    issuer = FakeTokenIssuer(transport=issuer_transport)
    manager = TokenManager(issuer)
    collector = BaseRestCollector(
        base_url="https://fake.invalid",
        collector_id="c4-5b-rest",
        session_id="c4-5b-session",
        timeout_sec=1.0,
        token_manager=manager,
        transport=rest_transport,
        storage_writer=object(),
    )
    # The config is inert. Composition constructs wiring objects only.
    cfg = StorageIngestionConfig(
        database_path="unused.sqlite3", schema_path="schema.sql",
        realtime_root="unused-segments", session_id="c4-5b-session",
        gateway_version="test", config_hash="0"*64,
        host_instance_id="c4-5b-host",
    )
    composition = build_synthetic_application(
        cfg,
        rest_specs=(RestCollectorSpec(
            collector=collector, schedule_id="c4-5b-schedule",
            request_factory=lambda: object(), interval_sec=60.0,
        ),),
    )
    evidence = verify_fake_dependency_graph(composition)
    assert evidence.verified is True
    assert evidence.fake_rest_count == 1
    assert evidence.fake_issuer_count == 1
    assert evidence.fake_realtime_count == 0
    assert evidence.graph_sha256


def test_fake_graph_rejects_live_kiwoom_issuer_and_httpx_transport():
    from ai_kiwoom_gateway.auth.kiwoom_issuer import KiwoomTokenIssuer
    from ai_kiwoom_gateway.auth.token_manager import TokenManager
    from ai_kiwoom_gateway.collectors.rest.base import BaseRestCollector
    from ai_kiwoom_gateway.runtime.synthetic_application import (
        ApplicationComposition,
    )
    from ai_kiwoom_gateway.transport.fake_transport import FakeRestTransport
    from ai_kiwoom_gateway.transport.httpx_transport import HttpxRestTransport

    live_issuer = KiwoomTokenIssuer(
        base_url="https://example.invalid", token_path="/oauth",
        transport=FakeRestTransport(), secrets=object(), timeout_sec=1.0,
    )
    collector = BaseRestCollector(
        base_url="https://example.invalid", collector_id="live",
        session_id="session", timeout_sec=1.0,
        token_manager=TokenManager(live_issuer),
        transport=FakeRestTransport(), storage_writer=object(),
    )
    composition = ApplicationComposition(
        runtime=object(), host=object(), rest_scheduler=None,
        rest_collectors=(collector,), realtime_runners=(),
    )
    with pytest.raises(FakeGraphError, match="LIVE_TOKEN_ISSUER_FORBIDDEN"):
        verify_fake_dependency_graph(composition)

    # A real HTTP transport is rejected by concrete type before any request.
    http = HttpxRestTransport()
    try:
        collector2 = BaseRestCollector(
            base_url="https://example.invalid", collector_id="http",
            session_id="session", timeout_sec=1.0,
            token_manager=TokenManager(object()), transport=http,
            storage_writer=object(),
        )
        composition2 = ApplicationComposition(
            runtime=object(), host=object(), rest_scheduler=None,
            rest_collectors=(collector2,), realtime_runners=(),
        )
        with pytest.raises(FakeGraphError, match="REST_TRANSPORT_NOT_FAKE"):
            verify_fake_dependency_graph(composition2)
    finally:
        import asyncio
        asyncio.run(http.aclose())

def test_fake_graph_verifies_realtime_fake_transport_and_provider():
    from ai_kiwoom_gateway.collectors.realtime.base import BaseRealtimeCollector
    from ai_kiwoom_gateway.collectors.realtime.models import RealtimeSubscription
    from ai_kiwoom_gateway.collectors.realtime.runner import RealtimeSubscriptionRunner
    from ai_kiwoom_gateway.runtime.synthetic_application import (
        RealtimeRunnerSpec, build_synthetic_application,
    )
    from ai_kiwoom_gateway.runtime.storage_ingestion import StorageIngestionConfig
    from ai_kiwoom_gateway.runtime.c4_5b_test_fakes import fake_token_provider
    from ai_kiwoom_gateway.transport.fake_realtime import FakeRealtimeTransport

    transport = FakeRealtimeTransport()
    collector = BaseRealtimeCollector(
        collector_id="c4-5b-rt-collector", session_id="c4-5b-session",
        storage_submitter=lambda _capture: None,
    )
    runner = RealtimeSubscriptionRunner(
        transport=transport, collector=collector,
        token_provider=fake_token_provider(),
    )
    cfg = StorageIngestionConfig(
        database_path="unused.sqlite3", schema_path="schema.sql",
        realtime_root="unused-segments", session_id="c4-5b-session",
        gateway_version="test", config_hash="0"*64,
        host_instance_id="c4-5b-host",
    )
    composition = build_synthetic_application(
        cfg,
        realtime_specs=(RealtimeRunnerSpec(
            name="c4-5b-realtime", runner=runner,
            subscription=RealtimeSubscription(
                subscription_id="c4-5b-sub", symbols=("005930",),
                source_endpoints=("0B",),
            ),
            max_frames=1,
        ),),
    )
    evidence = verify_fake_dependency_graph(composition)
    assert evidence.verified is True
    assert evidence.fake_realtime_count == 1
    assert evidence.fake_rest_count == 0


def test_fake_graph_rejects_realtime_non_fake_token_provider():
    from ai_kiwoom_gateway.collectors.realtime.base import BaseRealtimeCollector
    from ai_kiwoom_gateway.collectors.realtime.models import RealtimeSubscription
    from ai_kiwoom_gateway.collectors.realtime.runner import RealtimeSubscriptionRunner
    from ai_kiwoom_gateway.runtime.synthetic_application import (
        RealtimeRunnerSpec, build_synthetic_application,
    )
    from ai_kiwoom_gateway.runtime.storage_ingestion import StorageIngestionConfig
    from ai_kiwoom_gateway.transport.fake_realtime import FakeRealtimeTransport

    collector = BaseRealtimeCollector(
        collector_id="c4-5b-rt-collector", session_id="c4-5b-session",
        storage_submitter=lambda _capture: None,
    )
    async def arbitrary_provider() -> str:
        return "not-an-approved-fake-provider"
    runner = RealtimeSubscriptionRunner(
        transport=FakeRealtimeTransport(), collector=collector,
        token_provider=arbitrary_provider,
    )
    cfg = StorageIngestionConfig(
        database_path="unused.sqlite3", schema_path="schema.sql",
        realtime_root="unused-segments", session_id="c4-5b-session",
        gateway_version="test", config_hash="0"*64,
        host_instance_id="c4-5b-host",
    )
    composition = build_synthetic_application(
        cfg,
        realtime_specs=(RealtimeRunnerSpec(
            name="c4-5b-realtime", runner=runner,
            subscription=RealtimeSubscription(
                subscription_id="c4-5b-sub", symbols=("005930",),
                source_endpoints=("0B",),
            ),
            max_frames=1,
        ),),
    )
    with pytest.raises(FakeGraphError, match="REALTIME_TOKEN_PROVIDER_OPAQUE"):
        verify_fake_dependency_graph(composition)
