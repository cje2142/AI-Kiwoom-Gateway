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
        authenticate_signed_approval(**{**common, "signature_b64url": "AA"})


def test_claim_is_exclusive_and_replay_is_blocked(tmp_path):
    from ai_kiwoom_gateway.runtime.c4_5b_approval_auth import AuthenticatedApproval
    approval = AuthenticatedApproval(
        operator_id="operator-01", manifest_sha256=MANIFEST,
        approval_id="approval-0001", run_id="run-000001",
        repository=REPO, commit_sha=COMMIT,
        approved_action="ONE_LOCAL_SYNTHETIC_TEST_RUN", max_runs=1,
        signed_payload_sha256="c" * 64,
    )
    first = claim_single_run(approved=approval, approved_parent=tmp_path, code_sha=COMMIT)
    assert first.claim_path.exists()
    with pytest.raises(RunClaimError, match="ALREADY_CONSUMED"):
        claim_single_run(approved=approval, approved_parent=tmp_path, code_sha=COMMIT)


def test_claim_refuses_unauthenticated_or_multi_run_approval(tmp_path):
    from ai_kiwoom_gateway.runtime.c4_5b_approval_auth import AuthenticatedApproval
    approval = AuthenticatedApproval(
        operator_id="operator-01", manifest_sha256=MANIFEST,
        approval_id="approval-0001", run_id="run-000001",
        repository=REPO, commit_sha=COMMIT,
        approved_action="ONE_LOCAL_SYNTHETIC_TEST_RUN", max_runs=2,
        signed_payload_sha256="c" * 64, authenticated=False,
    )
    with pytest.raises(RunClaimError, match="NOT_AUTHENTICATED"):
        claim_single_run(approved=approval, approved_parent=tmp_path, code_sha=COMMIT)


def test_fake_graph_inspector_rejects_unknown_composition():
    with pytest.raises(FakeGraphError, match="COMPOSITION_TYPE_UNSUPPORTED"):
        verify_fake_dependency_graph(object())
