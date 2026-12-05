from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from pathlib import Path

import pytest

from ai_kiwoom_gateway.auth.models import AccessToken
from ai_kiwoom_gateway.collectors.rest.models import EndpointSpec
from ai_kiwoom_gateway.collectors.realtime.base import BaseRealtimeCollector
from ai_kiwoom_gateway.collectors.openapi_futures import OpenApiFuturesCollector
from ai_kiwoom_gateway.collectors.realtime.models import RealtimeSubscription
from ai_kiwoom_gateway.collectors.realtime.runner import RealtimeSubscriptionRunner
from ai_kiwoom_gateway.collectors.rest.base import BaseRestCollector
from ai_kiwoom_gateway.collectors.rest.models import CollectorRequest
from ai_kiwoom_gateway.runtime.storage_ingestion import StorageIngestionConfig
from ai_kiwoom_gateway.runtime.storage_ingestion_host import StorageRunnerBinding
from ai_kiwoom_gateway.runtime.synthetic_application import (
    SyntheticApplicationInputs,
    SyntheticOpenApiFuturesInput,
    SyntheticRealtimeInput,
    SyntheticRestInput,
    SyntheticOpenApiPollingLoop,
    compose_synthetic_application,
)
from ai_kiwoom_gateway.storage.models import StorageAck
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore
from ai_kiwoom_gateway.transport.fake_realtime import FakeRealtimeTransport
from ai_kiwoom_gateway.transport.models import TransportResponse


def _config(tmp_path: Path, session_id: str) -> StorageIngestionConfig:
    root = Path(__file__).resolve().parents[2]
    return StorageIngestionConfig(
        database_path=tmp_path / f"{session_id}.sqlite3",
        schema_path=root / "04_Core" / "storage" / "schema_v0.2.sql",
        realtime_root=tmp_path / "segments",
        session_id=session_id,
        gateway_version="0.1.0-synthetic",
        config_hash=f"synthetic-{session_id}",
        host_instance_id="synthetic-host",
        schema_version="0.2",
        openapi_source_identity="synthetic-adapter",
        queue_maxsize=8,
        sequence_range_size=8,
    )



def _seed_openapi_cursor(tmp_path: Path, session_id: str, collector_id: str) -> None:
    root = Path(__file__).resolve().parents[2]
    db_path = tmp_path / f"{session_id}.sqlite3"
    store = SQLiteStore.open(db_path)
    try:
        store.initialize_schema(
            root / "04_Core" / "storage" / "schema_v0.2.sql",
            expected_version="0.2",
        )
        store.initialize_source_cursor_checkpoint(
            source_identity="synthetic-adapter",
            collector_id=collector_id,
            initial_sequence=0,
        )
    finally:
        store.close()


class FakeTokenManager:
    def __init__(self, events: list[str]) -> None:
        self.events = events

    async def get_valid_token(self) -> AccessToken:
        self.events.append("rest.token")
        return AccessToken(
            token="synthetic-token",
            token_type="Bearer",
            expires_at=datetime(2099, 1, 1, tzinfo=timezone.utc),
        )


class FakeRestTransport:
    def __init__(self, events: list[str]) -> None:
        self.events = events

    async def request(self, request):
        self.events.append("rest.transport")
        return TransportResponse(
            request_id=request.request_id,
            http_status=200,
            headers={"content-type": "application/json"},
            body_bytes=b'{"return_code":0,"rows":[{"synthetic":"rest"}]}',
            received_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
        )

    async def aclose(self) -> None:
        self.events.append("rest.transport.close")


class FakeRestCollector(BaseRestCollector):
    pass


class FakeRealtimeTokenProvider:
    def __init__(self, events: list[str]) -> None:
        self.events = events

    async def __call__(self) -> str:
        self.events.append("realtime.token")
        return "synthetic-realtime-token"


class FakeAdapterClient:
    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.closed = False

    async def events_after(self, after_sequence: int, *, limit: int = 500):
        self.events.append("adapter.poll")
        return type(
            "Batch",
            (),
            {
                "events": (
                    {
                        "SchemaVersion": "0.1",
                        "EventType": "FUTURES_TRADE_RAW",
                        "Symbol": "A016C000",
                        "RealType": "선물시세",
                        "AdapterSequence": 1,
                        "ReceivedAt": datetime.now(timezone.utc).isoformat(),
                        "Fields": {"20": "190000", "15": "+1"},
                        "SourceVerification": "VERIFIED_DIRECT_FID_REGISTRY",
                        "ExecutionEnabled": False,
                    },
                ),
                "overflow_detected": False,
                "after_sequence": after_sequence,
                "oldest_sequence": after_sequence + 1,
                "latest_sequence": after_sequence + 1,
                "event_count": 1,
            },
        )()

    async def aclose(self) -> None:
        self.closed = True
        self.events.append("adapter.close")


class FakeStorageSubmitter:
    def __init__(self, events: list[str]) -> None:
        self.events = events

    async def __call__(self, capture):
        self.events.append("pre-writer.submit")
        raise AssertionError("Collector submitter must be injected by Runtime")


@pytest.mark.asyncio
async def test_three_family_application_injects_writer_before_any_collector_runs(tmp_path):
    events: list[str] = []

    # ---- REST provider graph: all objects are inert synthetic fakes. ----
    rest_token_manager = FakeTokenManager(events)
    rest_transport = FakeRestTransport(events)
    # A synthetic-only resolver isolates the test from the disabled real registry.
    def synthetic_endpoint(source_endpoint: str, execution_enabled: bool):
        assert execution_enabled is False
        assert source_endpoint == "ka10063"
        return EndpointSpec(
            source_endpoint="ka10063",
            api_id="ka10063",
            http_path="/synthetic/readonly",
            http_method="POST",
            enabled=True,
            read_only=True,
            verification="SPEC_VERIFIED",
            request_context_allowlist=("mrkt_tp",),
            asset_class="KOREAN_EQUITY",
            market=None,
        )

    initial_rest_writer = object()
    rest_collector = FakeRestCollector(
        base_url="http://synthetic.invalid",
        collector_id="synthetic-rest",
        session_id="synthetic-three-families",
        timeout_sec=0.1,
        token_manager=rest_token_manager,
        transport=rest_transport,
        storage_writer=initial_rest_writer,  # Replaced by Runtime before any operation.
        endpoint_resolver=synthetic_endpoint,
        execution_enabled=False,
    )
    assert rest_collector._storage_writer is initial_rest_writer

    rest_request = CollectorRequest(
        request_id="rest-1",
        source_endpoint="ka10063",
        capture_reason="SYNTHETIC_TEST",
        request_context={"mrkt_tp": "000"},
        body={"mrkt_tp": "000"},
        created_at=datetime.now(timezone.utc),
        symbol=None,
    )
    # Construction did not execute the Collector.
    assert events == []

    # ---- Realtime provider graph: fake token callback + fake transport. ----
    realtime_token = FakeRealtimeTokenProvider(events)
    realtime_transport = FakeRealtimeTransport()
    realtime_collector = BaseRealtimeCollector(
        collector_id="synthetic-realtime",
        session_id="synthetic-three-families",
        storage_submitter=FakeStorageSubmitter(events),
        execution_enabled=False,
    )
    subscription = RealtimeSubscription(
        subscription_id="synthetic-sub",
        symbols=("005930",),
        source_endpoints=("0B",),
    )
    realtime_transport.enqueue(
        {
            "trnm": "REAL",
            "data": [{
                "type": "0B",
                "item": "005930",
                "values": {"20": "100001", "15": "+1"},
            }],
        },
        received_at=datetime.now(timezone.utc),
    )
    realtime_runner = RealtimeSubscriptionRunner(
        transport=realtime_transport,
        collector=realtime_collector,
        token_provider=realtime_token,
    )

    async def run_realtime():
        return await realtime_runner.run(
            subscription=subscription,
            max_frames=1,
        )

    # ---- OpenAPI provider graph: fake localhost Client only. ----
    adapter_events: list[str] = []
    adapter_client = FakeAdapterClient(adapter_events)
    # OpenApiFuturesCollector uses only events_after; type is duck-typed here.
    openapi_collector = OpenApiFuturesCollector(
        client=adapter_client,  # type: ignore[arg-type]
        storage_submitter=FakeStorageSubmitter(events),
        session_id="synthetic-three-families",
        collector_id="synthetic-openapi-futures",
        start_after_sequence=0,
    )
    polling_loop = SyntheticOpenApiPollingLoop(
        openapi_collector,
        interval_sec=0.01,
        batch_limit=10,
        max_polls=1,
    )

    async def run_openapi():
        await polling_loop.run()

    bindings = (
        StorageRunnerBinding("realtime-0b0d", run_realtime, realtime_runner.close),
        StorageRunnerBinding("openapi-futures-poll", run_openapi, polling_loop.close),
    )
    inputs = SyntheticApplicationInputs(
        rest=(SyntheticRestInput(rest_collector),),
        realtime=(SyntheticRealtimeInput(realtime_collector, bindings[0]),),
        openapi_futures=(
            SyntheticOpenApiFuturesInput(openapi_collector, bindings[1]),
        ),
    )

    # Runtime has an explicit binding seam for OpenApiFuturesCollector.
    # All construction remains inert; start is the first allowed lifecycle action.
    app = compose_synthetic_application(
        config=_config(tmp_path, "synthetic-three-families"),
        inputs=inputs,
    )

    assert events == []
    assert adapter_events == []
    assert app.runtime.state == "NEW"
    assert app.host.state == "NEW"
    assert rest_collector._storage_writer is initial_rest_writer
    assert not (tmp_path / "synthetic-three-families.sqlite3").exists()

    # Explicit test-only bootstrap: Runtime itself never auto-creates a cursor.
    _seed_openapi_cursor(
        tmp_path, "synthetic-three-families", openapi_collector.collector_id
    )

    await app.start()
    assert app.runtime.state == "RUNNING"
    assert app.host.state == "RUNNING"
    assert (tmp_path / "synthetic-three-families.sqlite3").exists()

    # Host starts Runtime first. Runtime injects the real central Writer
    # before Host creates either runner task.
    writer = app.runtime.writer
    assert rest_collector._storage_writer is writer
    assert realtime_collector._storage_submitter == writer.submit
    assert openapi_collector._submit == writer.submit
    assert app.runtime.state == "RUNNING"
    assert app.host.state == "RUNNING"

    # REST call is explicitly invoked only after injection.
    rest_ack = await app.host.collect_rest(rest_collector, rest_request)
    assert rest_ack.status == "PERSISTED"
    assert "rest.token" in events
    assert "rest.transport" in events

    # Wait for both runner paths to finish their bounded synthetic work.
    for _ in range(100):
        states = app.host.runner_states
        if states and all(state in {"DONE", "RUNNING"} for state in states.values()):
            if states.get("realtime-0b0d") == "DONE" and states.get("openapi-futures-poll") == "DONE":
                break
        await asyncio.sleep(0.01)
    assert app.host.runner_states["realtime-0b0d"] == "DONE"
    assert app.host.runner_states["openapi-futures-poll"] == "DONE"
    assert polling_loop.poll_count == 1
    assert openapi_collector.after_sequence == 1
    assert "realtime.token" in events
    assert "adapter.poll" in adapter_events
    assert "pre-writer.submit" not in events

    await app.stop()
    assert app.host.state == "CLOSED"
    assert app.runtime.state == "CLOSED"
    assert polling_loop.closed is True
    assert adapter_client.closed is False  # Client close belongs to its provider owner, not the Collector.
    assert events.count("rest.transport") == 1
