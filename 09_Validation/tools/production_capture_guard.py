"""Fail-closed request budget and single-use guard helpers for validation.

The budget wrapper counts outbound transport attempts before network I/O.
Production capture integration remains opt-in and requires an explicit total
request cap plus a new one-use guard path.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from ai_kiwoom_gateway.transport.models import TransportRequest, TransportResponse
from ai_kiwoom_gateway.transport.protocol import RestTransport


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
        self.attempts += 1


class BudgetedRestTransport:
    """Apply a shared request budget before delegating each transport attempt.

    The delegate used by the capture runner is HttpxRestTransport with the
    default httpx AsyncClient settings (redirect following is disabled).
    Any retry implemented above or below this wrapper must also pass through
    this wrapper to be counted.
    """

    def __init__(self, delegate: RestTransport, budget: TotalRequestBudget) -> None:
        self._delegate = delegate
        self._budget = budget

    async def request(self, request: TransportRequest) -> TransportResponse:
        self._budget.before_request(request.request_id or request.method)
        return await self._delegate.request(request)

    async def aclose(self) -> None:
        close = getattr(self._delegate, "aclose", None)
        if close is not None:
            await close()


def consume_one_use_guard(path: str | Path, *, run_id: str, max_requests: int) -> dict[str, Any]:
    """Atomically create a fresh guard with O_EXCL semantics; never reuse a path."""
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
    with os.fdopen(fd, "wb") as stream:
        stream.write(encoded)
        stream.flush()
        os.fsync(stream.fileno())
    return payload
