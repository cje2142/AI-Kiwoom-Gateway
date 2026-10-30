from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from ai_kiwoom_gateway.consumer.app import (
    _snapshot_ws_delivery,
    create_app,
)
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime


NOW = datetime(2026, 10, 30, 3, 0, 0, tzinfo=timezone.utc)


def _stamp(age_seconds: int = 10) -> str:
    return (NOW - timedelta(seconds=age_seconds)).isoformat()


def _snapshot(*, source_age: int | None = 10, complete: bool = False) -> dict:
    received = _stamp(1)
    source = _stamp(source_age) if source_age is not None else None
    status = "VERIFIED" if complete else "PARTIAL"
    components = {
        "program_flow": {
            "status": status,
            "source_time": source,
            "received_at": received,
        },
        "primary_market_index": {
            "status": "VERIFIED" if complete else "MISSING",
            "source_time": source if complete else None,
            "received_at": received if complete else None,
        },
        "breadth": {
            "status": "VERIFIED" if complete else "MISSING",
            "source_time": source if complete else None,
            "received_at": received if complete else None,
        },
        "investor_flow": {
            "status": "VERIFIED" if complete else "MISSING",
            "source_time": source if complete else None,
            "received_at": received if complete else None,
        },
    }
    return {
        "market": "KOSPI",
        "snapshot_time": _stamp(1),
        "data_quality": {
            "market_snapshot_completeness": "COMPLETE" if complete else "PARTIAL"
        },
        "component_status": components,
        "market_index": {"value": 3000},
    }


def _runtime(snapshot: dict) -> ConsumerRuntime:
    runtime = ConsumerRuntime(clock=lambda: NOW)
    runtime._market["KOSPI"] = snapshot
    return runtime


def test_market_snapshot_rest_adds_unverified_headers_without_changing_body() -> None:
    snapshot = _snapshot(source_age=None, complete=False)
    runtime = _runtime(snapshot)

    with TestClient(create_app(runtime)) as client:
        response = client.get("/v1/markets/KOSPI/snapshot")

    assert response.status_code == 200
    assert response.json() == snapshot
    assert response.headers["x-market-snapshot-freshness"] == "UNVERIFIED"
    assert response.headers["x-market-snapshot-decision-eligible"] == "false"
    assert response.headers["x-market-snapshot-reason"] == "SOURCE_TIMESTAMP_UNAVAILABLE"


def test_market_snapshot_rest_marks_complete_fresh_snapshot_eligible() -> None:
    snapshot = _snapshot(source_age=10, complete=True)
    runtime = _runtime(snapshot)

    with TestClient(create_app(runtime)) as client:
        response = client.get("/v1/markets/KOSPI/snapshot")

    assert response.status_code == 200
    assert response.json() == snapshot
    assert response.headers["x-market-snapshot-freshness"] == "FRESH"
    assert response.headers["x-market-snapshot-decision-eligible"] == "true"
    assert response.headers["x-market-snapshot-reason"] == "FRESH"


def test_market_websocket_delivery_drops_stale_source_time_even_if_received_recently() -> None:
    snapshot = _snapshot(source_age=301, complete=False)
    runtime = _runtime(snapshot)
    queued_payload = {"market": "KOSPI", "sentinel": "queued-stale-payload"}

    delivered = _snapshot_ws_delivery(
        runtime,
        asset="market",
        symbol="KOSPI",
        queued_payload=queued_payload,
    )

    assert delivered is None
    assert runtime.market_snapshot_freshness("KOSPI")["reason_code"] == (
        "COMPONENT_TIMESTAMP_STALE"
    )


def test_market_websocket_delivery_uses_current_fresh_runtime_snapshot() -> None:
    snapshot = _snapshot(source_age=10, complete=True)
    runtime = _runtime(snapshot)
    queued_payload = {"market": "KOSPI", "sentinel": "older-queued-payload"}

    delivered = _snapshot_ws_delivery(
        runtime,
        asset="market",
        symbol="KOSPI",
        queued_payload=queued_payload,
    )

    assert delivered == {
        "payload": snapshot,
        "freshness": {
            "status": "FRESH",
            "reason_code": "FRESH",
            "age_seconds": 1.0,
            "decision_eligible": True,
        },
    }
    assert delivered["payload"] is not queued_payload


def test_non_market_websocket_delivery_keeps_queued_payload_behavior() -> None:
    runtime = _runtime(_snapshot(source_age=301, complete=False))
    queued_payload = {"symbol": "005930", "sentinel": "stock-payload"}

    delivered = _snapshot_ws_delivery(
        runtime,
        asset="stock",
        symbol="005930",
        queued_payload=queued_payload,
    )

    assert delivered == {"payload": queued_payload}
    assert delivered["payload"] is queued_payload



def test_market_websocket_delivery_marks_unverified_payload_as_display_only() -> None:
    snapshot = _snapshot(source_age=None, complete=False)
    runtime = _runtime(snapshot)
    queued_payload = {"market": "KOSPI", "sentinel": "queued-payload"}

    delivered = _snapshot_ws_delivery(
        runtime,
        asset="market",
        symbol="KOSPI",
        queued_payload=queued_payload,
    )

    assert delivered is not None
    assert delivered["payload"] == snapshot
    assert delivered["freshness"]["status"] == "UNVERIFIED"
    assert delivered["freshness"]["decision_eligible"] is False


def test_market_websocket_initial_message_includes_unverified_freshness_metadata() -> None:
    snapshot = _snapshot(source_age=None, complete=False)
    runtime = _runtime(snapshot)

    with TestClient(create_app(runtime)) as client:
        with client.websocket_connect("/v1/ws/market/KOSPI") as websocket:
            message = websocket.receive_json()

    assert message["type"] == "SNAPSHOT"
    assert message["payload"] == snapshot
    assert message["freshness"]["status"] == "UNVERIFIED"
    assert message["freshness"]["decision_eligible"] is False
