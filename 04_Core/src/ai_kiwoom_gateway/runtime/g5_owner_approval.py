"""Stage-A G5 one-run approval envelope validation.

Offline and side-effect free: no Adapter/DB/Activation/GitHub/SCM access.
The included consumed-ID store is test-only, not a production anti-replay
authority. Operational G5 remains HOLD until a trusted non-rollback authority
is independently implemented, tested, and approved.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import re
from typing import Any, Mapping, Protocol

APPROVAL_CLASS = "G5_BOUNDED_READ_ONLY"
APPROVED_DATABASE_PATH_IDS = frozenset({"g2-dedicated-db-2026-12-09"})
MAX_APPROVAL_LIFETIME_SECONDS = 15 * 60
APPROVAL_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{7,127}$")
MAX_REALTIME_EVENTS = 500
FALSE_FLAGS = ("execution_enabled", "orders_authorized", "market_capture_enabled", "auto_start")
REQUIRED_FIELDS = frozenset({
    "approval_id", "approval_class", "issue_reference", "candidate_head",
    "validator_sha256", "entrypoint_sha256", "source_identity",
    "database_path_id", "database_sha256", "wal_sha256", "shm_sha256",
    "schema_version", "schema_git_blob_sha", "initial_cursor", "initial_raw_count",
    "metadata_evidence_reference", "realtime_max_events", "service_name",
    "service_identity", "session_id", "issued_at", "expires_at", "max_uses",
    *FALSE_FLAGS,
})
HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
SOURCE_ID = re.compile(r"^[0-9a-fA-F-]{36}/[0-9a-fA-F-]{36}$")
APPROVAL_REF = re.compile(r"^issue-229-comment-[1-9][0-9]*$")


class ApprovalRejected(ValueError):
    """An approval envelope failed closed validation."""


class SignatureVerifier(Protocol):
    def verify(self, canonical_payload: bytes, signature: bytes) -> bool: ...


class ConsumedApprovalStore(Protocol):
    def contains(self, approval_id: str) -> bool: ...
    def consume(self, approval_id: str) -> None: ...


def canonical_json(payload: Mapping[str, Any]) -> bytes:
    """Canonical UTF-8 JSON using sorted keys and compact separators."""
    try:
        return json.dumps(dict(payload), ensure_ascii=False, allow_nan=False,
                          sort_keys=True, separators=(",", ":")).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ApprovalRejected("approval payload is not canonical-JSON encodable") from exc


def request_digest(payload: Mapping[str, Any]) -> str:
    return hashlib.sha256(canonical_json(payload)).hexdigest()


def _utc(value: Any, field: str) -> datetime:
    if not isinstance(value, str) or not value:
        raise ApprovalRejected(f"{field} must be an ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ApprovalRejected(f"{field} is not valid ISO-8601") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ApprovalRejected(f"{field} must include a UTC offset")
    return parsed.astimezone(timezone.utc)


def _text(value: Any, field: str) -> None:
    if not isinstance(value, str) or not value or value != value.strip():
        raise ApprovalRejected(f"{field} must be non-empty trimmed text")


def _digest(value: Any, field: str, nullable: bool = False) -> None:
    if nullable and value is None:
        return
    if not isinstance(value, str) or not HEX64.fullmatch(value):
        raise ApprovalRejected(f"{field} must be lowercase SHA-256 hex" + (" or null" if nullable else ""))


def validate_envelope(
    envelope: Mapping[str, Any],
    *,
    expected: Mapping[str, Any],
    now: datetime | None = None,
    verifier: SignatureVerifier | None,
    signature: bytes | None,
) -> str:
    """Validate exact signed envelope against caller-provided preflight bindings.

    The caller must separately use a trusted atomic one-time authority before
    any operational side effect. This function itself performs no side effects.
    """
    if not isinstance(envelope, Mapping):
        raise ApprovalRejected("approval envelope must be an object")
    fields = set(envelope)
    missing, unknown = REQUIRED_FIELDS - fields, fields - REQUIRED_FIELDS
    if missing or unknown:
        raise ApprovalRejected(f"field mismatch; missing={sorted(missing)}, unknown={sorted(unknown)}")
    for field in ("approval_id", "issue_reference", "database_path_id",
                  "metadata_evidence_reference", "service_name", "service_identity",
                  "session_id", "schema_version"):
        _text(envelope[field], field)
    if not APPROVAL_ID.fullmatch(envelope["approval_id"]):
        raise ApprovalRejected("approval_id must be a unique 8-128 character token")
    if envelope["database_path_id"] not in APPROVED_DATABASE_PATH_IDS:
        raise ApprovalRejected("database_path_id is not the reviewed dedicated G2 target")
    if envelope["approval_class"] != APPROVAL_CLASS:
        raise ApprovalRejected("approval_class must be G5_BOUNDED_READ_ONLY")
    ref = envelope["issue_reference"]
    if not APPROVAL_REF.fullmatch(ref):
        raise ApprovalRejected("issue_reference must be a new Issue #229 comment reference")
    if ref in {"issue-229-comment-7546845784", "issue-229-comment-7574725907"}:
        raise ApprovalRejected("historical G5/Persistent owner references cannot authorize a new run")
    if not isinstance(envelope["candidate_head"], str) or not HEX40.fullmatch(envelope["candidate_head"]):
        raise ApprovalRejected("candidate_head must be a full lowercase commit SHA")
    for field in ("validator_sha256", "entrypoint_sha256", "database_sha256"):
        _digest(envelope[field], field)
    for field in ("wal_sha256", "shm_sha256"):
        _digest(envelope[field], field, nullable=True)
    schema_blob = envelope["schema_git_blob_sha"]
    if not isinstance(schema_blob, str) or not re.fullmatch(r"[0-9a-f]{40}", schema_blob):
        raise ApprovalRejected("schema_git_blob_sha must be a full lowercase Git blob SHA")
    if not isinstance(envelope["source_identity"], str) or not SOURCE_ID.fullmatch(envelope["source_identity"]):
        raise ApprovalRejected("source_identity must be an exact InstallationId/StreamEpochId pair")
    for field in ("initial_cursor", "initial_raw_count", "realtime_max_events", "max_uses"):
        value = envelope[field]
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise ApprovalRejected(f"{field} must be a non-negative integer")
    if envelope["max_uses"] != 1:
        raise ApprovalRejected("max_uses must equal 1")
    if not 1 <= envelope["realtime_max_events"] <= MAX_REALTIME_EVENTS:
        raise ApprovalRejected("realtime_max_events must be between 1 and 500")
    for field in FALSE_FLAGS:
        if envelope[field] is not False:
            raise ApprovalRejected(f"{field} must remain false")
    issued, expires = _utc(envelope["issued_at"], "issued_at"), _utc(envelope["expires_at"], "expires_at")
    instant = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    if expires <= issued:
        raise ApprovalRejected("expires_at must be later than issued_at")
    lifetime = (expires - issued).total_seconds()
    if lifetime > MAX_APPROVAL_LIFETIME_SECONDS:
        raise ApprovalRejected("approval validity window cannot exceed 15 minutes")
    if instant < issued:
        raise ApprovalRejected("approval is not yet valid")
    if instant >= expires:
        raise ApprovalRejected("approval has expired")
    if set(expected) != {
        "candidate_head", "validator_sha256", "entrypoint_sha256", "source_identity",
        "database_path_id", "database_sha256", "wal_sha256", "shm_sha256",
        "schema_version", "schema_git_blob_sha", "initial_cursor", "initial_raw_count",
        "metadata_evidence_reference", "realtime_max_events", "service_name",
        "service_identity", "session_id",
    }:
        raise ApprovalRejected("expected preflight binding set is incomplete or contains unknown fields")
    for field, value in expected.items():
        if envelope[field] != value:
            raise ApprovalRejected(f"{field} does not match the exact preflight context")
    if verifier is None or signature is None:
        raise ApprovalRejected("owner signature verifier and detached signature are required")
    if verifier.verify(canonical_json(envelope), signature) is not True:
        raise ApprovalRejected("owner signature verification failed")
    return request_digest(envelope)


def consume_for_test_only(approval_id: str, store: ConsumedApprovalStore) -> None:
    """Test-only consume operation; never represents production anti-replay."""
    _text(approval_id, "approval_id")
    if store.contains(approval_id):
        raise ApprovalRejected("approval_id has already been consumed")
    store.consume(approval_id)


class InMemoryConsumedApprovalStore:
    """Process-local test double; intentionally non-durable and non-atomic."""
    def __init__(self) -> None:
        self._used: set[str] = set()

    def contains(self, approval_id: str) -> bool:
        return approval_id in self._used

    def consume(self, approval_id: str) -> None:
        if approval_id in self._used:
            raise ApprovalRejected("approval_id has already been consumed")
        self._used.add(approval_id)
