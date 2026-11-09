import asyncio
from datetime import datetime

from fastapi.testclient import TestClient

from ai_kiwoom_gateway.consumer.app import create_app
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime


def _program():
    return {
        "event_type": "PROGRAM_FLOW",
        "symbol": None,
        "market": "KOSPI",
        "source_time": "2026-09-24T10:05:00+09:00",
        "received_at": "2026-09-24T10:05:01+09:00",
        "data_quality": "PARTIAL",
        "quality_report": {
            "gate_action": "DEGRADED",
            "continuity_status": "NOT_APPLICABLE",
        },
        "lineage": {"store_sequence": 5, "row_index": 0},
        "payload": {
            "arbitrage": {"net_buy_amount": 100},
            "non_arbitrage": {"net_buy_amount": 200},
            "total": {"net_buy_amount": 300},
            "context": {
                "kospi200_index_point": "1126.12",
                "basis": "0.15",
            },
        },
    }


def _test_clock() -> datetime:
    return datetime.fromisoformat("2026-09-24T10:05:02+09:00")


def test_market_snapshot_and_bundle_are_exposed_as_degraded() -> None:
    runtime = ConsumerRuntime(clock=_test_clock)
    asyncio.run(runtime.ingest_event(_program()))
    with TestClient(create_app(runtime)) as client:
        snap = client.get("/v1/markets/KOSPI/snapshot")
        assert snap.status_code == 200
        assert snap.json()["program_flow"]["total_net_buy"] == 300

        bundle = client.get("/v1/bundle/market/KOSPI")
        assert bundle.status_code == 200
        assert bundle.json()["readiness"]["state"] == "DEGRADED"

        caps = client.get("/v1/capabilities").json()
        assert caps["data_products"]["market_snapshot"] == "AVAILABLE"
        assert caps["market_snapshot_components"]["breadth"] == "AVAILABLE_DIRECT_RUNTIME"


def test_market_bundle_websocket_sends_compact_degraded_state() -> None:
    runtime = ConsumerRuntime(clock=_test_clock)
    asyncio.run(runtime.ingest_event(_program()))
    with TestClient(create_app(runtime)) as client:
        with client.websocket_connect(
            "/v1/ws/bundle/market/KOSPI"
        ) as websocket:
            message = websocket.receive_json()
            assert message["type"] == "CONSUMER_BUNDLE"
            assert message["payload"]["readiness"]["state"] == "DEGRADED"
