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
from dataclasses import dataclass
from pathlib import Path

from ai_kiwoom_gateway.runtime.c4_5b_approval_auth import AuthenticatedApproval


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
) -> RunClaim:
    """Consume approval atomically before any runtime side effect.

    Caller MUST validate the complete approved_parent component chain and exact
    manifest/code identity before calling this function.
    """
    if not approved.authenticated or approved.max_runs != 1:
        raise RunClaimError("APPROVAL_NOT_AUTHENTICATED_SINGLE_USE")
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
    claim_path = Path(approved_parent) / f".c4-5b-claim-{claim_id}.json"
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
