from __future__ import annotations

import asyncio
import hashlib
import json
from datetime import datetime, timedelta, timezone
import pytest

from ai_kiwoom_gateway.consumer.bounded_market_capture_feed import (
    BoundedReadOnlyTransport,
    acquire_run_lock,
    release_run_lock,
    enforce_hourly_cooldown,
    persist_run_state,
    FeedSafetyError,
    TOKEN_PATH,
    FEED_ROOT,
    safe_db_path,
    validate_limits,
    validate_capture_row,
    finalize_feed_run,
    _write_json_atomically,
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
    ("candidate_request", "reason"),
    [
        (_request(get_endpoint("ka20001").http_path, host="example.invalid"), "BLOCKED_NON_APPROVED_OR_NON_TLS_HOST"),
        (_request(get_endpoint("ka20001").http_path, scheme="http"), "BLOCKED_NON_APPROVED_OR_NON_TLS_HOST"),
        (_request("/v1/accounts", host="api.kiwoom.com"), "BLOCKED_NON_MARKET_ENDPOINT"),
        (_request(get_endpoint("ka20001").http_path, method="GET"), "BLOCKED_NON_POST_REQUEST"),
    ],
)
def test_budgeted_transport_blocks_host_method_and_non_market_route(candidate_request, reason) -> None:
    delegate = FakeTransport()
    transport = BoundedReadOnlyTransport(
        delegate, max_data_requests=6, max_token_requests=1
    )

    async def run():
        with pytest.raises(FeedSafetyError, match=reason):
            await transport.request(candidate_request)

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


def _row(payload: dict, *, received_at: datetime | str | None = None):
    payload_bytes = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    stamp = received_at if received_at is not None else datetime.now(timezone.utc)
    if isinstance(stamp, datetime):
        stamp = stamp.isoformat()
    return {
        "payload_raw": payload_bytes,
        "payload_size_bytes": len(payload_bytes),
        "payload_sha256": hashlib.sha256(payload_bytes).hexdigest(),
        "received_at": stamp,
    }


def test_persisted_row_validator_accepts_fresh_integral_monotonic_provider_row() -> None:
    now = datetime.now(timezone.utc)
    evidence = validate_capture_row(
        _row({"return_code": 0, "result": "synthetic"}, received_at=now),
        sequence=10,
        last_sequence=9,
        max_capture_age_sec=30,
        now_utc=now,
    )
    assert evidence["return_code"] == 0
    assert 0 <= evidence["age_sec"] <= 1
    assert evidence["payload_size_bytes"] > 0


@pytest.mark.parametrize(
    ("mutator", "reason"),
    [
        (
            lambda row: row.update({"payload_size_bytes": row["payload_size_bytes"] + 1}),
            "PAYLOAD_SIZE_MISMATCH",
        ),
        (
            lambda row: row.update({"payload_sha256": "0" * 64}),
            "PAYLOAD_SHA256_MISMATCH",
        ),
    ],
)
def test_persisted_row_validator_rejects_size_and_hash_mismatch(mutator, reason) -> None:
    row = _row({"return_code": 0})
    mutator(row)
    with pytest.raises(FeedSafetyError, match=reason):
        validate_capture_row(
            row,
            sequence=1,
            last_sequence=None,
            max_capture_age_sec=30,
        )


def test_persisted_row_validator_rejects_stale_naive_and_future_timestamps() -> None:
    now = datetime.now(timezone.utc)
    cases = [
        (now - timedelta(seconds=31), "FRESHNESS_GATE_REJECTED"),
        ((now - timedelta(seconds=1)).replace(tzinfo=None).isoformat(), "INVALID_RECEIVED_AT"),
        (now + timedelta(seconds=10), "FRESHNESS_GATE_REJECTED"),
    ]
    for received_at, reason in cases:
        with pytest.raises(FeedSafetyError, match=reason):
            validate_capture_row(
                _row({"return_code": 0}, received_at=received_at),
                sequence=1,
                last_sequence=None,
                max_capture_age_sec=30,
                now_utc=now,
            )


def test_persisted_row_validator_rejects_non_monotonic_sequence_and_provider_error() -> None:
    row = _row({"return_code": 0})
    with pytest.raises(FeedSafetyError, match="NON_MONOTONIC_STORE_SEQUENCE"):
        validate_capture_row(
            row,
            sequence=5,
            last_sequence=5,
            max_capture_age_sec=30,
        )
    with pytest.raises(FeedSafetyError, match="PROVIDER_RETURN_CODE_NONZERO_OR_INVALID"):
        validate_capture_row(
            _row({"return_code": 123}),
            sequence=6,
            last_sequence=5,
            max_capture_age_sec=30,
        )


def test_exclusive_run_lock_prevents_parallel_feed_runs_and_preserves_other_lock(tmp_path) -> None:
    lock_path = tmp_path / "feed.lock"
    acquire_run_lock("owner-A", lock_path)
    assert lock_path.exists()

    with pytest.raises(FeedSafetyError, match="FEED_LOCK_EXISTS"):
        acquire_run_lock("owner-B", lock_path)

    with pytest.raises(FeedSafetyError, match="OWNERSHIP_MISMATCH"):
        release_run_lock("owner-B", lock_path)
    assert lock_path.exists()

    release_run_lock("owner-A", lock_path)
    assert not lock_path.exists()


def test_successful_pass_cooldown_is_ten_minutes_only_with_verified_manifest(tmp_path) -> None:
    state_path = tmp_path / "feed-state.json"
    finished = datetime(2026, 10, 22, 8, 0, tzinfo=timezone.utc)
    run_id = "synthetic-run"
    persist_run_state(
        state_path=state_path,
        run_id=run_id,
        finished_at=finished,
        status="BOUNDED_FEED_PASS",
        data_requests=6,
        token_requests=1,
    )
    manifest_dir = tmp_path / "manifests"
    manifest_dir.mkdir()
    captures = [
        {"market": market, "endpoint": endpoint, "status": "PERSISTED", "return_code": 0}
        for market, endpoint in [
            ("KOSPI", "ka90005"), ("KOSPI", "ka20001"), ("KOSPI", "ka10051"),
            ("KOSDAQ", "ka90005"), ("KOSDAQ", "ka20001"), ("KOSDAQ", "ka10051"),
        ]
    ]
    manifest = {
        "run_id": run_id,
        "status": "BOUNDED_FEED_PASS",
        "data_requests": 6,
        "token_requests": 1,
        "completed_passes": 1,
        "cleanup_errors": [],
        "finalization_errors": [],
        "passes": [{"status": "PASS", "captures": captures}],
    }
    (manifest_dir / "issue22-feed-synthetic-manifest.json").write_text(
        json.dumps(manifest), encoding="utf-8"
    )
    lock_path = tmp_path / "feed.lock"

    with pytest.raises(FeedSafetyError, match="FEED_SUCCESS_COOLDOWN_ACTIVE"):
        enforce_hourly_cooldown(
            state_path,
            now_utc=finished + timedelta(seconds=599),
            manifest_dir=manifest_dir,
            lock_path=lock_path,
        )

    result = enforce_hourly_cooldown(
        state_path,
        now_utc=finished + timedelta(seconds=600),
        manifest_dir=manifest_dir,
        lock_path=lock_path,
    )
    assert result == 600


def test_nonpass_run_retains_full_hour_cooldown(tmp_path) -> None:
    state_path = tmp_path / "feed-state-failed.json"
    finished = datetime(2026, 10, 22, 8, 0, tzinfo=timezone.utc)
    persist_run_state(
        state_path=state_path,
        run_id="failed-run",
        finished_at=finished,
        status="BOUNDED_FEED_ABORTED",
        data_requests=2,
        token_requests=1,
    )
    with pytest.raises(FeedSafetyError, match="FEED_HOURLY_COOLDOWN_ACTIVE"):
        enforce_hourly_cooldown(
            state_path,
            now_utc=finished + timedelta(seconds=3599),
            manifest_dir=tmp_path / "missing-manifests",
            lock_path=tmp_path / "feed.lock",
        )
    assert enforce_hourly_cooldown(
        state_path,
        now_utc=finished + timedelta(seconds=3600),
        manifest_dir=tmp_path / "missing-manifests",
        lock_path=tmp_path / "feed.lock",
    ) == 3600


def test_successful_pass_with_incomplete_manifest_does_not_shorten_cooldown(tmp_path) -> None:
    state_path = tmp_path / "feed-state.json"
    finished = datetime(2026, 10, 22, 8, 0, tzinfo=timezone.utc)
    persist_run_state(
        state_path=state_path,
        run_id="synthetic-run",
        finished_at=finished,
        status="BOUNDED_FEED_PASS",
        data_requests=6,
        token_requests=1,
    )
    manifest_dir = tmp_path / "manifests"
    manifest_dir.mkdir()
    manifest = {
        "run_id": "synthetic-run", "status": "BOUNDED_FEED_PASS",
        "data_requests": 6, "token_requests": 1, "completed_passes": 1,
        "cleanup_errors": [], "finalization_errors": [],
        "passes": [{"status": "PASS", "captures": []}],
    }
    (manifest_dir / "issue22-feed-synthetic-manifest.json").write_text(
        json.dumps(manifest), encoding="utf-8"
    )
    with pytest.raises(FeedSafetyError, match="FEED_PASS_EVIDENCE_INCOMPLETE"):
        enforce_hourly_cooldown(
            state_path,
            now_utc=finished + timedelta(seconds=600),
            manifest_dir=manifest_dir,
            lock_path=tmp_path / "feed.lock",
        )


def test_active_or_stale_lock_blocks_short_cooldown(tmp_path) -> None:
    state_path = tmp_path / "feed-state.json"
    finished = datetime(2026, 10, 22, 8, 0, tzinfo=timezone.utc)
    persist_run_state(
        state_path=state_path, run_id="synthetic-run", finished_at=finished,
        status="BOUNDED_FEED_PASS", data_requests=6, token_requests=1,
    )
    lock_path = tmp_path / "feed.lock"
    lock_path.write_text('{"run_id":"unknown","pid":123,"created_at_utc":"2026-10-22T08:00:00+00:00"}', encoding="utf-8")
    with pytest.raises(FeedSafetyError, match="FEED_LOCK_EXISTS_ACTIVE_OR_STALE"):
        enforce_hourly_cooldown(
            state_path, now_utc=finished + timedelta(seconds=3600),
            manifest_dir=tmp_path / "missing-manifests", lock_path=lock_path,
        )


def test_hourly_cooldown_fails_closed_on_invalid_state(tmp_path) -> None:
    state_path = tmp_path / "bad-state.json"
    state_path.write_text("not-json", encoding="utf-8")
    with pytest.raises(FeedSafetyError, match="FEED_RUN_STATE_INVALID"):
        enforce_hourly_cooldown(state_path)


def test_cleanup_close_errors_are_classified_without_claiming_success() -> None:
    """Cleanup and finalization failures must be represented as non-PASS outcomes."""
    import inspect
    from ai_kiwoom_gateway.consumer import bounded_market_capture_feed as module

    run_source = inspect.getsource(module.run_feed)
    finalizer_source = inspect.getsource(module.finalize_feed_run)
    assert 'cleanup_errors.append("WRITER_STOP_FAILED")' in run_source
    assert 'cleanup_errors.append("TRANSPORT_CLOSE_FAILED")' in run_source
    assert 'cleanup_errors.append("STORE_CLOSE_FAILED")' in run_source
    assert '"cleanup_errors": cleanup_errors' in run_source
    assert 'abort("RUN_STATE_WRITE_FAILED")' in finalizer_source
    assert '"FINALIZATION_PENDING"' in finalizer_source
    assert 'best_effort_write_abort()' in finalizer_source


def _finalization_inputs(tmp_path, target_status="BOUNDED_FEED_PASS", target_error_code=None):
    return {
        "manifest_path": tmp_path / "run-manifest.json",
        "manifest": {
            "run_id": "synthetic-finalize-run",
            "session_id": "synthetic-finalize-session",
            "status": target_status,
            "error_code": target_error_code,
            "cleanup_errors": [],
            "passes": [],
        },
        "run_id": "synthetic-finalize-run",
        "finished_at": datetime.now(timezone.utc),
        "target_status": target_status,
        "target_error_code": target_error_code,
        "data_requests": 6,
        "token_requests": 1,
        "lock_owned": True,
        "state_path": tmp_path / "state.json",
        "lock_path": tmp_path / "feed.lock",
    }


def test_atomic_manifest_writer_leaves_only_complete_json(tmp_path) -> None:
    manifest_path = tmp_path / "manifest.json"
    _write_json_atomically(manifest_path, {"status": "FINALIZATION_PENDING", "run_id": "r1"})
    assert json.loads(manifest_path.read_text(encoding="utf-8")) == {
        "status": "FINALIZATION_PENDING",
        "run_id": "r1",
    }
    assert list(tmp_path.iterdir()) == [manifest_path]


def test_successful_finalization_writes_pass_manifest_before_pass_state(tmp_path) -> None:
    inputs = _finalization_inputs(tmp_path)
    events = []

    def manifest_writer(path, manifest):
        events.append(("manifest", str(manifest["status"])))

    def state_writer(**kwargs):
        events.append(("state", str(kwargs["status"])))

    def lock_releaser(run_id, lock_path):
        events.append(("lock", "released"))

    status, error_code, exit_code = finalize_feed_run(
        **inputs,
        manifest_writer=manifest_writer,
        state_writer=state_writer,
        lock_releaser=lock_releaser,
    )

    assert status == "BOUNDED_FEED_PASS"
    assert error_code is None
    assert exit_code == 0
    assert events == [
        ("manifest", "FINALIZATION_PENDING"),
        ("state", "FINALIZATION_PENDING"),
        ("lock", "released"),
        ("manifest", "BOUNDED_FEED_PASS"),
        ("state", "BOUNDED_FEED_PASS"),
    ]


def test_final_manifest_write_failure_never_persists_pass_run_state(tmp_path) -> None:
    inputs = _finalization_inputs(tmp_path)
    manifest_statuses = []
    attempted_states = []
    durable_states = []
    released = []

    def manifest_writer(path, manifest):
        status = str(manifest["status"])
        manifest_statuses.append(status)
        if status == "BOUNDED_FEED_PASS":
            raise OSError("injected final manifest write failure")

    def state_writer(**kwargs):
        status = str(kwargs["status"])
        attempted_states.append(status)
        durable_states.append(status)

    def lock_releaser(run_id, lock_path):
        released.append((run_id, lock_path))

    status, error_code, exit_code = finalize_feed_run(
        **inputs,
        manifest_writer=manifest_writer,
        state_writer=state_writer,
        lock_releaser=lock_releaser,
    )

    assert status == "BOUNDED_FEED_ABORTED"
    assert error_code == "MANIFEST_WRITE_FAILED"
    assert exit_code != 0
    assert "BOUNDED_FEED_PASS" not in durable_states
    assert durable_states == ["FINALIZATION_PENDING", "BOUNDED_FEED_ABORTED"]
    assert manifest_statuses == [
        "FINALIZATION_PENDING",
        "BOUNDED_FEED_PASS",
        "BOUNDED_FEED_ABORTED",
    ]
    assert len(released) == 1


def test_final_run_state_write_failure_cannot_leave_durable_pass(tmp_path) -> None:
    inputs = _finalization_inputs(tmp_path)
    manifest_statuses = []
    attempted_states = []
    durable_states = []
    released = []

    def manifest_writer(path, manifest):
        manifest_statuses.append(str(manifest["status"]))

    def state_writer(**kwargs):
        status = str(kwargs["status"])
        attempted_states.append(status)
        if status == "BOUNDED_FEED_PASS":
            raise OSError("injected run-state replacement failure")
        durable_states.append(status)

    def lock_releaser(run_id, lock_path):
        released.append((run_id, lock_path))

    status, error_code, exit_code = finalize_feed_run(
        **inputs,
        manifest_writer=manifest_writer,
        state_writer=state_writer,
        lock_releaser=lock_releaser,
    )

    assert status == "BOUNDED_FEED_ABORTED"
    assert error_code == "RUN_STATE_WRITE_FAILED"
    assert exit_code != 0
    assert attempted_states == [
        "FINALIZATION_PENDING",
        "BOUNDED_FEED_PASS",
        "BOUNDED_FEED_ABORTED",
    ]
    assert durable_states == ["FINALIZATION_PENDING", "BOUNDED_FEED_ABORTED"]
    assert manifest_statuses == [
        "FINALIZATION_PENDING",
        "BOUNDED_FEED_PASS",
        "BOUNDED_FEED_ABORTED",
    ]
    assert len(released) == 1


def test_initial_manifest_failure_retains_lock_and_never_saves_pass(tmp_path) -> None:
    inputs = _finalization_inputs(tmp_path)
    manifest_statuses = []
    durable_states = []
    released = []

    def manifest_writer(path, manifest):
        status = str(manifest["status"])
        manifest_statuses.append(status)
        if status == "FINALIZATION_PENDING":
            raise OSError("injected initial manifest failure")

    def state_writer(**kwargs):
        durable_states.append(str(kwargs["status"]))

    def lock_releaser(run_id, lock_path):
        released.append((run_id, lock_path))

    status, error_code, exit_code = finalize_feed_run(
        **inputs,
        manifest_writer=manifest_writer,
        state_writer=state_writer,
        lock_releaser=lock_releaser,
    )

    assert status == "BOUNDED_FEED_ABORTED"
    assert error_code == "MANIFEST_WRITE_FAILED"
    assert exit_code != 0
    assert "BOUNDED_FEED_PASS" not in durable_states
    assert durable_states == ["BOUNDED_FEED_ABORTED"]
    assert manifest_statuses == ["FINALIZATION_PENDING", "BOUNDED_FEED_ABORTED"]
    assert released == []


def test_lock_release_failure_never_records_pass_state(tmp_path) -> None:
    inputs = _finalization_inputs(tmp_path)
    manifest_statuses = []
    durable_states = []

    def manifest_writer(path, manifest):
        manifest_statuses.append(str(manifest["status"]))

    def state_writer(**kwargs):
        durable_states.append(str(kwargs["status"]))

    def lock_releaser(run_id, lock_path):
        raise OSError("injected lock release failure")

    status, error_code, exit_code = finalize_feed_run(
        **inputs,
        manifest_writer=manifest_writer,
        state_writer=state_writer,
        lock_releaser=lock_releaser,
    )

    assert status == "BOUNDED_FEED_ABORTED"
    assert error_code == "RUN_LOCK_RELEASE_FAILED"
    assert exit_code != 0
    assert "BOUNDED_FEED_PASS" not in durable_states
    assert durable_states == ["FINALIZATION_PENDING", "BOUNDED_FEED_ABORTED"]
    assert manifest_statuses == [
        "FINALIZATION_PENDING",
        "BOUNDED_FEED_ABORTED",
    ]


def test_finalization_pending_state_never_ages_out_of_fail_closed_gate(tmp_path) -> None:
    state_path = tmp_path / "feed-state-pending.json"
    finished = datetime(2026, 10, 20, 8, 0, tzinfo=timezone.utc)
    persist_run_state(
        state_path=state_path,
        run_id="synthetic-incomplete-finalization",
        finished_at=finished,
        status="FINALIZATION_PENDING",
        data_requests=6,
        token_requests=1,
    )
    with pytest.raises(FeedSafetyError, match="FEED_FINALIZATION_INCOMPLETE"):
        enforce_hourly_cooldown(
            state_path,
            now_utc=finished + timedelta(days=10),
        )
