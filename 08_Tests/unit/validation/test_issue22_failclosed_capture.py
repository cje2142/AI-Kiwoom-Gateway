from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_REPO / "09_Validation" / "tools"))

from production_capture_guard import (  # noqa: E402
    CaptureAbortError,
    FailClosedReadOnlyTransport,
    OneUseGuardError,
    RequestBudgetExceeded,
    TotalRequestBudget,
    consume_one_use_guard,
)
from ai_kiwoom_gateway.transport.models import TransportRequest, TransportResponse  # noqa: E402


class FakeTransport:
    def __init__(self, statuses: list[int] | None = None) -> None:
        self.statuses = list(statuses or [])
        self.calls: list[str] = []

    async def request(self, request: TransportRequest) -> TransportResponse:
        self.calls.append(request.request_id)
        status = self.statuses.pop(0) if self.statuses else 200
        now = datetime.now(timezone.utc)
        return TransportResponse(
            request_id=request.request_id,
            http_status=status,
            headers={},
            body_bytes=b"{}",
            received_at=now,
            completed_at=now,
        )

    async def aclose(self) -> None:
        return None


def token_request() -> TransportRequest:
    return TransportRequest(
        request_id="oauth-token",
        method="POST",
        url="https://api.kiwoom.com/oauth2/token",
    )


def market_request(endpoint: str = "ka90005") -> TransportRequest:
    path = {
        "ka90005": "/api/dostk/mrkcond",
        "ka20001": "/api/dostk/sect",
        "ka10051": "/api/dostk/sect",
    }[endpoint]
    return TransportRequest(
        request_id=f"local-test-{endpoint}",
        method="POST",
        url=f"https://api.kiwoom.com{path}",
        headers={"api-id": endpoint},
        body=b"{}",
    )


def test_total_budget_is_fixed_to_seven_total_attempts() -> None:
    budget = TotalRequestBudget(7)
    for index in range(7):
        budget.before_request(f"attempt-{index}")
    with pytest.raises(RequestBudgetExceeded):
        budget.before_request("attempt-8")
    assert budget.attempts == 7
    for invalid in (0, 6, 8, -1, True, 7.0):
        with pytest.raises(ValueError):
            TotalRequestBudget(invalid)


def test_guard_contains_only_non_secret_budget_metadata_and_refuses_reuse(tmp_path: Path) -> None:
    guard = tmp_path / "run.consumed"
    payload = consume_one_use_guard(guard, run_id="unit-test-run")
    assert payload == json.loads(guard.read_text(encoding="utf-8"))
    assert payload["max_total_http_requests"] == 7
    assert payload["max_market_data_requests"] == 6
    assert payload["max_token_requests"] == 1
    assert "secret" not in guard.read_text(encoding="utf-8").lower()
    before = guard.read_bytes()
    with pytest.raises(OneUseGuardError):
        consume_one_use_guard(guard, run_id="attempt-two")
    assert guard.read_bytes() == before


def test_success_allows_one_token_and_six_market_calls_only() -> None:
    delegate = FakeTransport()
    budget = TotalRequestBudget(7)
    transport = FailClosedReadOnlyTransport(delegate, budget)

    async def run_all() -> None:
        await transport.request(token_request())
        endpoints = ["ka90005", "ka20001", "ka10051", "ka90005", "ka20001", "ka10051"]
        for endpoint in endpoints:
            await transport.request(market_request(endpoint))
        with pytest.raises(CaptureAbortError, match="MARKET_REQUEST_LIMIT_EXCEEDED"):
            await transport.request(market_request("ka90005"))
        with pytest.raises(CaptureAbortError, match="TOKEN_REQUEST_LIMIT_EXCEEDED"):
            await transport.request(token_request())

    asyncio.run(run_all())
    assert len(delegate.calls) == 7
    assert budget.attempts == 7
    assert transport.token_attempts == 1
    assert transport.market_attempts == 6


def test_http_429_aborts_before_any_next_market_request() -> None:
    delegate = FakeTransport(statuses=[429])
    budget = TotalRequestBudget(7)
    transport = FailClosedReadOnlyTransport(delegate, budget)

    async def run_one() -> None:
        with pytest.raises(CaptureAbortError, match="HTTP_STATUS_429"):
            await transport.request(market_request("ka90005"))
        # The caller does not retry and transport rejects any non-200 immediately.
    asyncio.run(run_one())
    assert len(delegate.calls) == 1
    assert budget.attempts == 1


def test_timeout_transport_exception_consumes_budget_and_propagates() -> None:
    class TimeoutTransport(FakeTransport):
        async def request(self, request: TransportRequest) -> TransportResponse:
            self.calls.append(request.request_id)
            raise TimeoutError("synthetic timeout message must not be logged by runner")

    delegate = TimeoutTransport()
    budget = TotalRequestBudget(7)
    transport = FailClosedReadOnlyTransport(delegate, budget)

    async def run_one() -> None:
        with pytest.raises(TimeoutError):
            await transport.request(market_request("ka90005"))

    asyncio.run(run_one())
    assert delegate.calls == ["local-test-ka90005"]
    assert budget.attempts == 1
    assert transport.market_attempts == 1


def test_rejects_unapproved_url_before_network() -> None:
    delegate = FakeTransport()
    transport = FailClosedReadOnlyTransport(delegate, TotalRequestBudget(7))
    invalid = TransportRequest(
        request_id="not-allowed",
        method="POST",
        url="https://example.invalid/api/dostk/mrkcond",
        headers={"api-id": "ka90005"},
    )

    async def run_one() -> None:
        with pytest.raises(CaptureAbortError, match="ENDPOINT_HOST_OR_SCHEME_NOT_ALLOWED"):
            await transport.request(invalid)

    asyncio.run(run_one())
    assert delegate.calls == []


def test_capture_age_gate_accepts_only_timezone_aware_age_within_300_seconds() -> None:
    import capture_market_snapshot_production_readonly_failclosed as capture_runner

    now = datetime(2026, 10, 23, 0, 0, 0, tzinfo=timezone.utc)
    fresh = (now.timestamp() - 299.5)
    received_at = datetime.fromtimestamp(fresh, timezone.utc).isoformat()
    assert 299.4 < capture_runner._capture_age_seconds(received_at, now) <= 300

    naive = "2026-10-23T00:00:00"
    assert capture_runner._capture_age_seconds(naive, now) is None
    assert capture_runner._capture_age_seconds("not-a-timestamp", now) is None


def test_capture_age_gate_rejects_stale_and_future_timestamp() -> None:
    import capture_market_snapshot_production_readonly_failclosed as capture_runner

    now = datetime(2026, 10, 23, 0, 0, 0, tzinfo=timezone.utc)
    stale = datetime.fromtimestamp(now.timestamp() - 301, timezone.utc).isoformat()
    future = datetime.fromtimestamp(now.timestamp() + 1, timezone.utc).isoformat()
    assert capture_runner._capture_age_seconds(stale, now) > 300
    assert capture_runner._capture_age_seconds(future, now) < 0
