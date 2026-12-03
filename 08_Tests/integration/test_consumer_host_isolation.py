from __future__ import annotations

import sqlite3

import pytest
from fastapi.testclient import TestClient

from ai_kiwoom_gateway.consumer.app import create_app
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime
from ai_kiwoom_gateway.runtime.storage_ingestion import (
    StorageIngestionConfig,
    StorageIngestionRuntime,
)
from ai_kiwoom_gateway.runtime.storage_ingestion_host import StorageIngestionHost


def _storage_config(tmp_path, session_id: str) -> StorageIngestionConfig:
    return StorageIngestionConfig(
        database_path=tmp_path / "host.sqlite3",
        schema_path="04_Core/storage/schema_v0.1.sql",
        realtime_root=tmp_path / "segments",
        session_id=session_id,
        gateway_version="0.1.0-c3",
        config_hash="synthetic-c3",
        host_instance_id="pytest-c3",
        queue_maxsize=4,
        sequence_range_size=4,
    )


def _futures_trade() -> dict:
    return {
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
    }


def test_consumer_api_exposes_only_its_read_only_consumer_runtime():
    """The API dependency is the supplied ConsumerRuntime, not a Storage Runtime."""
    import asyncio

    consumer = ConsumerRuntime()
    assert asyncio.run(consumer.ingest_event(_futures_trade())) is True
    app = create_app(consumer)

    assert app.state.consumer_runtime is consumer
    assert not hasattr(consumer, "storage_runtime")
    assert not hasattr(consumer, "storage_writer")
    assert not hasattr(consumer, "_storage_writer")

    with TestClient(app) as client:
        response = client.get("/v1/futures/A016C000/context")
        assert response.status_code == 200
        assert response.json()["quote"]["last"] == 100.0
        health = client.get("/health").json()
        assert health["read_only"] is True
        assert health["execution_enabled"] is False
        assert health["raw_market_stream_exposed"] is False


@pytest.mark.asyncio
async def test_stopping_storage_host_does_not_stop_or_mutate_consumer_runtime(tmp_path):
    """Host shutdown must close only its own Storage Runtime and session."""
    consumer = ConsumerRuntime()
    assert await consumer.ingest_event(_futures_trade()) is True
    app = create_app(consumer)

    runtime = StorageIngestionRuntime(
        _storage_config(tmp_path, "c3-host-consumer-isolation")
    )
    host = StorageIngestionHost(runtime)
    await host.start()
    try:
        assert app.state.consumer_runtime is consumer
        assert consumer.futures_context("A016C000")["quote"]["last"] == 100.0
    finally:
        await host.stop()

    assert host.state == "CLOSED"
    assert runtime.state == "CLOSED"
    # The standalone Consumer object remains readable after Host shutdown.
    assert consumer.futures_context("A016C000")["quote"]["last"] == 100.0
    assert app.state.consumer_runtime is consumer

    connection = sqlite3.connect(str(tmp_path / "host.sqlite3"))
    try:
        row = connection.execute(
            "SELECT status FROM capture_session WHERE session_id = ?",
            ("c3-host-consumer-isolation",),
        ).fetchone()
        assert row == ("CLOSED",)
    finally:
        connection.close()


@pytest.mark.asyncio
async def test_consumer_instances_are_isolated_and_not_shared_through_host(tmp_path):
    """Each Consumer API receives only its explicitly supplied ConsumerRuntime."""
    first = ConsumerRuntime()
    second = ConsumerRuntime()

    assert await first.ingest_event(_futures_trade()) is True
    assert first is not second
    assert first.futures_context("A016C000") is not None
    assert second.futures_context("A016C000") is None

    first_app = create_app(first)
    second_app = create_app(second)
    assert first_app.state.consumer_runtime is first
    assert second_app.state.consumer_runtime is second
    assert first_app.state.consumer_runtime is not second_app.state.consumer_runtime

    runtime = StorageIngestionRuntime(
        _storage_config(tmp_path, "c3-no-consumer-ownership")
    )
    host = StorageIngestionHost(runtime)
    await host.start()
    try:
        # The Host has no Consumer ownership hook or injected Consumer reference.
        assert not hasattr(host, "_consumer")
        assert not hasattr(host, "_consumer_runtime")
        with TestClient(second_app) as client:
            assert client.get("/v1/futures/A016C000/context").status_code == 404
    finally:
        await host.stop()

    assert first.futures_context("A016C000") is not None
    assert second.futures_context("A016C000") is None


@pytest.mark.asyncio
async def test_host_shutdown_does_not_claim_consumer_bridge_or_poller_ownership(tmp_path):
    """Consumer bridge/poller lifecycle stays in its own API entrypoint."""
    consumer = ConsumerRuntime()
    app = create_app(consumer)
    runtime = StorageIngestionRuntime(
        _storage_config(tmp_path, "c3-consumer-hook-isolation")
    )
    host = StorageIngestionHost(runtime)

    # create_app has read-only API routes; optional poller and bridge tasks are
    # attached by run_consumer_api.py, not by StorageIngestionHost.
    assert getattr(app.state, "market_capture_poller", None) is None
    assert getattr(app.state, "market_capture_ingestor", None) is None
    assert not host._rest_schedulers
    assert not host._tasks

    await host.start()
    await host.stop()

    assert host.state == "CLOSED"
    assert runtime.state == "CLOSED"
    # No Consumer-side task or bridge was implicitly started/stopped by Host.
    assert not hasattr(host, "consumer_bridge")
    assert not hasattr(host, "market_capture_poller")
