"""Fail-closed request budget, read-only allowlist, and one-use guard for Issue #22."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from ai_kiwoom_gateway.transport.protocol import RestTransport

PRODUCTION_HOST = "api.kiwoom.com"
TOKEN_PATH = "/oauth2/token"
ALLOWED_DATA_PATHS = {
    "ka90005": "/api/dostk/mrkcond",
    "ka20001": "/api/dostk/sect",
    "ka10051": "/api/dostk/sect",
}


class RequestBudgetExceeded(RuntimeError):
    """Raised before a request would exceed the configured hard budget."""


class OneUseGuardError(RuntimeError):
    """Raised when a one-use guard cannot be safely consumed."""


class CaptureAbortError(RuntimeError):
    """Sanitized fail-closed request error; never contains payloads or credentials."""

    def __init__(self, reason_code: str) -> None:
        self.reason_code = reason_code
        super().__init__(reason_code)


class TotalRequestBudget:
    """Count every outbound attempt, including failed requests and token issuance."""

    def __init__(self, max_requests: int = 7) -> None:
        if isinstance(max_requests, bool) or not isinstance(max_requests, int) or max_requests != 7:
            raise ValueError("Issue #22 one-shot total budget must be exactly 7 (1 token + at most 6 data)")
        self.max_requests = max_requests
        self.attempts = 0

    def before_request(self, label: str) -> None:
        if not isinstance(label, str) or not label:
            raise ValueError("request label required")
        if self.attempts >= self.max_requests:
            raise RequestBudgetExceeded("TOTAL_REQUEST_BUDGET_EXHAUSTED")
        self.attempts += 1


class FailClosedReadOnlyTransport:
    """Allow only one OAuth token attempt and six allowlisted market calls maximum.

    Any non-200 response aborts immediately. Failed transport attempts count against
    the shared total budget and propagate to the caller; no retry is performed.
    """

    def __init__(self, delegate: RestTransport, budget: TotalRequestBudget) -> None:
        self._delegate = delegate
        self._budget = budget
        self.token_attempts = 0
        self.market_attempts = 0

    async def request(self, request):  # TransportRequest / TransportResponse protocol
        parsed = urlsplit(request.url)
        if parsed.scheme != "https" or parsed.hostname != PRODUCTION_HOST:
            raise CaptureAbortError("ENDPOINT_HOST_OR_SCHEME_NOT_ALLOWED")
        if parsed.username is not None or parsed.password is not None or parsed.query or parsed.fragment:
            raise CaptureAbortError("ENDPOINT_URL_COMPONENT_NOT_ALLOWED")
        if request.method.upper() != "POST":
            raise CaptureAbortError("HTTP_METHOD_NOT_ALLOWED")

        if parsed.path == TOKEN_PATH and request.request_id == "oauth-token":
            if self.token_attempts >= 1:
                raise CaptureAbortError("TOKEN_REQUEST_LIMIT_EXCEEDED")
            request_kind = "TOKEN"
        else:
            api_id = str(request.headers.get("api-id", ""))
            expected_path = ALLOWED_DATA_PATHS.get(api_id)
            if expected_path is None or parsed.path != expected_path:
                raise CaptureAbortError("MARKET_ENDPOINT_NOT_ALLOWLISTED")
            if self.market_attempts >= 6:
                raise CaptureAbortError("MARKET_REQUEST_LIMIT_EXCEEDED")
            request_kind = "MARKET"

        # Reserve the shared slot before network I/O. Failed calls still consume it.
        self._budget.before_request(request_kind)
        if request_kind == "TOKEN":
            self.token_attempts += 1
        else:
            self.market_attempts += 1

        response = await self._delegate.request(request)
        if response.http_status != 200:
            raise CaptureAbortError(f"HTTP_STATUS_{int(response.http_status)}")
        return response

    async def aclose(self) -> None:
        close = getattr(self._delegate, "aclose", None)
        if close is not None:
            await close()


def consume_one_use_guard(path: str | Path, *, run_id: str) -> dict[str, Any]:
    """Atomically create a new guard before any output initialization or network I/O."""
    guard = Path(path)
    if not isinstance(run_id, str) or not run_id.strip():
        raise OneUseGuardError("RUN_ID_REQUIRED")
    guard.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": 1,
        "run_id": run_id,
        "max_total_http_requests": 7,
        "max_market_data_requests": 6,
        "max_token_requests": 1,
        "state": "CONSUMED",
    }
    encoded = (json.dumps(payload, sort_keys=True) + "\n").encode("utf-8")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    try:
        fd = os.open(str(guard), flags, 0o600)
    except FileExistsError as exc:
        raise OneUseGuardError("GUARD_ALREADY_EXISTS_REFUSE_REUSE") from exc
    except OSError as exc:
        raise OneUseGuardError("GUARD_CREATE_FAILED") from exc
    with os.fdopen(fd, "wb") as stream:
        stream.write(encoded)
        stream.flush()
        os.fsync(stream.fileno())
    return payload
