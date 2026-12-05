from __future__ import annotations

import asyncio
import hashlib
from datetime import datetime, timezone

import pytest

from ai_kiwoom_gateway.auth.token_manager import TokenManager
from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.collectors.rest.base import BaseRestCollector, _default_resolver
from ai_kiwoom_gateway.collectors.rest.models import CollectorRequest, EndpointSpec
from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.runtime.c4_5b_fake_graph import (
    FakeGraphError,
    verify_fake_dependency_graph,
)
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
    """In-memory test store contract; no SQLite connection or filesystem access."""

    connection = object()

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
            storage_location="IN_MEMORY_FAKE",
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
        "source_endpoint": "ka90005",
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


def _runtime_factory(store: _InertStore, writer_holder: dict):
    def store_factory(_path):
        return store

    def allocator_factory(connection, *, range_size):
        return _InertAllocator(connection, range_size=range_size)

    def backend_factory(**kwargs):
        return _InertRealtimeBackend(**kwargs)

    def writer_factory(*args, **kwargs):
        writer = _InertWriter(*args, **kwargs)
        writer_holder["writer"] = writer
        return writer

    def factory(cfg, *, components):
        return StorageIngestionRuntime(
            cfg,
            components=components,
            store_factory=store_factory,
            allocator_factory=allocator_factory,
            realtime_backend_factory=backend_factory,
            writer_factory=writer_factory,
        )
    return factory


def _endpoint_resolver(source_endpoint: str, execution_enabled: bool) -> EndpointSpec:
    assert execution_enabled is False
    assert source_endpoint == "ka90005"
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


def _collector(*, session_id: str, storage_writer=None) -> BaseRestCollector:
    token_manager = TokenManager(
        issuer=FakeTokenIssuer(transport=FakeRestTransport()),
        refresh_safety_margin_sec=0,
        now_fn=lambda: datetime(2026, 12, 5, tzinfo=timezone.utc),
    )
    return BaseRestCollector(
        base_url="https://synthetic.invalid",
        collector_id="c4-5c-4-rest",
        session_id=session_id,
        timeout_sec=1.0,
        token_manager=token_manager,
        transport=FakeRestTransport(),
        storage_writer=storage_writer or object(),
        endpoint_resolver=_endpoint_resolver,
        execution_enabled=False,
    )


def _composition(store, writer_holder, collector, factory, session_id):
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
        runtime_factory=_runtime_factory(store, writer_holder),
    )


def _assert_request_and_capture(collector, store, writer_holder):
    assert len(collector._transport.requests) == 0
    # A request reached the collector, and the writer received exactly one capture.
    assert len(store.captures) == 1
    writer = writer_holder["writer"]
    assert writer.submit_calls == 1
    capture = store.captures[0]
    assert capture.request_id == "c4-5c-4-request-001"
    assert capture.symbol == "005930"


@pytest.mark.asyncio
async def test_c4_5c_4_manifest_factory_scheduler_host_writer_lifecycle():
    store = _InertStore()
    writer_holder = {}
    factory = _factory()
    collector = _collector(session_id="c4-5c-4-lifecycle")
    composition = _composition(store, writer_holder, collector, factory, "c4-5c-4-lifecycle")

    evidence = verify_fake_dependency_graph(composition)
    assert evidence.verified is True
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
        assert result.value.capture_id == "c4-5c-4-request-001"
        _assert_request_and_capture(collector, store, writer_holder)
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

    class BlockingTransport(FakeRestTransport):
        async def request(self, request):
            entered.set()
            await release.wait()
            return await super().request(request)

    factory = _factory()
    collector = _collector(session_id="c4-5c-4-drain")
    transport = BlockingTransport()
    collector._transport = transport
    transport.enqueue_response(body_bytes=b'{"output":{"symbol":"005930","price":"1"}}')
    composition = _composition(store, writer_holder, collector, factory, "c4-5c-4-drain")

    # Rebind the one Fake transport used by the collector before start.
    await_task = asyncio.create_task(composition.start())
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
    await asyncio.wait_for(await_task, timeout=2)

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
    factory = _factory()
    collector = _collector(session_id="c4-5c-4-direct")
    composition = _composition(store, writer_holder, collector, factory, "c4-5c-4-direct")

    await composition.start()
    result = await asyncio.wait_for(composition.rest_scheduler.get_result(), timeout=1)
    assert result.status == "COMPLETED"
    await composition.stop(notes="C4-5C-4 direct collection test")

    with pytest.raises(StorageError, match="not accepting"):
        await composition.host.collect_rest(
            collector, CollectorRequest(
                request_id="direct-bypass",
                source_endpoint="ka90005",
                capture_reason="C4_5C_4_DIRECT",
                request_context={"symbol": "005930"},
                body={"symbol": "005930"},
                created_at=datetime(2026, 12, 5, tzinfo=timezone.utc),
                symbol="005930",
            )
        )
    assert len(store.captures) == 1
    assert composition.rest_scheduler.state == "CLOSED"
    assert composition.host.state == "CLOSED"
    assert composition.runtime.state == "CLOSED"
