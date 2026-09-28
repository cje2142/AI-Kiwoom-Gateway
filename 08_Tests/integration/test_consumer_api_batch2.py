import asyncio

from fastapi.testclient import TestClient

from ai_kiwoom_gateway.consumer.app import create_app
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime


def _trade(gate="ACCEPT", quality="VERIFIED", seq=1):
    return {
        "event_type": "FUTURES_TRADE_PRINT",
        "symbol": "A016C000",
        "market": "KRX",
        "source_time": f"2026-09-24T10:00:0{seq}+09:00",
        "received_at": f"2026-09-24T10:00:0{seq}+09:00",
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
        "data_quality": quality,
        "quality_report": {
            "gate_action": gate,
            "continuity_status": "CONTIGUOUS",
        },
        "lineage": {"store_sequence": seq},
    }


def _book():
    return {
        "event_type": "FUTURES_ORDERBOOK_SNAPSHOT",
        "symbol": "A016C000",
        "market": "KRX",
        "source_time": "2026-09-24T10:00:02+09:00",
        "received_at": "2026-09-24T10:00:02+09:00",
        "payload": {
            "levels": [{
                "level": 1,
                "ask": {"price_native_signed": "+101", "quantity_contract": 10},
                "bid": {"price_native_signed": "-99", "quantity_contract": 30},
            }],
            "summary": {
                "best_ask_native_signed": "+101",
                "best_bid_native_signed": "-99",
            },
            "price_sign_semantics": "VERIFIED_DIRECTION_PREFIX",
        },
        "data_quality": "VERIFIED",
        "quality_report": {
            "gate_action": "ACCEPT",
            "continuity_status": "CONTIGUOUS",
        },
        "lineage": {"store_sequence": 2},
    }


def test_capabilities_are_machine_readable_and_do_not_overpromise_market_snapshot() -> None:
    client = TestClient(create_app())
    response = client.get("/v1/capabilities")
    assert response.status_code == 200
    body = response.json()
    assert body["execution_enabled"] is False
    assert body["broker_native_fields_exposed"] is False
    assert body["data_products"]["consumer_bundle"] == "AVAILABLE"
    assert body["data_products"]["market_snapshot"] == "AVAILABLE"
    assert body["market_snapshot_components"]["breadth"] == "AVAILABLE_DIRECT_RUNTIME"
    assert body["market_snapshot_components"]["aggregate_investor_flow"] == "AVAILABLE_DIRECT_RUNTIME"
    assert "market_snapshot" in body["consumer_profiles"]["AI_MARKET_MASTER"]["available_now"]


def test_bundle_rest_and_ws_include_readiness() -> None:
    runtime = ConsumerRuntime()
    asyncio.run(runtime.ingest_event(_trade()))
    asyncio.run(runtime.ingest_event(_book()))
    app = create_app(runtime)

    with TestClient(app) as client:
        response = client.get("/v1/bundle/futures/A016C000")
        assert response.status_code == 200
        assert response.json()["readiness"]["state"] == "READY"

        with client.websocket_connect(
            "/v1/ws/bundle/futures/A016C000"
        ) as websocket:
            message = websocket.receive_json()
            assert message["type"] == "CONSUMER_BUNDLE"
            assert message["payload"]["readiness"]["state"] == "READY"


def test_first_blocked_event_produces_hold_bundle_without_snapshot() -> None:
    runtime = ConsumerRuntime()
    asyncio.run(runtime.ingest_event(_trade(
        gate="BLOCK",
        quality="INVALID",
    )))
    client = TestClient(create_app(runtime))
    response = client.get("/v1/bundle/futures/A016C000")
    assert response.status_code == 200
    body = response.json()
    assert body["snapshot"] is None
    assert body["readiness"]["state"] == "HOLD"
