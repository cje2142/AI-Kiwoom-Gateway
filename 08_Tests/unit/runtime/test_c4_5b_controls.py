from __future__ import annotations

import base64
import json
from datetime import datetime, timedelta, timezone

import pytest

from ai_kiwoom_gateway.runtime.storage_ingestion import StorageIngestionConfig
from ai_kiwoom_gateway.runtime.c4_5b_approval_auth import (
    ApprovalAuthenticationError, TrustedOperator,
    authenticate_signed_approval, canonical_approval_payload,
)
from ai_kiwoom_gateway.runtime.c4_5b_run_claim import (
    RunClaimError, claim_single_run,
)
from ai_kiwoom_gateway.runtime.c4_5b_fake_graph import (
    FakeGraphError, verify_fake_dependency_graph,
    _verify_fake_token_provider, _verify_rest_dependencies,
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
        "run_id": "c45b-test-run-0001",
        "approval_id": "approval-0001",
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
        authenticate_signed_approval(**{**common, "signature_b64url": base64.urlsafe_b64encode(bytes(64)).decode().rstrip("=")})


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
    # Keep both the legacy C4-5A approval and the detached C4-5B
    # approval valid for the actual execution time of the Claim tests.
    fixture_now = datetime.now(timezone.utc)
    approved_at_utc = fixture_now.replace(microsecond=0)
    expires_at_utc = approved_at_utc.replace(year=approved_at_utc.year + 1)
    approved_at_text = approved_at_utc.isoformat().replace("+00:00", "Z")
    expires_at_text = expires_at_utc.isoformat().replace("+00:00", "Z")

    approval = {
        "schema": APPROVAL_SCHEMA,
        "approval_id": manifest["approval_id"],
        "manifest_sha256": digest, "repository": REPO, "commit_sha": COMMIT,
        "run_id": manifest["run_id"],
        "approved_action": "ONE_LOCAL_SYNTHETIC_TEST_RUN", "max_runs": 1,
        "approved_by": "legacy-attribution-only",
        "approved_at_utc": approved_at_text,
        "expires_at_utc": expires_at_text,
    }
    signed_approval = {
        "schema": "C4-5B-SIGNED-APPROVAL-1",
        "operator_id": "operator-01",
        "manifest_sha256": digest, "repository": REPO, "commit_sha": COMMIT,
        "run_id": manifest["run_id"], "approval_id": manifest["approval_id"],
        "approved_action": "ONE_LOCAL_SYNTHETIC_TEST_RUN", "max_runs": 1,
        "approved_at_utc": approved_at_text,
        "expires_at_utc": expires_at_text,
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
    fixture_now = datetime.now(timezone.utc)
    approved_at_utc = fixture_now.replace(microsecond=0)
    expires_at_utc = approved_at_utc + timedelta(days=365)
    approved_at_text = approved_at_utc.isoformat().replace("+00:00", "Z")
    expires_at_text = expires_at_utc.isoformat().replace("+00:00", "Z")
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
        "approved_at_utc": approved_at_text,
        "expires_at_utc": expires_at_text,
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
        validation_time_utc=fixture_now,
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
    signature = base64.urlsafe_b64encode(key.sign(canonical_approval_payload(payload))).decode().rstrip("=")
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



def _fake_rest_collector(transport=None, issuer=None):
    from ai_kiwoom_gateway.auth.token_manager import TokenManager
    from ai_kiwoom_gateway.collectors.rest.base import BaseRestCollector
    from ai_kiwoom_gateway.runtime.c4_5b_test_fakes import FakeTokenIssuer
    from ai_kiwoom_gateway.transport.fake_transport import FakeRestTransport

    rest_transport = transport or FakeRestTransport()
    token_issuer = issuer or FakeTokenIssuer(transport=FakeRestTransport())
    collector = BaseRestCollector(
        base_url="https://fake.invalid",
        collector_id="c4-5b-rest",
        session_id="c4-5b-session",
        timeout_sec=1.0,
        token_manager=TokenManager(token_issuer),
        transport=rest_transport,
        storage_writer=object(),
    )
    return collector


def test_fake_graph_blocks_rest_scheduler_request_factory():
    from ai_kiwoom_gateway.runtime.storage_ingestion import StorageIngestionConfig
    from ai_kiwoom_gateway.runtime.synthetic_application import (
        RestCollectorSpec, build_synthetic_application,
    )

    collector = _fake_rest_collector()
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
    with pytest.raises(FakeGraphError, match="REST_SCHEDULER_REQUEST_FACTORY_UNVERIFIABLE"):
        verify_fake_dependency_graph(composition)


def test_fake_graph_rejects_live_kiwoom_issuer_and_httpx_transport():
    from ai_kiwoom_gateway.auth.kiwoom_issuer import KiwoomTokenIssuer
    from ai_kiwoom_gateway.transport.fake_transport import FakeRestTransport

    live_issuer = KiwoomTokenIssuer(
        base_url="https://example.invalid", token_path="/oauth",
        transport=FakeRestTransport(), secrets=object(), timeout_sec=1.0,
    )
    collector = _fake_rest_collector(issuer=live_issuer)
    with pytest.raises(FakeGraphError, match="LIVE_TOKEN_ISSUER_FORBIDDEN"):
        _verify_rest_dependencies((collector,))

    # Bypass the composition constructor only to exercise this pure type gate;
    # no Httpx client is constructed and no request method is called.
    from ai_kiwoom_gateway.transport.httpx_transport import HttpxRestTransport
    http_transport = object.__new__(HttpxRestTransport)
    collector2 = _fake_rest_collector(transport=http_transport)
    with pytest.raises(FakeGraphError, match="REST_TRANSPORT_NOT_FAKE"):
        _verify_rest_dependencies((collector2,))


def test_fake_graph_blocks_host_runner_wrapper_identity():
    from ai_kiwoom_gateway.collectors.realtime.base import BaseRealtimeCollector
    from ai_kiwoom_gateway.collectors.realtime.models import RealtimeSubscription
    from ai_kiwoom_gateway.collectors.realtime.runner import RealtimeSubscriptionRunner
    from ai_kiwoom_gateway.runtime.synthetic_application import (
        RealtimeRunnerSpec, build_synthetic_application,
    )
    from ai_kiwoom_gateway.runtime.storage_ingestion import StorageIngestionConfig
    from ai_kiwoom_gateway.runtime.c4_5b_test_fakes import fake_token_provider
    from ai_kiwoom_gateway.transport.fake_realtime import FakeRealtimeTransport

    collector = BaseRealtimeCollector(
        collector_id="c4-5b-rt-collector", session_id="c4-5b-session",
        storage_submitter=lambda _capture: None,
    )
    # The collector constructor defaults execution off but does not expose
    # an execution flag attribute; this fixture makes the asserted safety
    # invariant explicit for the graph verifier.
    collector._execution_enabled = False
    runner = RealtimeSubscriptionRunner(
        transport=FakeRealtimeTransport(), collector=collector,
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
    assert ("realtime[0].runner", "RealtimeSubscriptionRunner") in evidence.nodes


def test_fake_graph_rejects_mismatched_explicit_host_runner_reference():
    from dataclasses import replace
    from ai_kiwoom_gateway.collectors.realtime.base import BaseRealtimeCollector
    from ai_kiwoom_gateway.collectors.realtime.models import RealtimeSubscription
    from ai_kiwoom_gateway.collectors.realtime.runner import RealtimeSubscriptionRunner
    from ai_kiwoom_gateway.runtime.synthetic_application import (
        RealtimeRunnerSpec, build_synthetic_application,
    )
    from ai_kiwoom_gateway.runtime.storage_ingestion import StorageIngestionConfig
    from ai_kiwoom_gateway.runtime.c4_5b_test_fakes import fake_token_provider
    from ai_kiwoom_gateway.transport.fake_realtime import FakeRealtimeTransport

    collector = BaseRealtimeCollector(
        collector_id="c4-5b-rt-collector", session_id="c4-5b-session",
        storage_submitter=lambda _capture: None,
    )
    runner = RealtimeSubscriptionRunner(
        transport=FakeRealtimeTransport(), collector=collector,
        token_provider=fake_token_provider(),
    )
    other_runner = RealtimeSubscriptionRunner(
        transport=FakeRealtimeTransport(),
        collector=BaseRealtimeCollector(
            collector_id="c4-5b-other-collector", session_id="c4-5b-session",
            storage_submitter=lambda _capture: None,
        ),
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
    binding = composition.host._runners[0]
    altered_binding = replace(binding, runner=other_runner)
    object.__setattr__(composition.host, "_runners", (altered_binding,))
    with pytest.raises(FakeGraphError, match="HOST_RUNNER_REFERENCE_IDENTITY_MISMATCH"):
        verify_fake_dependency_graph(composition)


def test_fake_graph_rejects_wrong_host_runner_type():
    from dataclasses import replace
    from ai_kiwoom_gateway.collectors.realtime.base import BaseRealtimeCollector
    from ai_kiwoom_gateway.collectors.realtime.models import RealtimeSubscription
    from ai_kiwoom_gateway.collectors.realtime.runner import RealtimeSubscriptionRunner
    from ai_kiwoom_gateway.runtime.synthetic_application import (
        RealtimeRunnerSpec, build_synthetic_application,
    )
    from ai_kiwoom_gateway.runtime.storage_ingestion import StorageIngestionConfig
    from ai_kiwoom_gateway.runtime.c4_5b_test_fakes import fake_token_provider
    from ai_kiwoom_gateway.transport.fake_realtime import FakeRealtimeTransport

    collector = BaseRealtimeCollector(
        collector_id="c4-5b-rt-collector-type", session_id="c4-5b-session",
        storage_submitter=lambda _capture: None,
    )
    runner = RealtimeSubscriptionRunner(
        transport=FakeRealtimeTransport(), collector=collector,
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
    binding = composition.host._runners[0]

    class WrongRunner:
        async def run(self):
            return None

        async def close(self):
            return None

    wrong_runner = WrongRunner()
    object.__setattr__(
        composition.host, "_runners",
        (replace(binding, runner=wrong_runner, close=wrong_runner.close),),
    )
    with pytest.raises(FakeGraphError, match="HOST_RUNNER_REFERENCE_TYPE_UNSUPPORTED"):
        verify_fake_dependency_graph(composition)


def test_fake_token_provider_gate_rejects_arbitrary_provider():
    async def arbitrary_provider() -> str:
        return "not-an-approved-fake-provider"

    with pytest.raises(FakeGraphError, match="REALTIME_TOKEN_PROVIDER_OPAQUE_OR_UNVERIFIABLE"):
        _verify_fake_token_provider(arbitrary_provider, "REALTIME_TOKEN_PROVIDER")


def test_fake_graph_verifies_manifest_bound_rest_scheduler_composition():
    from ai_kiwoom_gateway.collectors.rest.base import BaseRestCollector
    from ai_kiwoom_gateway.runtime.synthetic_application import (
        RestCollectorSpec, build_synthetic_application,
    )
    from ai_kiwoom_gateway.runtime.c4_5c_request_factory import (
        FixtureSequenceRequestFactory, RequestFactoryIdentity,
    )
    from ai_kiwoom_gateway.runtime.c4_5b_test_fakes import FakeTokenIssuer
    from ai_kiwoom_gateway.transport.fake_transport import FakeRestTransport
    from ai_kiwoom_gateway.auth.token_manager import TokenManager

    fixtures = ({"symbol": "005930"},)
    fixture_digest = FixtureSequenceRequestFactory.digest_fixtures(fixtures)
    identity = RequestFactoryIdentity(
        factory_kind=FixtureSequenceRequestFactory.FACTORY_KIND,
        factory_version=FixtureSequenceRequestFactory.FACTORY_VERSION,
        fixture_id="c4-5c-3-fixture-01",
        fixture_sha256=fixture_digest,
    )
    manifest = "d" * 64
    factory = FixtureSequenceRequestFactory(
        identity=identity, manifest_sha256=manifest, fixtures=fixtures,
    )
    issuer = FakeTokenIssuer(
        transport=FakeRestTransport(),
    )
    token_manager = TokenManager(issuer=issuer)
    collector = BaseRestCollector(
        base_url="https://synthetic.invalid",
        collector_id="c4-5c-3-rest",
        session_id="c4-5c-3-session",
        timeout_sec=1.0,
        token_manager=token_manager,
        transport=FakeRestTransport(),
        storage_writer=object(),
        execution_enabled=False,
    )
    spec = RestCollectorSpec(
        collector=collector,
        schedule_id="c4-5c-3-schedule",
        request_factory=factory,
        interval_sec=3600,
        request_factory_identity=identity,
        manifest_sha256=manifest,
    )
    cfg = StorageIngestionConfig(
        database_path="unused.sqlite3", schema_path="schema.sql",
        realtime_root="unused-segments", session_id="c4-5c-3-session",
        gateway_version="test", config_hash="0"*64,
        host_instance_id="c4-5c-3-host",
    )
    composition = build_synthetic_application(cfg, rest_specs=(spec,))
    evidence = verify_fake_dependency_graph(composition)
    assert evidence.verified is True
    assert evidence.fake_rest_count == 1
    assert composition.rest_schedules[0] is composition.rest_scheduler._schedules[0]
    assert composition.rest_schedules[0].submit_binding.host is composition.host
    assert composition.rest_schedules[0].submit_binding.collector is collector
    assert composition.rest_schedules[0].submit_binding.callback is composition.rest_schedules[0].submit
    assert factory.cursor == 0


def test_fake_graph_rejects_rest_scheduler_submit_binding_host_mismatch():
    from dataclasses import replace
    from ai_kiwoom_gateway.runtime.synthetic_application import (
        RestCollectorSpec, build_synthetic_application,
    )
    from ai_kiwoom_gateway.runtime.c4_5c_request_factory import (
        FixtureSequenceRequestFactory, RequestFactoryIdentity,
    )
    from ai_kiwoom_gateway.collectors.rest.base import BaseRestCollector
    from ai_kiwoom_gateway.auth.token_manager import TokenManager
    from ai_kiwoom_gateway.runtime.c4_5b_test_fakes import FakeTokenIssuer
    from ai_kiwoom_gateway.transport.fake_transport import FakeRestTransport

    fixtures = ({"symbol": "005930"},)
    identity = RequestFactoryIdentity(
        FixtureSequenceRequestFactory.FACTORY_KIND,
        FixtureSequenceRequestFactory.FACTORY_VERSION,
        "c4-5c-3-fixture-02",
        FixtureSequenceRequestFactory.digest_fixtures(fixtures),
    )
    factory = FixtureSequenceRequestFactory(identity, "e"*64, fixtures)
    collector = BaseRestCollector(
        base_url="https://synthetic.invalid", collector_id="c4-5c-3-rest-mismatch",
        session_id="c4-5c-3-session", timeout_sec=1.0,
        token_manager=TokenManager(FakeTokenIssuer(transport=FakeRestTransport())),
        transport=FakeRestTransport(), storage_writer=object(), execution_enabled=False,
    )
    composition = build_synthetic_application(
        StorageIngestionConfig(
            database_path="unused.sqlite3", schema_path="schema.sql",
            realtime_root="unused-segments", session_id="c4-5c-3-session",
            gateway_version="test", config_hash="0"*64, host_instance_id="c4-5c-3-host",
        ),
        rest_specs=(RestCollectorSpec(
            collector, "c4-5c-3-schedule-mismatch", factory, 3600,
            request_factory_identity=identity, manifest_sha256="e"*64,
        ),),
    )
    schedule = composition.rest_schedules[0]
    bad_binding = object.__new__(type(schedule.submit_binding))
    object.__setattr__(bad_binding, "host", object())
    object.__setattr__(bad_binding, "collector", schedule.submit_binding.collector)
    object.__setattr__(bad_binding, "callback", schedule.submit_binding.callback)
    object.__setattr__(schedule, "submit_binding", bad_binding)
    with pytest.raises(FakeGraphError, match="REST_SCHEDULE_SUBMIT_HOST_MISMATCH"):
        verify_fake_dependency_graph(composition)


def test_fake_graph_rejects_unmanifested_rest_request_factory():
    from ai_kiwoom_gateway.runtime.synthetic_application import (
        RestCollectorSpec, build_synthetic_application,
    )
    from ai_kiwoom_gateway.collectors.rest.base import BaseRestCollector
    from ai_kiwoom_gateway.auth.token_manager import TokenManager
    from ai_kiwoom_gateway.runtime.c4_5b_test_fakes import FakeTokenIssuer
    from ai_kiwoom_gateway.transport.fake_transport import FakeRestTransport

    collector = BaseRestCollector(
        base_url="https://synthetic.invalid", collector_id="c4-5c-3-rest-unmanifested",
        session_id="c4-5c-3-session", timeout_sec=1.0,
        token_manager=TokenManager(FakeTokenIssuer(transport=FakeRestTransport())),
        transport=FakeRestTransport(), storage_writer=object(), execution_enabled=False,
    )
    composition = build_synthetic_application(
        StorageIngestionConfig(
            database_path="unused.sqlite3", schema_path="schema.sql",
            realtime_root="unused-segments", session_id="c4-5c-3-session",
            gateway_version="test", config_hash="0"*64, host_instance_id="c4-5c-3-host",
        ),
        rest_specs=(RestCollectorSpec(
            collector, "c4-5c-3-schedule-unmanifested",
            lambda: {"symbol": "005930"}, 3600,
        ),),
    )
    with pytest.raises(FakeGraphError, match="REST_SCHEDULER_REQUEST_FACTORY_UNVERIFIABLE"):
        verify_fake_dependency_graph(composition)


def test_fake_graph_rejects_untyped_composition():
    from ai_kiwoom_gateway.runtime.synthetic_application import ApplicationComposition

    composition = ApplicationComposition(
        runtime=object(), host=object(), rest_scheduler=None,
        rest_collectors=(), realtime_runners=(),
    )
    with pytest.raises(FakeGraphError, match="RUNTIME_TYPE_UNSUPPORTED"):
        verify_fake_dependency_graph(composition)


def _prestart_realtime_composition():
    from ai_kiwoom_gateway.collectors.realtime.base import BaseRealtimeCollector
    from ai_kiwoom_gateway.collectors.realtime.models import RealtimeSubscription
    from ai_kiwoom_gateway.collectors.realtime.runner import RealtimeSubscriptionRunner
    from ai_kiwoom_gateway.runtime.synthetic_application import RealtimeRunnerSpec, build_synthetic_application
    from ai_kiwoom_gateway.runtime.c4_5b_test_fakes import fake_token_provider
    from ai_kiwoom_gateway.transport.fake_realtime import FakeRealtimeTransport

    collector = BaseRealtimeCollector(
        collector_id="prestart-identity-gate-collector",
        session_id="prestart-identity-gate",
        storage_submitter=lambda _capture: None,
    )
    collector._execution_enabled = False
    runner = RealtimeSubscriptionRunner(
        transport=FakeRealtimeTransport(),
        collector=collector,
        token_provider=fake_token_provider(),
    )
    cfg = StorageIngestionConfig(
        database_path="unused.sqlite3",
        schema_path="schema.sql",
        realtime_root="unused-segments",
        session_id="prestart-identity-gate",
        gateway_version="test",
        config_hash="0" * 64,
        host_instance_id="prestart-identity-gate-host",
    )
    return build_synthetic_application(
        cfg,
        realtime_specs=(RealtimeRunnerSpec(
            name="prestart-runner",
            runner=runner,
            subscription=RealtimeSubscription(
                subscription_id="prestart-sub",
                symbols=("005930",),
                source_endpoints=("0B",),
            ),
            max_frames=1,
        ),),
    )


def test_pre_start_identity_gate_accepts_unstarted_runner_graph():
    from ai_kiwoom_gateway.runtime.c4_5b_fake_graph import verify_pre_start_identity_gate

    proof = verify_pre_start_identity_gate(_prestart_realtime_composition())
    assert proof.verified is True
    assert proof.runner_count == 1
    assert proof.runtime_state == "NEW"
    assert proof.host_state == "NEW"
    assert proof.scheduler_state is None


def test_pre_start_identity_gate_rejects_foreign_run_callback():
    from dataclasses import replace
    from ai_kiwoom_gateway.runtime.c4_5b_fake_graph import FakeGraphError, verify_pre_start_identity_gate

    composition = _prestart_realtime_composition()
    binding = composition.host._runners[0]

    async def foreign_run():
        return None

    object.__setattr__(composition.host, "_runners", (replace(binding, run=foreign_run),))
    with pytest.raises(FakeGraphError, match="HOST_RUNNER_RUN_CALLBACK_CLOSURE_INVALID"):
        verify_pre_start_identity_gate(composition)


def test_pre_start_identity_gate_rejects_foreign_close_owner(monkeypatch):
    from ai_kiwoom_gateway.runtime import c4_5b_fake_graph
    from ai_kiwoom_gateway.runtime.c4_5b_fake_graph import (
        FakeGraphError, verify_pre_start_identity_gate,
    )

    composition = _prestart_realtime_composition()
    runner = composition.realtime_runners[0]
    binding = composition.host._runners[0]

    class OtherOwner:
        async def close(self):
            return None

    other = OtherOwner()
    object.__setattr__(
        composition.host, "_runners",
        (type(binding)(
            name=binding.name,
            runner=runner,
            run=binding.run,
            close=other.close,
        ),),
    )

    # The base verifier has its own close-owner assertion. This test isolates
    # the supplemental gate's duplicate assertion by replacing only the
    # base-verifier call result. The accepted-composition test above continues
    # to exercise both real verifiers end-to-end.
    from ai_kiwoom_gateway.runtime.c4_5b_fake_graph import FakeGraphEvidence
    monkeypatch.setattr(
        c4_5b_fake_graph, "verify_fake_dependency_graph",
        lambda _composition: FakeGraphEvidence(
            graph_sha256="0" * 64, nodes=(),
            fake_rest_count=0, fake_realtime_count=1, fake_issuer_count=0,
        ),
    )
    with pytest.raises(FakeGraphError, match="PRESTART_RUNNER_CLOSE_OWNER_MISMATCH"):
        verify_pre_start_identity_gate(composition)


def test_pre_start_identity_gate_rejects_started_runtime():
    from ai_kiwoom_gateway.runtime.c4_5b_fake_graph import FakeGraphError, verify_pre_start_identity_gate

    composition = _prestart_realtime_composition()
    composition.runtime._state = "RUNNING"
    with pytest.raises(FakeGraphError, match="PRESTART_RUNTIME_NOT_NEW"):
        verify_pre_start_identity_gate(composition)
