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
from datetime import datetime, timezone
from dataclasses import dataclass
from pathlib import Path

from ai_kiwoom_gateway.runtime.c4_5b_approval_auth import (
    AuthenticatedApproval, is_genuinely_authenticated_approval,
)
from ai_kiwoom_gateway.runtime.c4_5b_approval_auth import canonical_approval_payload
from ai_kiwoom_gateway.runtime.c4_5a_manifest_validator import _read_json, MAX_APPROVAL_BYTES
from ai_kiwoom_gateway.runtime.c4_5a_manifest_validator import (
    validate_manifest_files,
    _assert_existing_path_chain_has_no_links,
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
    signed_approval = {
        "schema": "C4-5B-SIGNED-APPROVAL-1",
        "operator_id": approved.operator_id,
        "manifest_sha256": approved.manifest_sha256,
        "repository": approved.repository,
        "commit_sha": approved.commit_sha,
        "run_id": approved.run_id,
        "approval_id": approved.approval_id,
        "approved_action": approved.approved_action,
        "max_runs": approved.max_runs,
    }
    try:
        legacy_approval = _read_json(Path(approval_path), max_bytes=MAX_APPROVAL_BYTES)
    except Exception as exc:
        raise RunClaimError("APPROVAL_EVIDENCE_UNREADABLE") from exc
    if (
        legacy_approval.get("schema") != "C4-5B-SIGNED-APPROVAL-1"
        or legacy_approval.get("operator_id") != approved.operator_id
        or legacy_approval.get("manifest_sha256") != approved.manifest_sha256
        or legacy_approval.get("repository") != approved.repository
        or legacy_approval.get("commit_sha") != approved.commit_sha
        or legacy_approval.get("run_id") != approved.run_id
        or legacy_approval.get("approval_id") != approved.approval_id
        or legacy_approval.get("approved_action") != approved.approved_action
        or legacy_approval.get("max_runs") != approved.max_runs
    ):
        raise RunClaimError("SIGNED_APPROVAL_FILE_BINDING_MISMATCH")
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
    parent = Path(approved_parent).absolute()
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
