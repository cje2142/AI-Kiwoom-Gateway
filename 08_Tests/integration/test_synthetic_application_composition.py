from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import pytest

from ai_kiwoom_gateway.auth.models import AccessToken
from ai_kiwoom_gateway.collectors.realtime.base import BaseRealtimeCollector
from ai_kiwoom_gateway.collectors.realtime.models import RealtimeEndpointSpec, RealtimeSubscription
from ai_kiwoom_gateway.collectors.realtime.runner import RealtimeSubscriptionRunner
from ai_kiwoom_gateway.collectors.rest.base import BaseRestCollector
from ai_kiwoom_gateway.collectors.rest.models import CollectorRequest, EndpointSpec
from ai_kiwoom_gateway.runtime.storage_ingestion import StorageIngestionConfig
from ai_kiwoom_gateway.runtime.synthetic_application import (
    RealtimeRunnerSpec,
    RestCollectorSpec,
    build_synthetic_application,
)
from ai_kiwoom_gateway.transport.fake_realtime import FakeRealtimeTransport
from ai_kiwoom_gateway.transport.fake_transport import FakeRestTransport


def _config(tmp_path, session_id="c2-session"):
    return StorageIngestionConfig(
        database_path=tmp_path / "c2.sqlite3",
        schema_path="04_Core/storage/schema_v0.1.sql",
        realtime_root=tmp_path / "segments",
        session_id=session_id,
        gateway_version="0.1.0-c2",
        config_hash="synthetic-c2",
        host_instance_id="pytest-c2",
        queue_maxsize=8,
        sequence_range_size=8,
    )


class FakeTokenManager:
    def __init__(self):
        self.calls = 0

    async def get_valid_token(self):
        self.calls += 1
        return AccessToken(
            token="synthetic",
            token_type="Bearer",
            expires_at=datetime(2099, 1, 1, tzinfo=timezone.utc),
        )


def _endpoint(source: str, execution_enabled: bool) -> EndpointSpec:
    assert execution_enabled is False
    return EndpointSpec(
        source_endpoint=source,
        api_id="synthetic-api",
        http_path="/synthetic/read-only",
        http_method="POST",
        enabled=True,
        read_only=True,
        verification="SYNTHETIC_ONLY",
        request_context_allowlist=("symbol",),
        asset_class="SYNTHETIC",
    )


def _realtime_endpoint(source: str) -> RealtimeEndpointSpec:
    return RealtimeEndpointSpec(
        source_endpoint=source,
        api_path="/synthetic/websocket",
        enabled=True,
        read_only=True,
        verification="SPEC_VERIFIED",
        asset_class="KOREAN_EQUITY",
        source_time_fid="20",
        event_type="SYNTHETIC_TRADE",
    )


def _request() -> CollectorRequest:
    return CollectorRequest(
        request_id="c2-rest-request",
        source_endpoint="synthetic-rest",
        capture_reason="SYNTHETIC_TEST",
        request_context={"symbol": "005930"},
        body={"symbol": "005930"},
        created_at=datetime.now(timezone.utc),
        symbol="005930",
    )


@pytest.mark.asyncio
async def test_factory_injects_one_writer_and_routes_fake_rest_and_realtime(tmp_path):
    session_id = "c2-session"
    rest_transport = FakeRestTransport()
    rest_transport.enqueue_response(
        body_bytes=b'{"output":{"symbol":"005930","price":"100000"}}'
    )
    rest_transport.enqueue_response(
        body_bytes=b'{"output":{"symbol":"005930","price":"100100"}}'
    )
    rest_token_manager = FakeTokenManager()
    rest_collector = BaseRestCollector(
        base_url="https://synthetic.invalid",
        collector_id="c2-rest",
        session_id=session_id,
        timeout_sec=1.0,
        token_manager=rest_token_manager,  # type: ignore[arg-type]
        transport=rest_transport,
        storage_writer=object(),  # replaced before Host starts any schedule
        endpoint_resolver=_endpoint,
        execution_enabled=False,
    )

    realtime_transport = FakeRealtimeTransport()
    realtime_transport.enqueue({
        "trnm": "REAL",
        "data": [{
            "type": "0B",
            "item": "005930",
            "values": {"20": "100001", "15": "+1"},
        }],
    })
    realtime_collector = BaseRealtimeCollector(
        collector_id="c2-realtime",
        session_id=session_id,
        storage_submitter=_noop_submit,
        endpoint_resolver=_realtime_endpoint,
        execution_enabled=False,
    )
    realtime_runner = RealtimeSubscriptionRunner(
        transport=realtime_transport,
        collector=realtime_collector,
        token_provider=_fake_token,
        max_reconnect_attempts=0,
    )
    subscription = RealtimeSubscription(
        subscription_id="c2-subscription",
        symbols=("005930",),
        source_endpoints=("0B",),
    )

    composition = build_synthetic_application(
        _config(tmp_path, session_id),
        rest_specs=(
            RestCollectorSpec(
                collector=rest_collector,
                schedule_id="c2-rest",
                request_factory=_request,
                interval_sec=3600,
            ),
        ),
        realtime_specs=(
            RealtimeRunnerSpec(
                name="c2-realtime",
                runner=realtime_runner,
                subscription=subscription,
                max_frames=1,
            ),
        ),
    )

    # Construction is inert: no token, REST request or WebSocket connection.
    assert composition.runtime.state == "NEW"
    assert tuple(binding.runner for binding in composition.host._runners) == (realtime_runner,)
    assert composition.host._runners[0].run is not realtime_runner.run
    assert not rest_transport.requests
    assert not realtime_transport.connect_calls
    assert rest_token_manager.calls == 0

    await composition.start()
    try:
        assert rest_collector._storage_writer is composition.runtime.writer
        assert realtime_collector._storage_submitter == composition.runtime.writer.submit

        # Initial scheduled REST request is admitted through Host's gate.
        await composition.rest_scheduler.wait_for_first_submission(
            "c2-rest", timeout=1
        )
        scheduled_result = await asyncio.wait_for(
            composition.rest_scheduler.get_result(), timeout=1
        )
        assert scheduled_result.status == "COMPLETED"
        assert scheduled_result.value.status == "PERSISTED"
        scheduled_sequence = scheduled_result.value.store_sequence

        # Direct on-demand REST collection uses the same Collector and Writer.
        rest_ack = await composition.host.collect_rest(rest_collector, _request())
        assert rest_ack.status == "PERSISTED"
        assert rest_ack.store_sequence > scheduled_sequence
        rest_sequence = rest_ack.store_sequence

        # The Host owns the subscription Runner and its Fake WebSocket transport.
        for _ in range(100):
            if composition.host.runner_states.get("c2-realtime") == "DONE":
                break
            await asyncio.sleep(0)
        assert composition.host.runner_states["c2-realtime"] == "DONE"
        assert len(rest_transport.requests) == 2
        assert len(realtime_transport.connect_calls) == 1
        assert len(realtime_transport.sent) == 1
        assert rest_token_manager.calls == 2

        rows = composition.runtime.store.connection.execute(
            "SELECT capture_type, store_sequence FROM raw_capture ORDER BY store_sequence"
        ).fetchall()
        rest_sequences = [r["store_sequence"] for r in rows]
        assert [(r["capture_type"]) for r in rows] == [
            "RAW_REST_RESPONSE",
            "RAW_REST_RESPONSE",
        ]
        assert set(rest_sequences) == {scheduled_sequence, rest_sequence}
        segments = composition.runtime.store.list_raw_segments(session_id)
        assert len(segments) == 1
        realtime_sequence = segments[0]["first_store_sequence"]
        assert segments[0]["last_store_sequence"] == realtime_sequence
        assert segments[0]["status"] == "OPEN"

        # REST Scheduler and Realtime Runner start concurrently; assert the
        # global sequence has no duplicates or gaps, not a fixed source order.
        assert sorted([*rest_sequences, realtime_sequence]) == [1, 2, 3]
    finally:
        await composition.stop(notes="synthetic C2 test")

    assert composition.host.state == "CLOSED"
    assert composition.runtime.state == "CLOSED"
    assert composition.runtime.state == "CLOSED"


async def _noop_submit(capture):
    raise AssertionError("Runtime must replace the initial submitter before use")


async def _fake_token():
    return "synthetic-realtime-token"


@pytest.mark.asyncio
async def test_factory_rejects_duplicate_ids_before_runtime_construction(tmp_path):
    class InvalidRuntime:
        def __init__(self, *_args, **_kwargs):
            raise AssertionError("invalid composition must fail before Runtime construction")

    class Rest:
        _collector_id = "same"
        async def collect(self, request):
            return None

    rest = Rest()
    with pytest.raises(ValueError, match="REST collector ids must be unique"):
        build_synthetic_application(
            _config(tmp_path),
            rest_specs=(
                RestCollectorSpec(rest, "first", _request, 10),
                RestCollectorSpec(rest, "second", _request, 20),
            ),
            runtime_factory=InvalidRuntime,
        )

    class Runner:
        def __init__(self):
            self._collector = BaseRealtimeCollector(
                collector_id="rt",
                session_id="c2-session",
                storage_submitter=_noop_submit,
            )
        async def run(self, **kwargs):
            return None
        async def close(self):
            return None

    with pytest.raises(ValueError, match="Realtime runner names must be unique"):
        build_synthetic_application(
            _config(tmp_path),
            realtime_specs=(
                RealtimeRunnerSpec("duplicate", Runner(), RealtimeSubscription("a", ("005930",), ("0B",))),
                RealtimeRunnerSpec("duplicate", Runner(), RealtimeSubscription("b", ("000660",), ("0B",))),
            ),
            runtime_factory=InvalidRuntime,
        )


@pytest.mark.asyncio
async def test_factory_rejects_non_base_realtime_collector_before_runtime(tmp_path):
    class InvalidRuntime:
        def __init__(self, *_args, **_kwargs):
            raise AssertionError("Runtime must not be created")

    class InvalidRunner:
        _collector = object()

        async def run(self, **kwargs):
            return None

        async def close(self):
            return None

    with pytest.raises(TypeError, match="BaseRealtimeCollector"):
        build_synthetic_application(
            _config(tmp_path),
            realtime_specs=(
                RealtimeRunnerSpec(
                    "invalid",
                    InvalidRunner(),
                    RealtimeSubscription("s", ("005930",), ("0B",)),
                ),
            ),
            runtime_factory=InvalidRuntime,
        )
