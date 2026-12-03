from __future__ import annotations

import asyncio
import sqlite3
from datetime import datetime, timezone

import pytest

from ai_kiwoom_gateway.auth.models import AccessToken
from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.collectors.realtime.base import BaseRealtimeCollector
from ai_kiwoom_gateway.collectors.realtime.models import RealtimeSubscription
from ai_kiwoom_gateway.collectors.realtime.runner import RealtimeSubscriptionRunner
from ai_kiwoom_gateway.collectors.rest.base import BaseRestCollector
from ai_kiwoom_gateway.collectors.rest.models import CollectorRequest, EndpointSpec
from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.runtime.storage_ingestion import StorageIngestionConfig
from ai_kiwoom_gateway.runtime.synthetic_application import (
    RealtimeRunnerSpec,
    RestCollectorSpec,
    build_synthetic_application,
)
from ai_kiwoom_gateway.transport.fake_realtime import FakeRealtimeTransport
from ai_kiwoom_gateway.transport.fake_transport import FakeRestTransport


def _storage_config(tmp_path, session_id="synthetic-app-session"):
    return StorageIngestionConfig(
        database_path=tmp_path / "synthetic-app.sqlite3",
        schema_path="04_Core/storage/schema_v0_1.sql",
        realtime_root=tmp_path / "raw-segments",
        session_id=session_id,
        gateway_version="0.1.0-c2-test",
        config_hash="c2-synthetic",
        host_instance_id="pytest-c2",
        queue_maxsize=8,
        sequence_range_size=8,
    )


class FakeTokenIssuer:
    async def issue_token(self):
        return AccessToken(
            token="synthetic-token",
            token_type="Bearer",
            expires_at=datetime(2099, 1, 1, tzinfo=timezone.utc),
        )


class FakeTokenManager:
    def __init__(self):
        self.issuer = FakeTokenIssuer()
        self.calls = 0

    async def get_valid_token(self):
        self.calls += 1
        return await self.issuer.issue_token()


def _rest_endpoint(source_endpoint: str, execution_enabled: bool) -> EndpointSpec:
    assert execution_enabled is False
    return EndpointSpec(
        source_endpoint=source_endpoint,
        api_id="synthetic-rest",
        http_path="/synthetic/read-only",
        http_method="POST",
        enabled=True,
        read_only=True,
        verification="SYNTHETIC_ONLY",
        request_context_allowlist=("symbol",),
        asset_class="SYNTHETIC",
    )


def _make_capture(session_id: str) -> PendingRawCapture:
    now = datetime.now(timezone.utc)
    return PendingRawCapture(
        capture_id="c2-realtime-capture",
        session_id=session_id,
        collector_id="c2-realtime",
        collector_sequence=1,
        source="KIWOOM",
        source_channel="KIWOOM_REALTIME",
        source_endpoint="0B",
        transport="WEBSOCKET",
        capture_type="RAW_REALTIME_EVENT",
        asset_class="KOREAN_EQUITY",
        market="KR",
        symbol="005930",
        request_id=None,
        subscription_id="c2-subscription",
        source_time_raw="100001",
        source_time=None,
        source_time_quality="RAW_ONLY",
        received_at=now,
        capture_completed_at=now,
        capture_fidelity="WIRE_EXACT",
        request_context={},
        payload_encoding="UTF8_TEXT",
        payload_raw=b'{"synthetic":true}',
        payload_sha256="0" * 64,
        payload_size_bytes=len(b'{"synthetic":true}'),
        transport_status="SYNTHETIC",
        validation={},
        metadata={},
    )


@pytest.mark.asyncio
async def test_factory_composes_rest_and_realtime_through_one_storage_writer(tmp_path):
    session_id = "c2-composed-session"
    rest_transport = FakeRestTransport()
    rest_transport.enqueue_response(
        http_status=200,
        body_bytes=b'{"output":{"symbol":"005930","price":"100000"}}',
    )
    token_manager = FakeTokenManager()
    rest_collector = BaseRestCollector(
        base_url="https://synthetic.invalid",
        collector_id="c2-rest",
        session_id=session_id,
        timeout_sec=1.0,
        token_manager=token_manager,  # type: ignore[arg-type]
        transport=rest_transport,
        storage_writer=object(),  # replaced by StorageIngestionRuntime
        endpoint_resolver=_rest_endpoint,
        execution_enabled=False,
    )

    realtime_transport = FakeRealtimeTransport()
    realtime_transport.enqueue(
        {
            "trnm": "REAL",
            "data": [{
                "type": "0B",
                "item": "005930",
                "values": {"20": "100001", "15": "+1"},
            }],
        }
    )
    realtime_collector = BaseRealtimeCollector(
        collector_id="c2-realtime",
        session_id=session_id,
        storage_submitter=lambda capture: asyncio.sleep(0),
        execution_enabled=False,
    )
    async def token_provider():
        return "synthetic-realtime-token"

    realtime_runner = RealtimeSubscriptionRunner(
        transport=realtime_transport,
        collector=realtime_collector,
        token_provider=token_provider,
        max_reconnect_attempts=0,
    )
    subscription = RealtimeSubscription(
        subscription_id="c2-subscription",
        symbols=("005930",),
        source_endpoints=("0B",),
    )

    composition = build_synthetic_application(
        _storage_config(tmp_path, session_id),
        rest_specs=(
            RestCollectorSpec(
                collector=rest_collector,
                schedule_id="c2-rest-schedule",
                request_factory=lambda: CollectorRequest(
                    request_id="c2-rest-request",
                    source_endpoint="synthetic-rest",
                    capture_reason="SYNTHETIC_TEST",
                    request_context={"symbol": "005930"},
                    body={"symbol": "005930"},
                    created_at=datetime.now(timezone.utc),
                    symbol="005930",
                ),
                interval_sec=3600,
            ),
        ),
        realtime_specs=(
            RealtimeRunnerSpec(
                name="c2-realtime-runner",
                runner=realtime_runner,
                subscription=subscription,
                max_frames=1,
            ),
        ),
    )

    assert composition.runtime.state == "NEW"
    assert not rest_transport.requests
    assert not realtime_transport.connect_calls
    assert token_manager.calls == 0

    await composition.host.start()
    try:
        assert rest_collector._storage_writer is composition.runtime.writer
        assert (
            realtime_collector._storage_submitter
            == composition.runtime.writer.submit
        )
        assert composition.host.state == "RUNNING"

        rest_ack = await composition.host.collect_rest(
            rest_collector,
            composition.rest_collectors[0]._raw_builder and
            composition.rest_scheduler._schedules[0].request_factory(),
        )
        assert rest_ack.status == "PERSISTED"
        assert rest_ack.store_sequence == 1

        # Runner is Host-owned; wait until it has completed its one fake frame.
        for _ in range(100):
            if composition.host.runner_states.get("c2-realtime-runner") == "DONE":
                break
            await asyncio.sleep(0)
        assert composition.host.runner_states["c2-realtime-runner"] == "DONE"
        assert realtime_transport.connect_calls
        assert len(realtime_transport.sent) == 1
        assert token_manager.calls == 1

        rows = composition.runtime.store.connection.execute(
            "SELECT capture_type, store_sequence FROM raw_capture ORDER BY store_sequence"
        ).fetchall()
        assert [(row["capture_type"], row["store_sequence"]) for row in rows] == [
            ("RAW_REST_RESPONSE", 1),
            ("RAW_REALTIME_EVENT", 2),
        ]
    finally:
        await composition.host.stop(notes="synthetic C2 integration test")

    assert composition.host.state == "CLOSED"
    assert composition.runtime.state == "CLOSED"


@pytest.mark.asyncio
async def test_factory_rejects_duplicate_runner_and_rest_ids_before_storage_open(tmp_path):
    class InvalidRuntime:
        def __init__(self, *_args, **_kwargs):
            raise AssertionError("runtime must not be constructed for invalid plan")

    class Rest:
        _collector_id = "duplicate"
        async def collect(self, request):
            return None

    class RunnerCollector:
        _storage_submitter = None

    class Runner:
        def __init__(self):
            self._collector = RunnerCollector()
        async def run(self, **kwargs):
            await asyncio.Event().wait()
        async def close(self):
            return None

    rest = Rest()
    duplicate_runner_specs = (
        RealtimeRunnerSpec("same", Runner(), RealtimeSubscription("a", ("005930",), ("0B",))),
        RealtimeRunnerSpec("same", Runner(), RealtimeSubscription("b", ("000660",), ("0B",))),
    )

    with pytest.raises(ValueError, match="Realtime runner names must be unique"):
        build_synthetic_application(
            _storage_config(tmp_path),
            rest_specs=(
                RestCollectorSpec(rest, "one", lambda: {}, 10),
                RestCollectorSpec(rest, "two", lambda: {}, 20),
            ),
            realtime_specs=duplicate_runner_specs,
            runtime_factory=InvalidRuntime,
        )


@pytest.mark.asyncio
async def test_factory_rejects_missing_realtime_injection_point(tmp_path):
    class Runner:
        def __init__(self):
            self._collector = object()
        async def run(self, **kwargs):
            return None
        async def close(self):
            return None

    with pytest.raises(TypeError, match="BaseRealtimeCollector"):
        build_synthetic_application(
            _storage_config(tmp_path),
            realtime_specs=(
                RealtimeRunnerSpec(
                    "invalid",
                    Runner(),
                    RealtimeSubscription("s", ("005930",), ("0B",)),
                ),
            ),
        )
