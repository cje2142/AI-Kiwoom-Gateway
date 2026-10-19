from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from ai_kiwoom_gateway.consumer.app import create_app
from ai_kiwoom_gateway.consumer.market_rest_bridge import (
    MarketCaptureConsumerIngestor,
    MarketCaptureIngestionError,
    SQLiteMarketCapturePoller,
    normalize_market_capture,
)
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime


def _record(endpoint: str, market: str = "KOSPI") -> dict:
    base = {
        "capture_id": f"capture-{endpoint}-{market}",
        "collector_id": "synthetic-test",
        "collector_sequence": 1,
        "store_sequence": 10,
        "request_id": "request-1",
        "received_at": "2026-10-19T10:00:00+09:00",
        "request_context_json": {},
        "payload_raw": {},
        "source_endpoint": endpoint,
    }
    if endpoint == "ka90005":
        base["request_context_json"] = {
            "date": "20261019",
            "mrkt_tp": "P00101" if market == "KOSPI" else "P10102",
            "amt_qty_tp": "1",
            "stex_tp": "1",
        }
        base["payload_raw"] = {
            "return_code": 0,
            "prm_trde_trnsn": [{
                "cntr_tm": "100000",
                "dfrt_trde_sel": "1",
                "dfrt_trde_buy": "2",
                "dfrt_trde_netprps": "1",
                "ndiffpro_trde_sel": "1",
                "ndiffpro_trde_buy": "2",
                "ndiffpro_trde_netprps": "1",
                "dfrt_trde_sell_qty": "1",
                "dfrt_trde_buy_qty": "2",
                "dfrt_trde_netprps_qty": "1",
                "ndiffpro_trde_sell_qty": "1",
                "ndiffpro_trde_buy_qty": "2",
                "ndiffpro_trde_netprps_qty": "1",
                "all_sel": "2",
                "all_buy": "4",
                "all_netprps": "2",
                "kospi200": "112612",
                "basis": "0.15",
            }],
        }
    elif endpoint == "ka20001":
        base["request_context_json"] = {
            "mrkt_tp": "0" if market == "KOSPI" else "1",
            "inds_cd": "001" if market == "KOSPI" else "101",
        }
        base["payload_raw"] = {
            "return_code": 0,
            "cur_prc": "1126.12",
            "pred_pre": "1.23",
            "flu_rt": "0.11",
            "trde_qty": "100",
            "trde_prica": "200",
            "trde_frmatn_stk_num": "1000",
            "upl": "1",
            "rising": "400",
            "stdns": "50",
            "fall": "500",
            "lst": "0",
        }
    elif endpoint == "ka10051":
        base["request_context_json"] = {
            "mrkt_tp": "0" if market == "KOSPI" else "1",
            "amt_qty_tp": "0",
        }
        code = "001" if market == "KOSPI" else "101"
        base["payload_raw"] = {
            "return_code": 0,
            "inds_netprps": [{
                "inds_cd": code,
                "inds_nm": market,
                "frgnr_netprps": "1",
                "orgn_netprps": "2",
                "ind_netprps": "-3",
                "sc_netprps": "0",
                "insrnc_netprps": "0",
                "invtrt_netprps": "0",
                "bank_netprps": "0",
                "endw_netprps": "0",
                "samo_fund_netprps": "0",
                "etc_corp_netprps": "0",
                "natn_netprps": "0",
            }],
        }
    return base


@pytest.mark.parametrize("market", ["KOSPI", "KOSDAQ"])
@pytest.mark.parametrize(
    ("endpoint", "expected_type"),
    [
        ("ka90005", "PROGRAM_FLOW"),
        ("ka20001", "MARKET_INDEX_BREADTH"),
        ("ka10051", "MARKET_INVESTOR_FLOW"),
    ],
)
def test_capture_to_market_event_mapping(endpoint, expected_type, market) -> None:
    events = normalize_market_capture(
        _record(endpoint, market),
        normalized_at=datetime(2026, 10, 19, 1, 0, tzinfo=timezone.utc),
    )
    assert len(events) == 1
    assert events[0]["event_type"] == expected_type
    assert events[0]["market"] == market
    assert events[0]["quality_report"]["gate_action"] != "BLOCK"
    assert events[0]["lineage"]["capture_id"] == f"capture-{endpoint}-{market}"


@pytest.mark.parametrize("endpoint", ["ka20001", "ka10051"])
def test_capture_preserves_missing_source_time(endpoint) -> None:
    event = normalize_market_capture(_record(endpoint))[0]
    assert event["source_time"] is None
    assert event["source_time_quality"] == "MISSING"
    assert event["quality_report"]["age_basis"] == "RECEIVED_AT_ONLY_NO_SOURCE_TIMESTAMP"
    assert event["quality_report"]["source_verification"] == "SPEC_VERIFIED"
    assert event["data_quality"] == "PARTIAL"


def test_unknown_endpoint_is_rejected() -> None:
    with pytest.raises(MarketCaptureIngestionError, match="unsupported"):
        normalize_market_capture(_record("order-api"))


def test_missing_capture_lineage_is_rejected() -> None:
    record = _record("ka20001")
    del record["capture_id"]
    with pytest.raises(MarketCaptureIngestionError, match="lineage"):
        normalize_market_capture(record)


def test_naive_received_at_is_rejected() -> None:
    record = _record("ka20001")
    record["received_at"] = "2026-10-19T10:00:00"
    with pytest.raises(MarketCaptureIngestionError, match="timezone-aware"):
        normalize_market_capture(record)


def test_provider_error_is_rejected() -> None:
    record = _record("ka20001")
    record["payload_raw"]["return_code"] = 123
    with pytest.raises(MarketCaptureIngestionError, match="normalization failed"):
        normalize_market_capture(record)


@pytest.mark.asyncio
async def test_ingestor_fails_closed_without_freshness_gate() -> None:
    runtime = ConsumerRuntime()
    bridge = MarketCaptureConsumerIngestor(runtime)
    with pytest.raises(MarketCaptureIngestionError, match="freshness gate"):
        await bridge.ingest_capture(_record("ka20001", "KOSPI"))
    assert runtime.market_snapshot("KOSPI") is None


@pytest.mark.asyncio
async def test_ingestor_rejects_capture_when_freshness_gate_fails() -> None:
    runtime = ConsumerRuntime()
    bridge = MarketCaptureConsumerIngestor(
        runtime,
        freshness_gate=lambda record, events: False,
    )
    with pytest.raises(MarketCaptureIngestionError, match="freshness gate rejected"):
        await bridge.ingest_capture(_record("ka20001", "KOSPI"))
    assert runtime.market_snapshot("KOSPI") is None


@pytest.mark.asyncio
async def test_ingestor_builds_partial_snapshot_only_after_freshness_gate() -> None:
    runtime = ConsumerRuntime()
    bridge = MarketCaptureConsumerIngestor(
        runtime,
        freshness_gate=lambda record, events: True,
    )
    assert await bridge.ingest_capture(_record("ka20001", "KOSPI")) == 1
    snapshot = runtime.market_snapshot("KOSPI")
    assert snapshot is not None
    assert snapshot["data_quality"]["market_snapshot_completeness"] == "PARTIAL"
    bundle = runtime.bundle(asset="market", symbol="KOSPI")
    assert bundle is not None
    assert bundle["constraints"]["read_only"] is True
    assert bundle["constraints"]["execution_enabled"] is False
    assert bundle["readiness"]["state"] in {"DEGRADED", "HOLD"}
    assert bridge.diagnostics()["production_requests_enabled"] is False


def test_ingestor_has_no_production_request_capability() -> None:
    diag = MarketCaptureConsumerIngestor(ConsumerRuntime()).diagnostics()
    assert diag["production_requests_enabled"] is False
    assert diag["read_only"] is True
    assert diag["execution_enabled"] is False


@pytest.mark.asyncio
async def test_three_fresh_components_produce_complete_market_snapshot() -> None:
    runtime = ConsumerRuntime()
    ingestor = MarketCaptureConsumerIngestor(
        runtime,
        freshness_gate=lambda record, events: True,
    )
    for endpoint in ("ka90005", "ka20001", "ka10051"):
        assert await ingestor.ingest_capture(_record(endpoint, "KOSPI")) == 1

    snapshot = runtime.market_snapshot("KOSPI")
    assert snapshot is not None
    assert snapshot["data_quality"]["market_snapshot_completeness"] == "COMPLETE"
    assert snapshot["component_status"]["program_flow"]["gate_action"] == "DEGRADED"
    assert snapshot["component_status"]["primary_market_index"]["gate_action"] == "DEGRADED"
    assert snapshot["component_status"]["investor_flow"]["gate_action"] == "DEGRADED"
    # COMPLETE means component coverage only; DQ/production freshness remains
    # degraded until separate production-series evidence is approved.


def _write_capture_db(path, record: dict | list[dict]) -> None:
    records = record if isinstance(record, list) else [record]
    conn = sqlite3.connect(path)
    try:
        conn.execute("""
            CREATE TABLE raw_capture (
                capture_id TEXT PRIMARY KEY,
                store_sequence INTEGER NOT NULL,
                collector_id TEXT NOT NULL,
                collector_sequence INTEGER NOT NULL,
                request_id TEXT,
                source_endpoint TEXT NOT NULL,
                received_at TEXT NOT NULL,
                request_context_json TEXT,
                payload_raw BLOB NOT NULL,
                payload_sha256 TEXT NOT NULL,
                payload_size_bytes INTEGER NOT NULL
            )
        """)
        for item in records:
            payload_bytes = json.dumps(item["payload_raw"]).encode("utf-8")
            conn.execute(
                """
                INSERT INTO raw_capture (
                    capture_id, store_sequence, collector_id, collector_sequence,
                    request_id, source_endpoint, received_at, request_context_json,
                    payload_raw, payload_sha256, payload_size_bytes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item["capture_id"],
                    item["store_sequence"],
                    item["collector_id"],
                    item["collector_sequence"],
                    item["request_id"],
                    item["source_endpoint"],
                    item["received_at"],
                    json.dumps(item["request_context_json"]),
                    payload_bytes,
                    hashlib.sha256(payload_bytes).hexdigest(),
                    len(payload_bytes),
                ),
            )
        conn.commit()
    finally:
        conn.close()


def test_sqlite_poller_rejects_database_without_capture_schema(tmp_path) -> None:
    db = tmp_path / "wrong.sqlite3"
    sqlite3.connect(db).close()
    with pytest.raises(ValueError, match="raw_capture table"):
        SQLiteMarketCapturePoller(
            MarketCaptureConsumerIngestor(ConsumerRuntime()),
            database_path=db,
            max_age_seconds=30,
        )


@pytest.mark.asyncio
async def test_sqlite_poller_reads_only_existing_recent_capture(tmp_path) -> None:
    record = _record("ka20001", "KOSPI")
    record["received_at"] = datetime.now(timezone.utc).isoformat()
    db = tmp_path / "raw.sqlite3"
    _write_capture_db(db, record)

    runtime = ConsumerRuntime()
    ingestor = MarketCaptureConsumerIngestor(runtime)
    poller = SQLiteMarketCapturePoller(
        ingestor,
        database_path=db,
        max_age_seconds=30,
        poll_interval_seconds=0.2,
    )
    assert await poller.poll_once() == 1
    assert runtime.market_snapshot("KOSPI") is not None
    assert poller.diagnostics()["read_only_database"] is True
    assert poller.diagnostics()["production_requests_enabled"] is False


@pytest.mark.asyncio
async def test_sqlite_poller_rejects_stale_capture(tmp_path) -> None:
    record = _record("ka20001", "KOSPI")
    record["received_at"] = (
        datetime.now(timezone.utc) - timedelta(minutes=10)
    ).isoformat()
    db = tmp_path / "stale.sqlite3"
    _write_capture_db(db, record)

    runtime = ConsumerRuntime()
    poller = SQLiteMarketCapturePoller(
        MarketCaptureConsumerIngestor(runtime),
        database_path=db,
        max_age_seconds=5,
        poll_interval_seconds=0.2,
    )
    assert await poller.poll_once() == 0
    assert runtime.market_snapshot("KOSPI") is None
    assert poller.diagnostics()["rows_rejected_stale"] == 1


@pytest.mark.asyncio
async def test_sqlite_poller_deduplicates_replayed_capture_rows(tmp_path) -> None:
    first = _record("ka20001", "KOSPI")
    first["received_at"] = datetime.now(timezone.utc).isoformat()
    duplicate = dict(first)
    duplicate["capture_id"] = "capture-duplicate"
    duplicate["store_sequence"] = first["store_sequence"] + 1
    duplicate["collector_sequence"] = first["collector_sequence"] + 1
    db = tmp_path / "duplicate.sqlite3"
    _write_capture_db(db, [first, duplicate])

    runtime = ConsumerRuntime()
    poller = SQLiteMarketCapturePoller(
        MarketCaptureConsumerIngestor(runtime),
        database_path=db,
        max_age_seconds=30,
        poll_interval_seconds=0.2,
    )
    assert await poller.poll_once() == 1
    assert runtime.market_snapshot("KOSPI") is not None
    assert poller.diagnostics()["duplicate_captures"] == 1



@pytest.mark.asyncio
async def test_sqlite_poller_rejects_payload_integrity_mismatch(tmp_path) -> None:
    record = _record("ka20001", "KOSPI")
    record["received_at"] = datetime.now(timezone.utc).isoformat()
    db = tmp_path / "tampered.sqlite3"
    _write_capture_db(db, record)
    conn = sqlite3.connect(db)
    try:
        conn.execute(
            "UPDATE raw_capture SET payload_raw = ? WHERE capture_id = ?",
            (b'{"return_code":0}', record["capture_id"]),
        )
        conn.commit()
    finally:
        conn.close()

    runtime = ConsumerRuntime()
    poller = SQLiteMarketCapturePoller(
        MarketCaptureConsumerIngestor(runtime),
        database_path=db,
        max_age_seconds=30,
        poll_interval_seconds=0.2,
    )
    assert await poller.poll_once() == 0
    assert runtime.market_snapshot("KOSPI") is None
    assert poller.diagnostics()["integrity_failures"] == 1


def test_diagnostics_endpoint_is_disabled_without_capture_db() -> None:
    with TestClient(create_app(ConsumerRuntime())) as client:
        response = client.get("/v1/diagnostics/market-ingest")
    assert response.status_code == 200
    assert response.json()["status"] == "DISABLED"
    assert response.json()["production_requests_enabled"] is False
