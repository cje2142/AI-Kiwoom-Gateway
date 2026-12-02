import asyncio

from fastapi.testclient import TestClient

from ai_kiwoom_gateway.consumer.app import create_app
from ai_kiwoom_gateway.consumer.openapi_stock_bridge import OpenApiStockConsumerBridge
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime


def _trade():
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


def test_health_declares_read_only_boundary() -> None:
    client = TestClient(create_app())
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["read_only"] is True
    assert body["execution_enabled"] is False
    assert body["raw_market_stream_exposed"] is False
    assert client.post("/health").status_code == 405


def test_futures_rest_and_websocket_expose_compact_snapshot() -> None:
    runtime = ConsumerRuntime()
    asyncio.run(runtime.ingest_event(_trade()))
    app = create_app(runtime)

    with TestClient(app) as client:
        response = client.get("/v1/futures/A016C000/context")
        assert response.status_code == 200
        assert response.json()["quote"]["last"] == 100.0

        q = client.get("/v1/quality/futures/A016C000")
        assert q.status_code == 200
        assert q.json()["events"][0]["gate_action"] == "ACCEPT"

        with client.websocket_connect(
            "/v1/ws/futures/A016C000"
        ) as websocket:
            message = websocket.receive_json()
            assert message["type"] == "SNAPSHOT"
            assert message["payload"]["quote"]["last"] == 100.0


def test_unknown_snapshot_is_404_and_bad_symbol_is_400() -> None:
    client = TestClient(create_app())
    assert client.get(
        "/v1/stocks/005930/snapshot"
    ).status_code == 404
    assert client.get(
        "/v1/stocks/INVALID%20SYMBOL/snapshot"
    ).status_code == 400


def test_stock_bridge_diagnostics_is_read_only_and_correlates_runtime_state() -> None:
    class FakeBridge:
        def __init__(self) -> None:
            self.calls = 0
            self.state = {
                "cursor": 44,
                "ingested": 2,
                "rejected": 0,
                "errors": 0,
                "malformed": 0,
                "blocked_event": False,
                "blocked_sequence": None,
                "last_poll_at": "2026-12-01T00:00:00+00:00",
                "last_error": None,
                "source_verification": "PENDING_DIRECT_RUNTIME",
                "read_only": True,
                "execution_enabled": False,
                "provenance": {
                    "scope": "IN_MEMORY_BRIDGE_INSTANCE",
                    "process_instance_id": "test-instance",
                    "transition_count": 1,
                    "transition_history_limit": 64,
                    "transition_history_dropped": 0,
                    "transition_history_truncated": False,
                    "oldest_transition_index": 1,
                    "newest_transition_index": 1,
                    "first_reset_required": {"reason": "POLL_OVERFLOW"},
                    "transitions": [{"transition_index": 1, "reason": "POLL_OVERFLOW"}],
                    "blocked_incident_limit": 16,
                    "blocked_incidents": [],
                    "durable": False,
                    "read_only": True,
                },
            }

        def diagnostics(self) -> dict:
            self.calls += 1
            return self.state

        async def poll_once(self) -> int:
            raise AssertionError("diagnostics route must not poll the Bridge")

    runtime = ConsumerRuntime()
    bridge = FakeBridge()
    app = create_app(runtime)
    app.state.openapi_stock_bridge = bridge
    before = repr(bridge.state)

    with TestClient(app) as client:
        response = client.get("/v1/diagnostics/stock-bridge")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "AVAILABLE"
    assert body["read_only"] is True
    assert body["execution_enabled"] is False
    assert body["bridge"]["cursor"] == 44
    assert body["provenance"]["first_reset_required"]["reason"] == "POLL_OVERFLOW"
    assert body["provenance"]["transitions"][0]["transition_index"] == 1
    assert bridge.calls == 1
    assert repr(bridge.state) == before
    assert "CommandLine" not in str(body)
    assert "ExecutablePath" not in str(body)
    assert "raw_fid_values" not in str(body)


def test_stock_bridge_diagnostics_is_unavailable_without_registered_bridge() -> None:
    client = TestClient(create_app())
    response = client.get("/v1/diagnostics/stock-bridge")
    assert response.status_code == 200
    assert response.json() == {
        "status": "UNAVAILABLE",
        "reason": "stock_bridge_reference_not_registered",
        "read_only": True,
        "execution_enabled": False,
    }
