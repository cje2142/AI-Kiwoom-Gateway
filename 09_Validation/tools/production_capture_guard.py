"""Fail-closed request budget and single-use guard helpers for offline validation.

This module is not wired into the Production capture runner yet. It is the
reviewed building block for a later isolated integration and must pass offline
tests before any Production capture is authorized.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


class RequestBudgetExceeded(RuntimeError):
    """Raised before a request would exceed the configured HTTP request budget."""


class OneUseGuardError(RuntimeError):
    """Raised when a one-use guard cannot be safely consumed."""


class TotalRequestBudget:
    """Count every outbound HTTP attempt, including OAuth token requests."""

    def __init__(self, max_requests: int) -> None:
        if isinstance(max_requests, bool) or not isinstance(max_requests, int) or max_requests < 1:
            raise ValueError("max_requests must be a positive integer")
        self.max_requests = max_requests
        self.attempts = 0

    def before_request(self, request_label: str) -> None:
        if not isinstance(request_label, str) or not request_label.strip():
            raise ValueError("request_label must be non-empty")
        if self.attempts >= self.max_requests:
            raise RequestBudgetExceeded(
                f"outbound HTTP request budget exhausted before {request_label}"
            )
        # Charge before network I/O so failed attempts and token endpoints count.
        self.attempts += 1


def consume_one_use_guard(path: str | Path, *, run_id: str, max_requests: int) -> dict[str, Any]:
    """Atomically create a fresh guard with O_EXCL semantics; never reuse a path.

    The caller must choose a new guard path for each authorized capture. The
    function deliberately refuses any pre-existing file and writes only
    non-secret metadata. It does not decide whether Production access is
    authorized; that approval must happen independently.
    """
    guard = Path(path)
    if not isinstance(run_id, str) or not run_id.strip():
        raise OneUseGuardError("run_id must be non-empty")
    if isinstance(max_requests, bool) or not isinstance(max_requests, int) or max_requests < 1:
        raise OneUseGuardError("max_requests must be a positive integer")
    guard.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": 1,
        "run_id": run_id,
        "max_total_http_requests": max_requests,
        "state": "CONSUMED",
    }
    encoded = (json.dumps(payload, sort_keys=True) + "\n").encode("utf-8")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    try:
        fd = os.open(str(guard), flags, 0o600)
    except FileExistsError as exc:
        raise OneUseGuardError("guard already exists; refusing reuse") from exc
    except OSError as exc:
        raise OneUseGuardError("could not atomically create guard") from exc
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        # Keep the created guard in place after any write failure. Never make a
        # possibly consumed guard reusable by deleting it during recovery.
        raise
    return payload
