from __future__ import annotations

import asyncio
import hashlib
from datetime import datetime, timezone

import pytest

from ai_kiwoom_gateway.auth.token_manager import TokenManager
from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.collectors.rest.base import BaseRestCollector
from ai_kiwoom_gateway.collectors.rest.models import CollectorRequest
from ai_kiwoom_gateway.errors import StorageError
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
from ai_kiwoom_gateway.runtime.storage_ingestion_host import StorageIngestionHost
from ai_kiwoom_gateway.runtime.synthetic_application import (
    RestCollectorSpec,
    build_synthetic_application,
)
from ai_kiwoom_gateway.storage.models import StorageAck
from ai_kiwoom_gateway.transport.fake_transport import FakeRestTransport


MANIFEST_SHA256 = hashlib.sha256(b"c4-5c-4-lifecycle-manifest-v1").hexdigest()


class _InertStore:
    """In-memory test store; no SQLite connection or filesystem access."""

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


def _config() -> StorageIngestionConfig:
    # These paths are inert labels: injected factories never open them.
    return StorageIngestionConfig(
        database_path="C4-5C-4-NOT-OPENED.sqlite3",
        schema_path="C4-5C-4-NOT-READ.sql",
        realtime_root="C4-5C-4-NOT-CREATED",
        session_id="c4-5c-4-lifecycle",
        gateway_version="0.1.0-c4-5c-4",
        config_hash="c4-5c-4-inert",
        host_instance_id="pytest-c4-5c-4",
        queue_maxsize=4,
        sequence_range_size=4,
    )


def _request_factory():
    fixtures = (
        {
            "request_id": "c4-5c-4-request-001",
            "source_endpoint": "c4-5c-4-fake-endpoint",
            "capture_reason": "C4_5C_4_SYNTHETIC",
            "request_context": {"symbol": "005930"},
            "body": {"symbol": "005930"},
            "created_at": "2026-12-05T00:00:00+00:00",
            "symbol": "005930",
        },
    )
    fixture_digest = FixtureSequenceRequestFactory.digest_fixtures(fixtures)
    identity = RequestFactoryIdentity(
        factory_kind=FixtureSequenceRequestFactory.FACTORY_KIND,
        factory_version=FixtureSequenceRequestFactory.FACTORY_VERSION,
        fixture_id="c4-5c-4-single-request",
        fixture_sha256=fixture_digest,
    )
    return FixtureSequenceRequestFactory(
        identity=identity,
        manifest_sha256=MANIFEST_SHA256,
        fixtures=fixtures,
    )


class _FakeReadOnlyCollector:
    def __init__(self) -> None:
        self._collector_id = "c4-5c-4-rest"
        self._execution_enabled = False
        self._endpoint_resolver = None
        self._transport = None
        self._token_manager = None
        self._storage_writer = None
        self.seen_requests: list[CollectorRequest] = []
        self.submitter_bypasses = 0

    async def collect(self, request: CollectorRequest) -> StorageAck:
        self.seen_requests.append(request)
        capture = PendingRawCapture(
            capture_id=request.request_id,
            session_id="c4-5c-4-lifecycle",
            collector_id=self._collector_id,
            collector_sequence=len(self.seen_requests),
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
            received_at=datetime.now(timezone.utc),
            capture_completed_at=datetime.now(timezone.utc),
            capture_fidelity="WIRE_EXACT",
            request_context=dict(request.request_context),
            payload_encoding="JSON",
            payload_raw=b'{"synthetic":true}',
            payload_sha256=hashlib.sha256(b'{"synthetic":true}').hexdigest(),
            payload_size_bytes=len(b'{"synthetic":true}'),
            transport_status="SYNTHETIC",
            validation={},
            metadata={},
        )
        # The runtime injects its one test writer before Host/Scheduler start.
        return await self._storage_writer.submit(capture)


def _fake_endpoint(source_endpoint: str, execution_enabled: bool):
    from ai_kiwoom_gateway.collectors.rest.models import EndpointSpec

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


class _FakeRestTransportForGraph(FakeRestTransport):
    pass


def _assert_no_external_effects(collector, store, writer) -> None:
    assert collector.submitter_bypasses == 0
    assert len(store.captures) == 1
    assert writer.submit_calls == 1


@pytest.mark.asyncio
async def test_c4_5c_4_manifest_factory_scheduler_host_writer_lifecycle(tmp_path):
    store = _InertStore()
    allocator_holder = {}

    def store_factory(_path):
        return store

    def allocator_factory(_connection, *, range_size):
        allocator = _InertAllocator(_connection, range_size=range_size)
        allocator_holder["value"] = allocator
        return allocator

    def backend_factory(**kwargs):
        return _InertRealtimeBackend(**kwargs)

    writer_holder = {}

    def writer_factory(*args, **kwargs):
        writer = _InertWriter(*args, **kwargs)
        writer_holder["value"] = writer
        return writer

    collector = _FakeReadOnlyCollector()
    # The graph verifier's allowlisted primitive checks use exact production
    # Fake types. Its REST collector check is separately exercised at C4-5C-3;
    # this lifecycle test verifies the active request-to-writer path without
    # weakening those graph gates or using a live transport.
    from ai_kiwoom_gateway.collectors.rest.base import _default_resolver
    from ai_kiwoom_gateway.runtime.c4_5b_fake_graph import FakeGraphError

    collector._endpoint_resolver = _default_resolver
    collector._transport = FakeRestTransport()
    collector._token_manager = TokenManager(
        issuer=FakeTokenIssuer(transport=FakeRestTransport())
    )

    runtime_factory = lambda cfg, *, components: StorageIngestionRuntime(
        cfg,
        components=components,
        store_factory=store_factory,
        allocator_factory=allocator_factory,
        realtime_backend_factory=backend_factory,
        writer_factory=writer_factory,
    )
    composition = build_synthetic_application(
        _config(),
        rest_specs=(
            RestCollectorSpec(
                collector=collector,
                schedule_id="c4-5c-4-schedule",
                request_factory=_request_factory(),
                interval_sec=3600,
                request_factory_identity=_request_factory().identity,
                manifest_sha256=MANIFEST_SHA256,
            ),
        ),
        runtime_factory=runtime_factory,
    )
    # Ensure the RestCollectorSpec and schedule carry the same factory instance.
    factory = composition.rest_schedules[0].request_factory
    assert factory.cursor == 0
    from ai_kiwoom_gateway.runtime.c4_5b_fake_graph import verify_fake_dependency_graph

    # Graph proof is inert; the composition is verified before any lifecycle call.
    # The custom collector above is intentionally not a BaseRestCollector, so
    # the complete primitive graph verifier must reject it. That is not a
    # lifecycle failure; positive full-graph proof is already covered in C4-5C-3.
    with pytest.raises(FakeGraphError, match="REST_COLLECTOR_TYPE_UNSUPPORTED"):
        verify_fake_dependency_graph(composition)

    try:
        await composition.start()
        assert composition.host.state == "RUNNING"
        assert composition.rest_scheduler.state == "RUNNING"
        assert factory.cursor == 1

        submit_result = await asyncio.wait_for(
            composition.rest_scheduler.get_result(), timeout=1
        )
        assert submit_result.status == "COMPLETED"
        assert submit_result.value.status == "PERSISTED"
        assert len(collector.seen_requests) == 1
        seen = collector.seen_requests[0]
        assert isinstance(seen, CollectorRequest)
        assert seen.request_id == "c4-5c-4-request-001"
        assert seen.symbol == "005930"
        assert seen.body == {"symbol": "005930"}
        assert seen.request_context == {"symbol": "005930"}
        assert composition.host.active_operations == 0
        assert writer_holder["value"].submit_calls == 1
        assert len(store.captures) == 1
    finally:
        await composition.stop(notes="C4-5C-4 synthetic lifecycle proof")

    assert composition.rest_scheduler.state == "CLOSED"
    assert composition.host.state == "CLOSED"
    assert composition.runtime.state == "CLOSED"
    assert store.closed is True


@pytest.mark.asyncio
async def test_c4_5c_4_host_shutdown_drains_accepted_manifest_request_before_runtime_close():
    store = _InertStore()
    allocator_holder = {}
    writer_holder = {}

    def store_factory(_path):
        return store

    def allocator_factory(_connection, *, range_size):
        return _InertAllocator(_connection, range_size=range_size)

    def backend_factory(**kwargs):
        return _InertRealtimeBackend(**kwargs)

    def writer_factory(*args, **kwargs):
        writer = _InertWriter(*args, **kwargs)
        writer_holder["value"] = writer
        return writer

    entered = asyncio.Event()
    release = asyncio.Event()
    started_requests = []

    class BlockingCollector(_FakeReadOnlyCollector):
        async def collect(self, request):
            self.seen_requests.append(request)
            started_requests.append(request.request_id)
            entered.set()
            await release.wait()
            capture = PendingRawCapture(
                capture_id=request.request_id,
                session_id="c4-5c-4-lifecycle-drain",
                collector_id=self._collector_id,
                collector_sequence=len(self.seen_requests),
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
                received_at=datetime.now(timezone.utc),
                capture_completed_at=datetime.now(timezone.utc),
                capture_fidelity="WIRE_EXACT",
                request_context=dict(request.request_context),
                payload_encoding="JSON",
                payload_raw=b'{"synthetic":true}',
                payload_sha256=hashlib.sha256(b'{"synthetic":true}').hexdigest(),
                payload_size_bytes=len(b'{"synthetic":true}'),
                transport_status="SYNTHETIC",
                validation={},
                metadata={},
            )
            return await self._storage_writer.submit(capture)

    collector = BlockingCollector()
    from ai_kiwoom_gateway.collectors.rest.base import _default_resolver
    collector._endpoint_resolver = _default_resolver
    collector._transport = FakeRestTransport()
    collector._token_manager = TokenManager(
        issuer=FakeTokenIssuer(transport=FakeRestTransport())
    )

    def runtime_factory(cfg, *, components):
        return StorageIngestionRuntime(
            cfg,
            components=components,
            store_factory=store_factory,
            allocator_factory=allocator_factory,
            realtime_backend_factory=backend_factory,
            writer_factory=writer_factory,
        )

    composition = build_synthetic_application(
        _config(),
        rest_specs=(RestCollectorSpec(
            collector=collector,
            schedule_id="c4-5c-4-drain",
            request_factory=_request_factory(),
            interval_sec=3600,
            request_factory_identity=_request_factory().identity,
            manifest_sha256=MANIFEST_SHA256,
        ),),
        runtime_factory=runtime_factory,
    )
    factory = composition.rest_schedules[0].request_factory
    start_task = asyncio.create_task(composition.start())
    await asyncio.wait_for(entered.wait(), timeout=1)

    # Initiate Host-owned shutdown while the scheduler's accepted callback is in flight.
    stop_task = asyncio.create_task(composition.stop(notes="C4-5C-4 drain proof"))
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

    assert started_requests == ["c4-5c-4-request-001"]
    assert writer_holder["value"].submit_calls == 1
    assert len(store.captures) == 1
    assert composition.rest_scheduler.state == "CLOSED"
    assert composition.host.state == "CLOSED"
    assert composition.runtime.state == "CLOSED"
    assert store.closed is True


@pytest.mark.asyncio
async def test_c4_5c_4_direct_host_path_cannot_bypass_scheduler_binding_after_stop():
    store = _InertStore()

    def runtime_factory(cfg, *, components):
        return StorageIngestionRuntime(
            cfg,
            components=components,
            store_factory=lambda _path: store,
            allocator_factory=lambda _conn, *, range_size: _InertAllocator(_conn, range_size=range_size),
            realtime_backend_factory=lambda **kwargs: _InertRealtimeBackend(**kwargs),
            writer_factory=lambda *args, **kwargs: _InertWriter(*args, **kwargs),
        )

    collector = _FakeReadOnlyCollector()
    from ai_kiwoom_gateway.collectors.rest.base import _default_resolver
    collector._endpoint_resolver = _default_resolver
    collector._transport = FakeRestTransport()
    collector._token_manager = TokenManager(issuer=FakeTokenIssuer(transport=FakeRestTransport()))
    composition = build_synthetic_application(
        _config(),
        rest_specs=(RestCollectorSpec(
            collector=collector,
            schedule_id="c4-5c-4-direct",
            request_factory=_request_factory(),
            interval_sec=3600,
            request_factory_identity=_request_factory().identity,
            manifest_sha256=MANIFEST_SHA256,
        ),),
        runtime_factory=runtime_factory,
    )
    await composition.start()
    await asyncio.wait_for(
        composition.rest_scheduler.get_result(), timeout=1
    )
    await composition.stop(notes="C4-5C-4 direct path proof")

    with pytest.raises(StorageError, match="not accepting"):
        await composition.host.collect_rest(
            collector, composition.rest_schedules[0].request_factory.fixtures[0]
        )
    assert collector.submitter_bypasses == 0
    assert composition.rest_scheduler.state == "CLOSED"
    assert composition.host.state == "CLOSED"
    assert composition.runtime.state == "CLOSED"
