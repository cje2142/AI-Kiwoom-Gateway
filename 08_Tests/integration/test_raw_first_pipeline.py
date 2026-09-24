from datetime import datetime, timedelta, timezone
import json

import pytest

from ai_kiwoom_gateway.auth.models import AccessToken
from ai_kiwoom_gateway.auth.token_manager import TokenManager
from ai_kiwoom_gateway.collectors.rest.base import BaseRestCollector
from ai_kiwoom_gateway.collectors.rest.models import (
    CollectorRequest,
    EndpointSpec,
)
from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore
from ai_kiwoom_gateway.storage.writer import StorageWriter
from ai_kiwoom_gateway.transport.fake_transport import FakeRestTransport


class Issuer:
    async def issue_token(self) -> AccessToken:
        return AccessToken(
            "secret-token",
            "Bearer",
            datetime.now(timezone.utc) + timedelta(hours=1),
        )


def resolver(
    source_endpoint: str,
    execution_enabled: bool,
) -> EndpointSpec:
    assert execution_enabled is False
    assert source_endpoint == "synthetic"
    return EndpointSpec(
        source_endpoint="synthetic",
        api_id="synthetic",
        http_path="/synthetic",
        http_method="POST",
        enabled=True,
        read_only=True,
        verification="TEST_ONLY",
        request_context_allowlist=("invsr",),
        asset_class="KOREAN_EQUITY",
        market=None,
    )


@pytest.mark.asyncio
async def test_fake_transport_to_sqlite_raw_first(tmp_path) -> None:
    store = SQLiteStore.open(tmp_path / "gateway.sqlite3")
    store.initialize_schema("04_Core/storage/schema_v0.1.sql")
    store.create_session(
        session_id="s1",
        gateway_version="0.1.0",
        config_hash="cfg",
        host_instance_id="test-host",
    )

    allocator = StoreSequenceAllocator(
        store.connection,
        range_size=10,
    )
    writer = StorageWriter(store, allocator)
    await writer.start()

    transport = FakeRestTransport()
    raw = b'{"cur_prc":"-0070000"}'
    transport.enqueue_response(
        http_status=200,
        headers={"cont-yn": "N"},
        body_bytes=raw,
    )

    collector = BaseRestCollector(
        base_url="https://example.test",
        collector_id="collector-test",
        session_id="s1",
        timeout_sec=5,
        token_manager=TokenManager(
            Issuer(),
            refresh_safety_margin_sec=0,
        ),
        transport=transport,
        storage_writer=writer,
        endpoint_resolver=resolver,
        execution_enabled=False,
    )
    request = CollectorRequest(
        request_id="req-1",
        source_endpoint="synthetic",
        capture_reason="MANUAL_VALIDATION",
        request_context={
            "invsr": "6",
            "authorization": "drop-me",
        },
        body={"invsr": "6"},
        created_at=datetime.now(timezone.utc),
        symbol="005930",
    )

    ack = await collector.collect(request)
    assert ack.status == "PERSISTED"
    assert ack.store_sequence == 1

    row = store.fetch_raw_capture(ack.capture_id)
    assert row is not None
    assert bytes(row["payload_raw"]) == raw
    assert json.loads(row["request_context_json"]) == {"invsr": "6"}
    assert row["source_time"] is None
    assert row["source_time_quality"] == "MISSING"
    assert "secret-token" not in str(dict(row))
    assert (
        transport.requests[0].headers["authorization"]
        == "Bearer secret-token"
    )

    await writer.stop()
    store.close()


@pytest.mark.asyncio
async def test_malformed_json_is_still_persisted(tmp_path) -> None:
    store = SQLiteStore.open(tmp_path / "gateway.sqlite3")
    store.initialize_schema("04_Core/storage/schema_v0.1.sql")
    store.create_session(
        session_id="s2",
        gateway_version="0.1.0",
        config_hash="cfg",
        host_instance_id="test-host",
    )

    writer = StorageWriter(
        store,
        StoreSequenceAllocator(
            store.connection,
            range_size=5,
        ),
    )
    await writer.start()

    transport = FakeRestTransport()
    raw = b'{"broken":'
    transport.enqueue_response(
        http_status=200,
        body_bytes=raw,
    )

    collector = BaseRestCollector(
        base_url="https://example.test",
        collector_id="collector-test",
        session_id="s2",
        timeout_sec=5,
        token_manager=TokenManager(
            Issuer(),
            refresh_safety_margin_sec=0,
        ),
        transport=transport,
        storage_writer=writer,
        endpoint_resolver=resolver,
    )
    request = CollectorRequest(
        request_id="req-2",
        source_endpoint="synthetic",
        capture_reason="MANUAL_VALIDATION",
        request_context={"invsr": "6"},
        body={"invsr": "6"},
        created_at=datetime.now(timezone.utc),
    )

    ack = await collector.collect(request)
    row = store.fetch_raw_capture(ack.capture_id)

    assert bytes(row["payload_raw"]) == raw

    await writer.stop()
    store.close()
