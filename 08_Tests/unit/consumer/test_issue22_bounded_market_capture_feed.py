from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import pytest

from ai_kiwoom_gateway.consumer.bounded_market_capture_feed import (
    BoundedReadOnlyTransport,
    FeedSafetyError,
    TOKEN_PATH,
    FEED_ROOT,
    safe_db_path,
    validate_limits,
)
from ai_kiwoom_gateway.collectors.rest.endpoint_registry import get_endpoint
from ai_kiwoom_gateway.transport.models import TransportRequest, TransportResponse


class FakeTransport:
    def __init__(self, http_status=200):
        self.requests = []
        self.closed = False
        self.http_status = http_status

    async def request(self, request):
        self.requests.append(request)
        now = datetime.now(timezone.utc)
        return TransportResponse(
            request_id=request.request_id,
            http_status=self.http_status,
            headers={},
            body_bytes=b"{}",
            received_at=now,
            completed_at=now,
        )

    async def aclose(self):
        self.closed = True


def _request(path: str, *, host: str = "api.kiwoom.com", method: str = "POST", scheme: str = "https"):
    return TransportRequest(
        request_id="synthetic-test-request",
        method=method,
        url=f"{scheme}://{host}{path}",
        headers={},
        body=b"{}",
        timeout_sec=1,
    )


def test_budgeted_transport_counts_data_attempts_and_blocks_over_budget() -> None:
    delegate = FakeTransport()
    path = get_endpoint("ka20001").http_path
    transport = BoundedReadOnlyTransport(
        delegate, max_data_requests=1, max_token_requests=1
    )

    async def run():
        await transport.request(_request(path))
        with pytest.raises(FeedSafetyError, match="DATA_REQUEST_BUDGET_EXHAUSTED"):
            await transport.request(_request(path))

    asyncio.run(run())
    assert transport.data_requests == 1
    assert transport.token_requests == 0
    assert len(delegate.requests) == 1


def test_budgeted_transport_separately_enforces_token_budget() -> None:
    delegate = FakeTransport()
    transport = BoundedReadOnlyTransport(
        delegate, max_data_requests=6, max_token_requests=1
    )

    async def run():
        await transport.request(_request(TOKEN_PATH))
        with pytest.raises(FeedSafetyError, match="TOKEN_REQUEST_BUDGET_EXHAUSTED"):
            await transport.request(_request(TOKEN_PATH))

    asyncio.run(run())
    assert transport.token_requests == 1
    assert transport.data_requests == 0
    assert len(delegate.requests) == 1


@pytest.mark.parametrize(
    ("request", "reason"),
    [
        (_request(get_endpoint("ka20001").http_path, host="example.invalid"), "BLOCKED_NON_APPROVED_OR_NON_TLS_HOST"),
        (_request(get_endpoint("ka20001").http_path, scheme="http"), "BLOCKED_NON_APPROVED_OR_NON_TLS_HOST"),
        (_request("/v1/accounts", host="api.kiwoom.com"), "BLOCKED_NON_MARKET_ENDPOINT"),
        (_request(get_endpoint("ka20001").http_path, method="GET"), "BLOCKED_NON_POST_REQUEST"),
    ],
)
def test_budgeted_transport_blocks_host_method_and_non_market_route(request, reason) -> None:
    delegate = FakeTransport()
    transport = BoundedReadOnlyTransport(
        delegate, max_data_requests=6, max_token_requests=1
    )

    async def run():
        with pytest.raises(FeedSafetyError, match=reason):
            await transport.request(request)

    asyncio.run(run())
    assert delegate.requests == []
    assert transport.data_requests == 0
    assert transport.token_requests == 0


def test_limit_validation_accepts_bounded_run() -> None:
    validate_limits(
        max_passes=2,
        interval_sec=241,
        max_data_requests_per_hour=90,
        max_token_requests_total=2,
        max_runtime_sec=600,
    )


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(max_passes=0, interval_sec=60, max_data_requests_per_hour=6, max_token_requests_total=1, max_runtime_sec=60),
        dict(max_passes=2, interval_sec=60, max_data_requests_per_hour=11, max_token_requests_total=1, max_runtime_sec=120),
        dict(max_passes=1, interval_sec=60, max_data_requests_per_hour=6, max_token_requests_total=0, max_runtime_sec=60),
        dict(max_passes=2, interval_sec=60, max_data_requests_per_hour=90, max_token_requests_total=1, max_runtime_sec=600),
        dict(max_passes=2, interval_sec=241, max_data_requests_per_hour=90, max_token_requests_total=1, max_runtime_sec=241),
        dict(max_passes=1, interval_sec=60, max_data_requests_per_hour=6, max_token_requests_total=1, max_runtime_sec=60, max_capture_age_sec=301),
        dict(max_passes=1, interval_sec=60, max_data_requests_per_hour=6, max_token_requests_total=1, max_runtime_sec=60, max_capture_age_sec=0),
    ],
)
def test_limit_validation_rejects_unbounded_or_inconsistent_budget(kwargs) -> None:
    with pytest.raises(FeedSafetyError):
        validate_limits(**kwargs)


def test_database_path_must_be_inside_dedicated_feed_directory(tmp_path) -> None:
    candidate = FEED_ROOT / "synthetic-test" / "feed.sqlite3"
    assert safe_db_path(str(candidate)) == candidate.resolve()
    with pytest.raises(FeedSafetyError, match="dedicated issue22"):
        safe_db_path(str(tmp_path / "old-runtime.sqlite3"))


def test_transport_close_is_forwarded() -> None:
    delegate = FakeTransport()
    transport = BoundedReadOnlyTransport(
        delegate, max_data_requests=6, max_token_requests=1
    )
    asyncio.run(transport.aclose())
    assert delegate.closed


def test_budgeted_transport_stops_on_http_429_without_retry() -> None:
    delegate = FakeTransport(http_status=429)
    path = get_endpoint("ka20001").http_path
    transport = BoundedReadOnlyTransport(
        delegate, max_data_requests=6, max_token_requests=1
    )

    async def run():
        with pytest.raises(FeedSafetyError, match="HTTP_STATUS_429_STOP"):
            await transport.request(_request(path))

    asyncio.run(run())
    assert transport.data_requests == 1
    assert len(delegate.requests) == 1


def test_existing_feed_schema_validation_is_read_only(tmp_path) -> None:
    import sqlite3
    from ai_kiwoom_gateway.consumer.bounded_market_capture_feed import (
        SCHEMA_PATH,
        validate_existing_schema,
    )
    from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore

    db = tmp_path / "schema-validation.sqlite3"
    store = SQLiteStore.open(db)
    store.initialize_schema(SCHEMA_PATH)
    store.close()

    before = db.stat().st_size
    validate_existing_schema(db)
    after = db.stat().st_size
    assert after == before

    connection = sqlite3.connect(db)
    try:
        tables = {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert {"schema_meta", "sequence_allocator", "capture_session", "raw_capture"}.issubset(tables)
    finally:
        connection.close()
