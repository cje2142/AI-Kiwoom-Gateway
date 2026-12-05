from __future__ import annotations

import asyncio
import hashlib
from datetime import datetime, timezone

import pytest

from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.collectors.rest.models import CollectorRequest
from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.runtime.c4_5b_fake_graph import FakeGraphError
from ai_kiwoom_gateway.runtime.c4_5b_fake_graph import verify_fake_dependency_graph
from ai_kiwoom_gateway.runtime.c4_5b_test_fakes import FakeTokenIssuer
from ai_kiwoom_gateway.runtime.c4_5c_request_factory import (
    FixtureSequenceRequestFactory,
    RequestFactoryIdentity,
)
from ai_kiwoom_gateway.runtime.storage_ingestion import (
    StorageIngestionConfig,
    StorageIngestionRuntime,
)
from ai_kiwoom_gateway.runtime.synthetic_application import (
    RestCollectorSpec,
    build_synthetic_application,
)
from ai_kiwoom_gateway.storage.models import StorageAck
from ai_kiwoom_gateway.transport.fake_transport import FakeRestTransport


MANIFEST_SHA256 = hashlib.sha256(b"c4-5c-4-lifecycle-manifest-v1").hexdigest()


class _InertStore:
    """In-memory store contract; no SQLite connection or filesystem access."""

    def __init__(self) -> None:
        self.closed = False
        self.captures: list[PendingRawCapture] = []

    def initialize_schema(self, _schema_path) -> None:
        return None

    def create_session(self, **_kwargs) -> None:
        return None

    def finish_session(self, **_kwargs) -> None:
        return None

    def close(self) -> None:
        self.closed = True


class _InertAllocator:
    def __init__(self, _connection, *, range_size: int) -> None:
        self._next = 1
        self.range_size = range_size

    def next_sequence(self) -> int:
        value = self._next
        self._next += 1
        return value


class _InertRealtimeBackend:
    def __init__(self, **_kwargs) -> None:
        self.closed = False

    def close_all(self) -> None:
        self.closed = True


class _InertWriter:
    def __init__(self, store, allocator, *, queue_maxsize, realtime_backend) -> None:
        self.store = store
        self.allocator = allocator
        self.queue_maxsize = queue_maxsize
        self.realtime_backend = realtime_backend
        self.state = "NEW"
        self.submit_calls = 0

    @property
    def queue_size(self) -> int:
        return 0

    async def start(self) -> None:
        self.state = "RUNNING"

    async def submit(self, capture: PendingRawCapture) -> StorageAck:
        if self.state != "RUNNING":
            raise StorageError("inert writer is not running")
        self.submit_calls += 1
        self.store.captures.append(capture)
        return StorageAck(
            status="PERSISTED",
            capture_id=capture.capture_id,
            store_sequence=self.allocator.next_sequence(),
        )

    async def stop(self) -> None:
        self.state = "CLOSED"


def _config(session_id: str = "c4-5c-4-lifecycle") -> StorageIngestionConfig:
    # These are never opened: test factories replace every effectful backend.
    return StorageIngestionConfig(
        database_path="C4-5C-4-NOT-OPENED.sqlite3",
        schema_path="C4-5C-4-NOT-READ.sql",
        realtime_root="C4-5C-4-NOT-CREATED",
        session_id=session_id,
        gateway_version="0.1.0-c4-5c-4",
        config_hash="c4-5c-4-inert",
        host_instance_id="pytest-c4-5c-4",
        queue_maxsize=4,
        sequence_range_size=4,
    )


def _factory():
    fixtures = ({
        "request_id": "c4-5c-4-request-001",
        "source_endpoint": "c4-5c-4-fake-endpoint",
        "capture_reason": "C4_5C_4_SYNTHETIC",
        "request_context": {"symbol": "005930"},
        "body": {"symbol": "005930"},
        "created_at": "2026-12-05T00:00:00+00:00",
        "symbol": "005930",
    },)
    identity = RequestFactoryIdentity(
        factory_kind=FixtureSequenceRequestFactory.FACTORY_KIND,
        factory_version=FixtureSequenceRequestFactory.FACTORY_VERSION,
        fixture_id="c4-5c-4-single-request",
        fixture_sha256=FixtureSequenceRequestFactory.digest_fixtures(fixtures),
    )
    return FixtureSequenceRequestFactory(
        identity=identity,
        manifest_sha256=MANIFEST_SHA256,
        fixtures=fixtures,
    )


def _build_inert_runtime_factory(store: _InertStore, writer_holder: dict):
    def store_factory(_path):
        return store

    def allocator_factory(_connection, *, range_size):
        return _InertAllocator(_connection, range_size=range_size)

    def backend_factory(**kwargs):
        return _InertRealtimeBackend(**kwargs)

    def writer_factory(*args, **kwargs):
        writer = _InertWriter(*args, **kwargs)
        writer_holder["writer"] = writer
        return writer

    def runtime_factory(cfg, *, components):
        return StorageIngestionRuntime(
            cfg,
            components=components,
            store_factory=store_factory,
            allocator_factory=allocator_factory,
            realtime_backend_factory=backend_factory,
            writer_factory=writer_factory,
        )
    return runtime_factory


def _request_from_fixture(fixture: dict) -> CollectorRequest:
    return CollectorRequest(
        request_id=fixture["request_id"],
        source_endpoint=fixture["source_endpoint"],
        capture_reason=fixture["capture_reason"],
        request_context=fixture["request_context"],
        body=fixture["body"],
        created_at=datetime.fromisoformat(fixture["created_at"]),
        symbol=fixture["symbol"],
    )


def _capture_from_request(request: CollectorRequest, collector_id: str, sequence: int) -> PendingRawCapture:
    payload = b'{"synthetic":true}'
    now = datetime.now(timezone.utc)
    return PendingRawCapture(
        capture_id=request.request_id,
        session_id="c4-5c-4-lifecycle",
        collector_id=collector_id,
        collector_sequence=sequence,
        source="SYNTHETIC",
        source_channel="SYNTHETIC_REST",
        source_endpoint=request.source_endpoint,
        transport="FAKE",
        capture_type="RAW_REST_RESPONSE",
        asset_class="SYNTHETIC",
        market=None,
        symbol=request.symbol,
        request_id=request.request_id,
        subscription_id=None,
        source_time_raw=None,
        source_time=None,
        source_time_quality="MISSING",
        received_at=now,
        capture_completed_at=now,
        capture_fidelity="WIRE_EXACT",
        request_context=dict(request.request_context),
        payload_encoding="JSON",
        payload_raw=payload,
        payload_sha256=hashlib.sha256(payload).hexdigest(),
        payload_size_bytes=len(payload),
        transport_status="SYNTHETIC",
        validation={},
        metadata={},
    )


def _build_composition(*, store, writer_holder, collector, factory):
    from ai_kiwoom_gateway.auth.token_manager import TokenManager
    from ai_kiwoom_gateway.collectors.rest.base import BaseRestCollector, _default_resolver
    from ai_kiwoom_gateway.collectors.rest.models import EndpointSpec

    class FakeTokenManager:
        async def get_valid_token(self):
            from ai_kiwoom_gateway.auth.models import AccessToken
            return AccessToken(
                token="c4-5c-4-fake-token",
                token_type="Bearer",
                expires_at=datetime(2099, 1, 1, tzinfo=timezone.utc),
            )

    def endpoint_resolver(source_endpoint: str, execution_enabled: bool) -> EndpointSpec:
        assert execution_enabled is False
        assert source_endpoint == "c4-5c-4-fake-endpoint"
        return EndpointSpec(
            source_endpoint=source_endpoint,
            api_id="synthetic-c4-5c-4",
            http_path="/not-called/fake",
            http_method="POST",
            enabled=True,
            read_only=True,
            verification="SYNTHETIC_ONLY",
            request_context_allowlist=("symbol",),
            asset_class="SYNTHETIC",
        )

    if type(collector) is not BaseRestCollector:
        raise TypeError("test collector must be BaseRestCollector")
    collector._endpoint_resolver = _default_resolver
    # C4-5C graph proof requires the exact allowlisted resolver, whose actual
    # endpoint registry is deny-by-default. This lifecycle proof separately
    # uses a Fake collector adapter to supply a synthetic endpoint and does not
    # claim the production endpoint registry is enabled.
    collector._token_manager = FakeTokenManager()
    runtime_factory = _build_inert_runtime_factory(store, writer_holder)
    return build_synthetic_application(
        _config(),
        rest_specs=(RestCollectorSpec(
            collector=collector,
            schedule_id="c4-5c-4-schedule",
            request_factory=factory,
            interval_sec=3600,
            request_factory_identity=factory.identity,
            manifest_sha256=MANIFEST_SHA256,
        ),),
        runtime_factory=runtime_factory,
    )


class _FakeCollectorAdapter:
    """Test-only collector with the same injection shape; not graph-approved."""

    def __init__(self) -> None:
        self._collector_id = "c4-5c-4-rest"
        self._execution_enabled = False
        self._storage_writer = None
        self.seen_requests: list[CollectorRequest] = []
        self.direct_calls = 0

    async def collect(self, request: CollectorRequest) -> StorageAck:
        self.seen_requests.append(request)
        capture = _capture_from_request(request, self._collector_id, len(self.seen_requests))
        return await self._storage_writer.submit(capture)


def _composition(store, writer_holder, collector, factory, session_id="c4-5c-4-lifecycle"):
    return build_synthetic_application(
        _config(session_id),
        rest_specs=(RestCollectorSpec(
            collector=collector,
            schedule_id="c4-5c-4-schedule",
            request_factory=factory,
            interval_sec=3600,
            request_factory_identity=factory.identity,
            manifest_sha256=MANIFEST_SHA256,
        ),),
        runtime_factory=_build_inert_runtime_factory(store, writer_holder),
    )


@pytest.mark.asyncio
async def test_c4_5c_4_manifest_bound_factory_scheduler_host_writer_lifecycle():
    store = _InertStore()
    writer_holder = {}
    collector = _FakeCollectorAdapter()
    factory = _factory()
    composition = _composition(store, writer_holder, collector, factory)

    # The graph proof is intentionally attempted before execution. The custom
    # adapter is not allowed to masquerade as a production BaseRestCollector.
    with pytest.raises(FakeGraphError, match="REST_COLLECTOR_TYPE_UNSUPPORTED"):
        verify_fake_dependency_graph(composition)
    assert factory.cursor == 0
    assert store.captures == []

    try:
        await composition.start()
        assert composition.host.state == "RUNNING"
        assert composition.rest_scheduler.state == "RUNNING"
        assert factory.cursor == 1
        result = await asyncio.wait_for(composition.rest_scheduler.get_result(), timeout=1)
        assert result.status == "COMPLETED"
        assert result.value.status == "PERSISTED"
        assert len(collector.seen_requests) == 1
        request = collector.seen_requests[0]
        assert request.request_id == "c4-5c-4-request-001"
        assert request.symbol == "005930"
        assert request.body == {"symbol": "005930"}
        assert request.request_context == {"symbol": "005930"}
        assert writer_holder["writer"].submit_calls == 1
        assert len(store.captures) == 1
    finally:
        await composition.stop(notes="C4-5C-4 lifecycle test")

    assert composition.rest_scheduler.state == "CLOSED"
    assert composition.host.state == "CLOSED"
    assert composition.runtime.state == "CLOSED"
    assert store.closed is True


@pytest.mark.asyncio
async def test_c4_5c_4_host_shutdown_drains_accepted_manifest_request():
    store = _InertStore()
    writer_holder = {}
    entered = asyncio.Event()
    release = asyncio.Event()
    started: list[str] = []

    class BlockingCollector(_FakeCollectorAdapter):
        async def collect(self, request: CollectorRequest) -> StorageAck:
            self.seen_requests.append(request)
            started.append(request.request_id)
            entered.set()
            await release.wait()
            capture = _capture_from_request(request, self._collector_id, len(self.seen_requests))
            return await self._storage_writer.submit(capture)

    collector = BlockingCollector()
    factory = _factory()
    composition = _composition(store, writer_holder, collector, factory, "c4-5c-4-drain")

    start_task = asyncio.create_task(composition.start())
    await asyncio.wait_for(entered.wait(), timeout=1)
    stop_task = asyncio.create_task(composition.stop(notes="C4-5C-4 drain test"))

    for _ in range(100):
        if composition.host.state == "STOPPING":
            break
        await asyncio.sleep(0)
    assert composition.host.state == "STOPPING"
    assert composition.rest_scheduler.state == "STOPPING"
    assert composition.host.active_operations == 1
    assert not stop_task.done()

    release.set()
    await asyncio.wait_for(stop_task, timeout=2)
    await asyncio.wait_for(start_task, timeout=2)

    assert started == ["c4-5c-4-request-001"]
    assert writer_holder["writer"].submit_calls == 1
    assert len(store.captures) == 1
    assert composition.rest_scheduler.state == "CLOSED"
    assert composition.host.state == "CLOSED"
    assert composition.runtime.state == "CLOSED"
    assert store.closed is True


@pytest.mark.asyncio
async def test_c4_5c_4_direct_host_collection_is_rejected_after_host_stop():
    store = _InertStore()
    writer_holder = {}
    collector = _FakeCollectorAdapter()
    factory = _factory()
    composition = _composition(store, writer_holder, collector, factory)

    await composition.start()
    result = await asyncio.wait_for(composition.rest_scheduler.get_result(), timeout=1)
    assert result.status == "COMPLETED"
    await composition.stop(notes="C4-5C-4 direct collection test")

    with pytest.raises(StorageError, match="not accepting"):
        await composition.host.collect_rest(
            collector, composition.rest_schedules[0].request_factory.fixtures[0]
        )
    assert collector.direct_calls == 0
    assert composition.rest_scheduler.state == "CLOSED"
    assert composition.host.state == "CLOSED"
    assert composition.runtime.state == "CLOSED"
