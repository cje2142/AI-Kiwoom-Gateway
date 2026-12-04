"""Authenticated, manifest-bound C4-5B operator approval verification.

Only Ed25519 detached signatures are accepted. Trust roots are supplied out of
band by the caller and are never read from the untrusted approval document.
This module performs no filesystem, network, credential, or runtime actions.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Mapping
import secrets


class ApprovalAuthenticationError(ValueError):
    """Fail-closed approval authentication error."""


_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_B64URL = re.compile(r"^[A-Za-z0-9_-]+$")
_AUTHENTICATION_SEAL = secrets.token_bytes(32)


@dataclass(frozen=True)
class TrustedOperator:
    operator_id: str
    public_key_ed25519: bytes
    allowed_actions: frozenset[str]
    active: bool = True
    revoked: bool = False

    def __post_init__(self) -> None:
        if not self.operator_id.strip():
            raise ValueError("operator_id must not be empty")
        if len(self.public_key_ed25519) != 32:
            raise ValueError("Ed25519 public key must be exactly 32 bytes")


@dataclass(frozen=True)
class AuthenticatedApproval:
    operator_id: str
    manifest_sha256: str
    approval_id: str
    run_id: str
    repository: str
    commit_sha: str
    approved_action: str
    max_runs: int
    signed_payload_sha256: str
    authenticated: bool = False
    _authentication_seal: bytes = b""


def canonical_approval_payload(payload: Mapping[str, object]) -> bytes:
    try:
        return json.dumps(
            dict(payload), ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ApprovalAuthenticationError("APPROVAL_PAYLOAD_NOT_CANONICAL") from exc


def _b64url_decode(value: object) -> bytes:
    if not isinstance(value, str) or not value or not _B64URL.fullmatch(value):
        raise ApprovalAuthenticationError("APPROVAL_SIGNATURE_ENCODING_INVALID")
    try:
        return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
    except (ValueError, binascii.Error) as exc:
        raise ApprovalAuthenticationError("APPROVAL_SIGNATURE_ENCODING_INVALID") from exc


def authenticate_signed_approval(
    *,
    approval_payload: Mapping[str, object],
    signature_b64url: str,
    operator_id: str,
    trusted_operators: Mapping[str, TrustedOperator],
    expected_manifest_sha256: str,
    expected_repository: str,
    expected_commit_sha: str,
    expected_run_id: str,
    expected_approval_id: str,
    validation_time_utc: datetime,
) -> AuthenticatedApproval:
    """Verify detached Ed25519 signature and exact one-run bindings.

    trusted_operators MUST be loaded by the caller from an independently
    authenticated trust source. The approval payload cannot introduce keys.
    """
    if not _HEX64.fullmatch(expected_manifest_sha256):
        raise ApprovalAuthenticationError("EXPECTED_MANIFEST_DIGEST_INVALID")
    if validation_time_utc.tzinfo is None:
        raise ApprovalAuthenticationError("VALIDATION_TIME_NOT_TIMEZONE_AWARE")
    trusted = trusted_operators.get(operator_id)
    if trusted is None:
        raise ApprovalAuthenticationError("APPROVER_NOT_TRUSTED")
    if trusted.operator_id != operator_id or not trusted.active or trusted.revoked:
        raise ApprovalAuthenticationError("APPROVER_INACTIVE_OR_REVOKED")

    payload = dict(approval_payload)
    allowed = {
        "schema", "operator_id", "manifest_sha256", "repository",
        "commit_sha", "run_id", "approval_id", "approved_action",
        "max_runs", "approved_at_utc", "expires_at_utc",
    }
    if set(payload) != allowed:
        raise ApprovalAuthenticationError("APPROVAL_PAYLOAD_KEYS_INVALID")
    if payload["schema"] != "C4-5B-SIGNED-APPROVAL-1":
        raise ApprovalAuthenticationError("APPROVAL_SCHEMA_UNSUPPORTED")
    if payload["operator_id"] != operator_id:
        raise ApprovalAuthenticationError("APPROVER_IDENTITY_MISMATCH")

    expected = {
        "manifest_sha256": expected_manifest_sha256,
        "repository": expected_repository,
        "commit_sha": expected_commit_sha,
        "run_id": expected_run_id,
        "approval_id": expected_approval_id,
        "approved_action": "ONE_LOCAL_SYNTHETIC_TEST_RUN",
        "max_runs": 1,
    }
    for key, value in expected.items():
        if payload.get(key) != value:
            raise ApprovalAuthenticationError("APPROVAL_BINDING_MISMATCH")
    if "ONE_LOCAL_SYNTHETIC_TEST_RUN" not in trusted.allowed_actions:
        raise ApprovalAuthenticationError("APPROVER_ACTION_NOT_AUTHORIZED")

    try:
        approved_at = datetime.fromisoformat(
            str(payload["approved_at_utc"]).replace("Z", "+00:00")
        )
        expires_at = datetime.fromisoformat(
            str(payload["expires_at_utc"]).replace("Z", "+00:00")
        )
    except (TypeError, ValueError) as exc:
        raise ApprovalAuthenticationError("APPROVAL_TIME_INVALID") from exc
    if approved_at.tzinfo is None or expires_at.tzinfo is None:
        raise ApprovalAuthenticationError("APPROVAL_TIME_INVALID")
    if expires_at <= approved_at:
        raise ApprovalAuthenticationError("APPROVAL_EXPIRY_INVALID")
    now = validation_time_utc.astimezone(timezone.utc)
    if now < approved_at.astimezone(timezone.utc):
        raise ApprovalAuthenticationError("APPROVAL_NOT_YET_VALID")
    if now >= expires_at.astimezone(timezone.utc):
        raise ApprovalAuthenticationError("APPROVAL_EXPIRED")

    payload_bytes = canonical_approval_payload(payload)
    signature = _b64url_decode(signature_b64url)
    if len(signature) != 64:
        raise ApprovalAuthenticationError("APPROVAL_SIGNATURE_LENGTH_INVALID")
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        Ed25519PublicKey.from_public_bytes(trusted.public_key_ed25519).verify(
            signature, payload_bytes
        )
    except ImportError as exc:
        raise ApprovalAuthenticationError("ED25519_VERIFIER_UNAVAILABLE") from exc
    except Exception as exc:
        raise ApprovalAuthenticationError("APPROVAL_SIGNATURE_INVALID") from exc

    return AuthenticatedApproval(
        operator_id=operator_id,
        manifest_sha256=expected_manifest_sha256,
        approval_id=expected_approval_id,
        run_id=expected_run_id,
        repository=expected_repository,
        commit_sha=expected_commit_sha,
        approved_action="ONE_LOCAL_SYNTHETIC_TEST_RUN",
        max_runs=1,
        signed_payload_sha256=hashlib.sha256(payload_bytes).hexdigest(),
        authenticated=True,
        _authentication_seal=_AUTHENTICATION_SEAL,
    )


def is_genuinely_authenticated_approval(approval: AuthenticatedApproval) -> bool:
    """Return true only for an object issued by this verifier in this process."""
    return (
        type(approval) is AuthenticatedApproval
        and approval.authenticated is True
        and secrets.compare_digest(
            approval._authentication_seal, _AUTHENTICATION_SEAL
        )
    )
