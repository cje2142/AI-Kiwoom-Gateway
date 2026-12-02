import asyncio

from fastapi.testclient import TestClient

from ai_kiwoom_gateway.consumer.app import create_app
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


def test_source_identity_is_read_only_and_reports_loaded_module_origins() -> None:
    from pathlib import Path

    from ai_kiwoom_gateway.consumer.source_identity import build_source_identity

    report = build_source_identity(Path(__file__).resolve().parents[2])

    assert report["schema_version"] == "consumer-source-identity-0.1"
    assert report["status"] == "READ_ONLY_DIAGNOSTIC"
    assert report["claim_scope"] == "IMPORT_ORIGIN_AND_CURRENT_DISK_FINGERPRINTS"
    assert report["memory_byte_identity"] == "NOT_PROVEN"
    assert report["secrets_or_environment_values_emitted"] is False
    assert report["command_line_emitted"] is False
    assert report["database_paths_emitted"] is False

    modules = {row["module"]: row for row in report["modules"]}
    assert set(modules) == {
        "ai_kiwoom_gateway.consumer.openapi_stock_bridge",
        "ai_kiwoom_gateway.consumer.runtime",
        "ai_kiwoom_gateway.consumer.app",
        "ai_kiwoom_gateway.quality.realtime_common",
    }
    for row in modules.values():
        assert row["loaded_in_sys_modules"] is True
        assert row["module_file"]["status"] == "PRESENT"
        assert len(row["module_file"]["sha256"]) == 64
        assert len(row["module_file"]["git_blob_sha1"]) == 40


def test_source_identity_format_is_single_line_json() -> None:
    import json

    from ai_kiwoom_gateway.consumer.source_identity import (
        build_source_identity,
        format_source_identity,
    )

    rendered = format_source_identity(build_source_identity())
    assert "\\n" not in rendered
    parsed = json.loads(rendered)
    assert parsed["status"] == "READ_ONLY_DIAGNOSTIC"
