from __future__ import annotations

import asyncio
import sqlite3
from datetime import datetime, timezone

import pytest

from ai_kiwoom_gateway.auth.models import AccessToken
from ai_kiwoom_gateway.collectors.realtime.base import BaseRealtimeCollector
from ai_kiwoom_gateway.collectors.realtime.models import (
    RealtimeEndpointSpec,
    RealtimeSubscription,
)
from ai_kiwoom_gateway.collectors.realtime.runner import RealtimeSubscriptionRunner
from ai_kiwoom_gateway.collectors.rest.base import BaseRestCollector
from ai_kiwoom_gateway.collectors.rest.models import CollectorRequest, EndpointSpec
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime
from ai_kiwoom_gateway.runtime.storage_ingestion import StorageIngestionConfig
from ai_kiwoom_gateway.runtime.synthetic_application import (
    RealtimeRunnerSpec,
    RestCollectorSpec,
    build_synthetic_application,
)
from ai_kiwoom_gateway.transport.fake_realtime import FakeRealtimeTransport
from ai_kiwoom_gateway.transport.fake_transport import FakeRestTransport


def _config(tmp_path, session_id: str) -> StorageIngestionConfig:
    return StorageIngestionConfig(
        database_path=tmp_path / "c4-4.sqlite3",
        schema_path="04_Core/storage/schema_v0.1.sql",
        realtime_root=tmp_path / "segments",
        session_id=session_id,
        gateway_version="0.1.0-c4-4-synthetic",
        config_hash="c4-4-synthetic-only",
        host_instance_id="pytest-c4-4",
        queue_maxsize=8,
        sequence_range_size=8,
    )


class _SyntheticTokenManager:
    def __init__(self) -> None:
        self.calls = 0

    async def get_valid_token(self) -> AccessToken:
        self.calls += 1
        return AccessToken(
            token="synthetic-only",
            token_type="Bearer",
            expires_at=datetime(2099, 1, 1, tzinfo=timezone.utc),
        )


def _rest_endpoint(source: str, execution_enabled: bool) -> EndpointSpec:
    assert execution_enabled is False
    return EndpointSpec(
        source_endpoint=source,
        api_id="c4-4-synthetic",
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
        api_path="/synthetic/fake-realtime",
        enabled=True,
        read_only=True,
        verification="SPEC_VERIFIED",
        asset_class="KOREAN_EQUITY",
        source_time_fid="20",
        event_type="SYNTHETIC_TRADE",
    )


def _request() -> CollectorRequest:
    return CollectorRequest(
        request_id="c4-4-rest",
        source_endpoint="c4-4-synthetic-rest",
        capture_reason="C4_4_SYNTHETIC_TEST",
        request_context={"symbol": "005930"},
        body={"symbol": "005930"},
        created_at=datetime.now(timezone.utc),
        symbol="005930",
    )


async def _unused_submit(_capture):
    raise AssertionError("Runtime must replace the placeholder submitter before use")


async def _fake_token() -> str:
    return "synthetic-realtime-token"


def _build_composition(tmp_path, *, session_id="c4-4-session"):
    rest_transport = FakeRestTransport()
    # The scheduled request and the explicit on-demand request each consume
    # one independently queued fake response.
    for price in ("100000", "100100"):
        rest_transport.enqueue_response(
            body_bytes=(
                '{"output":{"symbol":"005930","price":"' + price + '"}}'
            ).encode("utf-8")
        )
    token_manager = _SyntheticTokenManager()
    rest_collector = BaseRestCollector(
        base_url="https://synthetic.invalid",
        collector_id="c4-4-rest",
        session_id=session_id,
        timeout_sec=1.0,
        token_manager=token_manager,  # type: ignore[arg-type]
        transport=rest_transport,
        storage_writer=object(),
        endpoint_resolver=_rest_endpoint,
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
        collector_id="c4-4-realtime",
        session_id=session_id,
        storage_submitter=_unused_submit,
        endpoint_resolver=_realtime_endpoint,
        execution_enabled=False,
    )
    realtime_runner = RealtimeSubscriptionRunner(
        transport=realtime_transport,
        collector=realtime_collector,
        token_provider=_fake_token,
        max_reconnect_attempts=0,
    )
    composition = build_synthetic_application(
        _config(tmp_path, session_id),
        rest_specs=(
            RestCollectorSpec(
                collector=rest_collector,
                schedule_id="c4-4-rest-schedule",
                request_factory=_request,
                interval_sec=3600,
            ),
        ),
        realtime_specs=(
            RealtimeRunnerSpec(
                name="c4-4-realtime-runner",
                runner=realtime_runner,
                subscription=RealtimeSubscription(
                    subscription_id="c4-4-subscription",
                    symbols=("005930",),
                    source_endpoints=("0B",),
                ),
                max_frames=1,
            ),
        ),
    )
    return composition, rest_transport, realtime_transport, token_manager


@pytest.mark.asyncio
async def test_c4_4_synthetic_lifecycle_finalizes_only_temporary_storage(tmp_path):
    composition, rest_transport, realtime_transport, token_manager = (
        _build_composition(tmp_path)
    )

    # Composition construction must remain inert.
    assert composition.runtime.state == "NEW"
    assert composition.host.state == "NEW"
    assert rest_transport.requests == []
    assert realtime_transport.connect_calls == []
    assert token_manager.calls == 0
    assert not (tmp_path / "c4-4.sqlite3").exists()

    await composition.start()
    assert composition.runtime.state == "RUNNING"
    assert composition.host.state == "RUNNING"
    assert composition.rest_scheduler is not None

    await composition.rest_scheduler.wait_for_first_submission(
        "c4-4-rest-schedule", timeout=2
    )
    result = await asyncio.wait_for(composition.rest_scheduler.get_result(), timeout=2)
    assert result.status == "COMPLETED"
    assert result.value.status == "PERSISTED"

    ack = await composition.host.collect_rest(composition.rest_collectors[0], _request())
    assert ack.status == "PERSISTED"
    assert len(rest_transport.requests) == 2

    for _ in range(100):
        if composition.host.runner_states.get("c4-4-realtime-runner") == "DONE":
            break
        await asyncio.sleep(0)
    assert composition.host.runner_states["c4-4-realtime-runner"] == "DONE"
    assert len(realtime_transport.connect_calls) == 1
    assert token_manager.calls == 2

    await composition.stop(notes="C4-4 synthetic lifecycle integration")
    # stop() is idempotent after successful close.
    await composition.stop(notes="C4-4 repeated stop")
    assert composition.host.state == "CLOSED"
    assert composition.runtime.state == "CLOSED"
    assert composition.host.active_operations == 0

    # Verify through a separate SQLite reader after Runtime closed its connection.
    connection = sqlite3.connect(str(tmp_path / "c4-4.sqlite3"))
    try:
        session = connection.execute(
            "SELECT status FROM capture_session WHERE session_id = ?",
            ("c4-4-session",),
        ).fetchone()
        assert session == ("CLOSED",)
        captures = connection.execute(
            "SELECT COUNT(*) FROM raw_capture WHERE session_id = ?",
            ("c4-4-session",),
        ).fetchone()
        assert captures == (2,)
        segments = connection.execute(
            "SELECT event_count, status FROM raw_segment WHERE session_id = ?",
            ("c4-4-session",),
        ).fetchall()
        assert len(segments) == 1
        assert segments[0][0] == 1
        assert segments[0][1] == "CLOSED"
    finally:
        connection.close()


@pytest.mark.asyncio
async def test_c4_4_host_stop_drains_accepted_operation_and_rejects_new_intake(tmp_path):
    from ai_kiwoom_gateway.errors import StorageError
    from ai_kiwoom_gateway.runtime.storage_ingestion import StorageIngestionRuntime
    from ai_kiwoom_gateway.runtime.storage_ingestion_host import StorageIngestionHost

    runtime = StorageIngestionRuntime(_config(tmp_path, "c4-4-drain"))
    host = StorageIngestionHost(runtime)
    await host.start()

    admitted = asyncio.Event()
    release = asyncio.Event()

    async def accepted_operation():
        admitted.set()
        await release.wait()
        return "drained"

    operation = asyncio.create_task(host.run_operation(accepted_operation))
    await asyncio.wait_for(admitted.wait(), timeout=1)

    stopping = asyncio.create_task(host.stop(notes="C4-4 drain test"))
    for _ in range(100):
        if host.state == "STOPPING":
            break
        await asyncio.sleep(0)
    assert host.state == "STOPPING"
    assert host.active_operations == 1
    with pytest.raises(StorageError, match="not accepting operations"):
        await host.run_operation(accepted_operation)

    release.set()
    assert await asyncio.wait_for(operation, timeout=2) == "drained"
    await asyncio.wait_for(stopping, timeout=2)
    assert host.state == "CLOSED"
    assert runtime.state == "CLOSED"
    assert host.active_operations == 0


@pytest.mark.asyncio
async def test_c4_4_storage_shutdown_does_not_mutate_consumer_runtime(tmp_path):
    from ai_kiwoom_gateway.runtime.storage_ingestion import StorageIngestionRuntime
    from ai_kiwoom_gateway.runtime.storage_ingestion_host import StorageIngestionHost

    consumer = ConsumerRuntime()
    runtime = StorageIngestionRuntime(_config(tmp_path, "c4-4-consumer-isolation"))
    host = StorageIngestionHost(runtime)

    await host.start()
    try:
        assert consumer is not None
        assert not hasattr(host, "_consumer")
        assert not hasattr(host, "_consumer_runtime")
        assert runtime.state == "RUNNING"
    finally:
        await host.stop(notes="C4-4 Consumer isolation")

    assert host.state == "CLOSED"
    assert runtime.state == "CLOSED"
    # Consumer remains usable and independent after Storage Host shutdown.
    assert await consumer.ingest_event({
        "event_type": "FUTURES_TRADE_PRINT",
        "symbol": "A016C000",
        "market": "KRX",
        "source_time": "2026-09-24T10:00:01+09:00",
        "received_at": "2026-09-24T10:00:01+09:00",
        "payload": {
            "trade": {
                "current_price_native_signed": "+100",
                "signed_trade_quantity_contract": 2,
            },
            "market": {
                "cumulative_volume_contract": 100,
                "cumulative_turnover_native": "1000",
            },
            "position": {
                "open_interest_contract": 500,
                "open_interest_previous_day_change_contract": 5,
            },
            "basis": {},
            "price_sign_semantics": "VERIFIED_DIRECTION_PREFIX",
        },
        "data_quality": "VERIFIED",
        "quality_report": {
            "gate_action": "ACCEPT",
            "continuity_status": "CONTIGUOUS",
        },
        "lineage": {"store_sequence": 1},
    }) is True
    assert consumer.futures_context("A016C000")["quote"]["last"] == 100.0
