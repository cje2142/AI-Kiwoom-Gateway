"""Atomic, irreversible single-use C4-5B approval claim.

Claim files use exclusive-create semantics. Existing, partial, or malformed
claims are treated as consumed. This module never deletes claims, retries,
releases locks, or touches Runtime/SQLite/transport code.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from ai_kiwoom_gateway.runtime.c4_5b_approval_auth import (
    AuthenticatedApproval,
    TrustedOperator,
    authenticate_signed_approval,
    is_genuinely_authenticated_approval,
)
from ai_kiwoom_gateway.runtime.c4_5a_manifest_validator import (
    MAX_APPROVAL_BYTES,
    _assert_existing_path_chain_has_no_links,
    _read_json,
    validate_manifest_files,
)


class RunClaimError(RuntimeError):
    """A one-run approval cannot be claimed."""


_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{7,127}$")
_SHA = re.compile(r"^[0-9a-f]{40}$")


@dataclass(frozen=True)
class RunClaim:
    claim_id: str
    claim_path: Path
    manifest_sha256: str
    approval_id: str
    run_id: str
    code_sha: str
    operator_id: str


def claim_single_run(
    *,
    approved: AuthenticatedApproval,
    approved_parent: str | Path,
    code_sha: str,
    manifest_path: str | Path,
    approval_path: str | Path,
    signed_approval_path: str | Path,
    signature_b64url: str,
    trusted_operators: Mapping[str, TrustedOperator],
    repository_root: str | Path,
    expected_repository: str,
    expected_manifest_sha256: str,
    expected_run_id: str,
) -> RunClaim:
    """Consume approval atomically before any runtime side effect.

    Caller MUST validate the complete approved_parent component chain and exact
    manifest/code identity before calling this function.
    """
    if not is_genuinely_authenticated_approval(approved) or approved.max_runs != 1:
        raise RunClaimError("APPROVAL_NOT_AUTHENTICATED_SINGLE_USE")
    preflight = validate_manifest_files(
        manifest_path=manifest_path,
        approval_path=approval_path,
        repository_root=repository_root,
        expected_repository=expected_repository,
        expected_commit_sha=code_sha,
    )
    if (
        preflight.verdict != "PREFLIGHT_READY_FOR_APPROVED_TEST"
        or preflight.activation_authorized is not False
        or preflight.side_effects_performed is not False
        or preflight.runtime_constructed is not False
        or preflight.database_opened is not False
        or preflight.network_started is not False
        or preflight.code_identity_verified is not True
        or preflight.schema_identity_verified is not True
        or preflight.config_identity_verified is not True
        or preflight.approval_verified is not True
    ):
        raise RunClaimError("C4_5A_PREFLIGHT_NOT_READY")
    if (
        approved.manifest_sha256 != expected_manifest_sha256
        or preflight.manifest_sha256 != expected_manifest_sha256
    ):
        raise RunClaimError("MANIFEST_DIGEST_BINDING_MISMATCH")
    if approved.run_id != expected_run_id or preflight.run_id != expected_run_id:
        raise RunClaimError("RUN_ID_BINDING_MISMATCH")
    if preflight.approval_id != approved.approval_id:
        raise RunClaimError("APPROVAL_ID_BINDING_MISMATCH")
    # Bind the claim directory to the exact test_root_parent approved in the
    # validated manifest. The caller cannot redirect a valid approval to an
    # unrelated safe directory.
    try:
        manifest_data = _read_json(
            Path(manifest_path), max_bytes=MAX_APPROVAL_BYTES * 4
        )
        manifest_parent = Path(
            str(manifest_data["test_root_parent"])
        ).absolute()
    except Exception as exc:
        raise RunClaimError("MANIFEST_CLAIM_PARENT_UNREADABLE") from exc
    parent = Path(approved_parent).absolute()
    if os.path.normcase(str(parent)) != os.path.normcase(str(manifest_parent)):
        raise RunClaimError("CLAIM_PARENT_MANIFEST_BINDING_MISMATCH")
    try:
        signed_payload = _read_json(
            Path(signed_approval_path), max_bytes=MAX_APPROVAL_BYTES
        )
    except Exception as exc:
        raise RunClaimError("SIGNED_APPROVAL_EVIDENCE_UNREADABLE") from exc
    try:
        signed_verified = authenticate_signed_approval(
            approval_payload=signed_payload,
            signature_b64url=signature_b64url,
            operator_id=approved.operator_id,
            trusted_operators=trusted_operators,
            expected_manifest_sha256=approved.manifest_sha256,
            expected_repository=expected_repository,
            expected_commit_sha=code_sha,
            expected_run_id=approved.run_id,
            expected_approval_id=approved.approval_id,
            validation_time_utc=datetime.now(timezone.utc),
        )
    except Exception as exc:
        raise RunClaimError("SIGNED_APPROVAL_AUTHENTICATION_FAILED") from exc
    if (
        not is_genuinely_authenticated_approval(signed_verified)
        or signed_verified.signed_payload_sha256 != approved.signed_payload_sha256
        or signed_verified.operator_id != approved.operator_id
        or signed_verified.manifest_sha256 != approved.manifest_sha256
        or signed_verified.repository != approved.repository
        or signed_verified.commit_sha != approved.commit_sha
        or signed_verified.run_id != approved.run_id
        or signed_verified.approval_id != approved.approval_id
        or signed_verified.approved_action != approved.approved_action
        or signed_verified.max_runs != approved.max_runs
    ):
        raise RunClaimError("SIGNED_APPROVAL_EVIDENCE_MISMATCH")
    if not _SHA.fullmatch(code_sha):
        raise RunClaimError("CODE_SHA_INVALID")
    for value in (approved.approval_id, approved.run_id, approved.operator_id):
        if not isinstance(value, str) or not _ID.fullmatch(value):
            raise RunClaimError("CLAIM_IDENTITY_INVALID")
    if not re.fullmatch(r"[0-9a-f]{64}", approved.manifest_sha256):
        raise RunClaimError("MANIFEST_DIGEST_INVALID")

    claim_identity = "\n".join((
        approved.approval_id, approved.manifest_sha256,
        approved.run_id, code_sha, approved.operator_id,
    )).encode("utf-8")
    claim_id = hashlib.sha256(claim_identity).hexdigest()
    try:
        _assert_existing_path_chain_has_no_links(
            parent, code="CLAIM_PARENT_LINKED"
        )
        if not parent.exists() or not parent.is_dir():
            raise RunClaimError("CLAIM_PARENT_NOT_DIRECTORY")
    except (OSError, ValueError) as exc:
        if isinstance(exc, RunClaimError):
            raise
        raise RunClaimError("CLAIM_PARENT_INVALID") from exc
    claim_path = parent / f".c4-5b-claim-{claim_id}.json"
    payload = {
        "schema": "C4-5B-RUN-CLAIM-1",
        "claim_id": claim_id,
        "approval_id": approved.approval_id,
        "manifest_sha256": approved.manifest_sha256,
        "run_id": approved.run_id,
        "code_sha": code_sha,
        "operator_id": approved.operator_id,
        "max_runs": 1,
        "state": "CONSUMED",
    }
    data = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")

    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    try:
        fd = os.open(claim_path, flags, 0o600)
    except FileExistsError as exc:
        raise RunClaimError("APPROVAL_ALREADY_CONSUMED_OR_CLAIM_EXISTS") from exc
    except OSError as exc:
        raise RunClaimError("CLAIM_CREATE_FAILED_OR_UNCERTAIN") from exc

    try:
        with os.fdopen(fd, "wb", closefd=True) as handle:
            written = handle.write(data)
            if written != len(data):
                raise RunClaimError("CLAIM_WRITE_INCOMPLETE_CONSUMED")
            handle.flush()
            os.fsync(handle.fileno())
    except BaseException as exc:
        # Preserve partial claim: an uncertain attempt still consumes approval.
        if isinstance(exc, RunClaimError):
            raise
        raise RunClaimError("CLAIM_WRITE_FAILED_CONSUMED") from exc

    return RunClaim(
        claim_id=claim_id, claim_path=claim_path,
        manifest_sha256=approved.manifest_sha256,
        approval_id=approved.approval_id, run_id=approved.run_id,
        code_sha=code_sha, operator_id=approved.operator_id,
    )
