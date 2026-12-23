from __future__ import annotations

from datetime import datetime, timedelta, timezone
import unittest

from ai_kiwoom_gateway.runtime.g5_owner_approval import (
    APPROVAL_CLASS, ApprovalRejected, InMemoryConsumedApprovalStore,
    consume_for_test_only, request_digest, validate_envelope,
)


class AcceptSignature:
    def verify(self, payload: bytes, signature: bytes) -> bool:
        return signature == b"test-signature" and bool(payload)


class RejectSignature:
    def verify(self, payload: bytes, signature: bytes) -> bool:
        return False


class G5ApprovalEnvelopeTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 23, tzinfo=timezone.utc)
        self.expected = {
            "candidate_head": "a" * 40, "validator_sha256": "1" * 64,
            "entrypoint_sha256": "2" * 64,
            "source_identity": "11111111-1111-1111-1111-111111111111/22222222-2222-2222-2222-222222222222",
            "database_path_id": "g2-dedicated-db-2026-12-09",
            "database_sha256": "3" * 64, "wal_sha256": None, "shm_sha256": None,
            "schema_version": "0.2", "schema_git_blob_sha": "b" * 40,
            "initial_cursor": 0, "initial_raw_count": 132,
            "metadata_evidence_reference": "issue-229-comment-7000000000",
            "realtime_max_events": 500, "service_name": "AIKiwoomStorageHost",
            "service_identity": r"NT AUTHORITY\LOCAL SERVICE",
            "session_id": "g5-session-test-001",
        }
        self.envelope = {
            "approval_id": "approval-test-001", "approval_class": APPROVAL_CLASS,
            "issue_reference": "issue-229-comment-7000000001", **self.expected,
            "issued_at": self.now.isoformat(),
            "expires_at": (self.now + timedelta(minutes=10)).isoformat(),
            "max_uses": 1, "execution_enabled": False, "orders_authorized": False,
            "market_capture_enabled": False, "auto_start": False,
        }

    def check(self, envelope=None, verifier=None, now=None):
        return validate_envelope(
            envelope or self.envelope, expected=self.expected,
            now=now or self.now, verifier=verifier or AcceptSignature(),
            signature=b"test-signature",
        )

    def test_exact_envelope_accepts_with_stable_digest(self):
        self.assertEqual(self.check(), self.check())
        self.assertEqual(self.check(), request_digest(self.envelope))

    def test_historical_g5_reference_rejected(self):
        with self.assertRaises(ApprovalRejected):
            self.check(dict(self.envelope, issue_reference="issue-229-comment-7546845784"))

    def test_persistent_reference_rejected(self):
        with self.assertRaises(ApprovalRejected):
            self.check(dict(self.envelope, issue_reference="issue-229-comment-7574725907"))

    def test_wrong_class_rejected(self):
        with self.assertRaises(ApprovalRejected):
            self.check(dict(self.envelope, approval_class="PERSISTENT"))

    def test_approval_id_format_rejected(self):
        for invalid_id in ("tiny", "contains space", ""):
            with self.subTest(approval_id=invalid_id), self.assertRaises(ApprovalRejected):
                self.check(dict(self.envelope, approval_id=invalid_id))

    def test_unapproved_database_target_rejected(self):
        with self.assertRaises(ApprovalRejected):
            self.check(dict(self.envelope, database_path_id="latest-db"))

    def test_approval_validity_over_15_minutes_rejected(self):
        with self.assertRaises(ApprovalRejected):
            self.check(dict(self.envelope, expires_at=(self.now + timedelta(minutes=15, seconds=1)).isoformat()))

    def test_missing_and_unknown_fields_rejected(self):
        missing = dict(self.envelope); missing.pop("database_sha256")
        unknown = dict(self.envelope, floating="latest")
        with self.assertRaises(ApprovalRejected): self.check(missing)
        with self.assertRaises(ApprovalRejected): self.check(unknown)

    def test_expired_and_future_approvals_rejected(self):
        with self.assertRaises(ApprovalRejected):
            self.check(now=self.now + timedelta(minutes=10))
        with self.assertRaises(ApprovalRejected):
            self.check(now=self.now - timedelta(seconds=1))

    def test_bad_signature_rejected(self):
        with self.assertRaises(ApprovalRejected):
            self.check(verifier=RejectSignature())

    def test_source_identity_binding_mismatch_rejected(self):
        with self.assertRaises(ApprovalRejected):
            self.check(dict(self.envelope, source_identity="33333333-3333-3333-3333-333333333333/22222222-2222-2222-2222-222222222222"))

    def test_database_and_sidecar_binding_mismatch_rejected(self):
        with self.assertRaises(ApprovalRejected):
            self.check(dict(self.envelope, database_sha256="4" * 64))
        with self.assertRaises(ApprovalRejected):
            self.check(dict(self.envelope, wal_sha256="5" * 64))

    def test_schema_cursor_raw_service_and_session_mismatch_rejected(self):
        for field, value in (
            ("schema_git_blob_sha", "c" * 40), ("initial_cursor", 1),
            ("initial_raw_count", 133), ("service_name", "OtherService"),
            ("session_id", "other-session"),
        ):
            with self.subTest(field=field), self.assertRaises(ApprovalRejected):
                self.check(dict(self.envelope, **{field: value}))

    def test_event_cap_and_max_uses_are_bounded(self):
        with self.assertRaises(ApprovalRejected):
            self.check(dict(self.envelope, realtime_max_events=501))
        with self.assertRaises(ApprovalRejected):
            self.check(dict(self.envelope, max_uses=2))

    def test_safety_flags_must_remain_false(self):
        with self.assertRaises(ApprovalRejected):
            self.check(dict(self.envelope, execution_enabled=True))

    def test_test_only_consumption_rejects_reuse(self):
        store = InMemoryConsumedApprovalStore()
        consume_for_test_only("approval-test-001", store)
        with self.assertRaises(ApprovalRejected):
            consume_for_test_only("approval-test-001", store)

    def test_test_store_is_not_shared_between_instances(self):
        first, second = InMemoryConsumedApprovalStore(), InMemoryConsumedApprovalStore()
        consume_for_test_only("approval-test-001", first)
        self.assertFalse(second.contains("approval-test-001"))


if __name__ == "__main__":
    unittest.main()
