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
        "source_time": None,
        "source_time_quality": "MISSING",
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


def _write_capture_db(path, records: dict | list[dict]) -> None:
    items = records if isinstance(records, list) else [records]
    conn = sqlite3.connect(path)
    try:
        # Faithful required-column subset from schema_v0.1.sql. Production-only
        # foreign-key and CHECK constraints stay represented for tested columns.
        conn.executescript("""
            PRAGMA foreign_keys = ON;
            CREATE TABLE capture_session (
                session_id TEXT PRIMARY KEY,
                started_at TEXT NOT NULL,
                gateway_version TEXT NOT NULL,
                config_hash TEXT NOT NULL,
                host_instance_id TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('RUNNING','CLOSED','CRASHED'))
            );
            CREATE TABLE raw_capture (
                capture_id TEXT PRIMARY KEY,
                store_sequence INTEGER NOT NULL UNIQUE,
                session_id TEXT NOT NULL,
                collector_id TEXT NOT NULL,
                collector_sequence INTEGER NOT NULL,
                source TEXT NOT NULL,
                source_channel TEXT NOT NULL,
                source_endpoint TEXT NOT NULL,
                transport TEXT NOT NULL,
                capture_type TEXT NOT NULL,
                asset_class TEXT,
                market TEXT,
                symbol TEXT,
                request_id TEXT,
                subscription_id TEXT,
                source_time_raw TEXT,
                source_time TEXT,
                source_time_quality TEXT NOT NULL,
                received_at TEXT NOT NULL,
                capture_completed_at TEXT,
                capture_fidelity TEXT NOT NULL CHECK(capture_fidelity IN ('WIRE_EXACT','STRUCTURED_NATIVE')),
                request_context_json TEXT,
                payload_encoding TEXT NOT NULL CHECK(payload_encoding IN ('JSON','UTF8_TEXT','BASE64_BYTES')),
                payload_raw BLOB NOT NULL,
                payload_sha256 TEXT NOT NULL,
                payload_size_bytes INTEGER NOT NULL CHECK(payload_size_bytes >= 0),
                transport_status TEXT NOT NULL,
                validation_json TEXT,
                metadata_json TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY(session_id) REFERENCES capture_session(session_id)
            );
        """)
        conn.execute(
            "INSERT INTO capture_session VALUES (?, ?, ?, ?, ?, ?)",
            ("session-test", "2026-10-19T00:00:00+09:00", "gateway-test", "test-config", "test-host", "CLOSED"),
        )
        for index, item in enumerate(items):
            payload_bytes = json.dumps(
                item["payload_raw"], ensure_ascii=False, sort_keys=True, separators=(",", ":")
            ).encode("utf-8")
            conn.execute(
                """
                INSERT INTO raw_capture (
                    capture_id, store_sequence, session_id, collector_id,
                    collector_sequence, source, source_channel, source_endpoint,
                    transport, capture_type, asset_class, market, symbol, request_id,
                    subscription_id, source_time_raw, source_time, source_time_quality,
                    received_at, capture_completed_at, capture_fidelity,
                    request_context_json, payload_encoding, payload_raw,
                    payload_sha256, payload_size_bytes, transport_status,
                    validation_json, metadata_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item["capture_id"], item["store_sequence"], "session-test",
                    item["collector_id"], item["collector_sequence"],
                    "KIWOOM", "REST", item["source_endpoint"], "HTTPS",
                    "RAW_REST_RESPONSE", "KOREAN_MARKET", item.get("market"),
                    None, item.get("request_id"), None, None,
                    item.get("source_time"), item.get("source_time_quality", "MISSING"),
                    item["received_at"], None, "WIRE_EXACT",
                    json.dumps(item["request_context_json"], sort_keys=True),
                    "JSON", payload_bytes, hashlib.sha256(payload_bytes).hexdigest(),
                    len(payload_bytes), "SUCCESS", None, None,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
        conn.commit()
    finally:
        conn.close()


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


@pytest.mark.parametrize("endpoint", ["ka90005", "ka20001", "ka10051"])
def test_capture_preserves_missing_source_time(endpoint) -> None:
    event = normalize_market_capture(_record(endpoint))[0]
    assert event["source_time"] is None
    assert event["source_time_quality"] == "MISSING"
    assert event["data_quality"] == "PARTIAL"
    if endpoint == "ka90005":
        assert event["quality_report"]["age_basis"] == "EXTERNAL_EVIDENCE_REQUIRED"
        assert event["quality_report"]["source_verification"] == "PENDING_DIRECT_RUNTIME"
    else:
        assert event["quality_report"]["age_basis"] == "RECEIVED_AT_ONLY_NO_SOURCE_TIMESTAMP"
        assert event["quality_report"]["source_verification"] == "SPEC_VERIFIED"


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


def test_poller_requires_explicit_start_sequence(tmp_path) -> None:
    db = tmp_path / "raw.sqlite3"
    _write_capture_db(db, _record("ka20001"))
    with pytest.raises(ValueError, match="start_after_sequence"):
        SQLiteMarketCapturePoller(
            MarketCaptureConsumerIngestor(ConsumerRuntime()),
            database_path=db,
            max_age_seconds=30,
        )


@pytest.mark.asyncio
async def test_sqlite_poller_fails_closed_on_missing_source_time_without_restarting_history(tmp_path) -> None:
    record = _record("ka20001", "KOSPI")
    record["received_at"] = datetime.now(timezone.utc).isoformat()
    db = tmp_path / "raw.sqlite3"
    _write_capture_db(db, record)
    runtime = ConsumerRuntime()
    poller = SQLiteMarketCapturePoller(
        MarketCaptureConsumerIngestor(runtime),
        database_path=db,
        max_age_seconds=30,
        start_after_sequence=0,
        poll_interval_seconds=0.2,
    )
    assert await poller.poll_once() == 0
    assert runtime.market_snapshot("KOSPI") is None
    assert poller.diagnostics()["cursor_policy"] == "EXPLICIT_START_AFTER_SEQUENCE_NO_DURABLE_CHECKPOINT"
    diagnostics = poller.diagnostics()
    assert diagnostics["freshness_basis"] == (
        "PROVIDER_SOURCE_TIME_EXACT_ONLY_300S_PLUS_SEPARATE_RECEIVED_AT_DELIVERY_BOUND"
    )
    assert diagnostics["source_time_max_age_seconds"] == 300.0
    assert diagnostics["source_time_unverified_rows"] == 1
    assert diagnostics["rows_rejected_unverified_source_time"] == 1
    assert diagnostics["database_identity"]["identity_key"]
    assert diagnostics["database_identity_observations"] >= 2


@pytest.mark.asyncio
async def test_distinct_captures_with_same_payload_are_not_collapsed(tmp_path) -> None:
    first = _record("ka20001", "KOSPI")
    first["received_at"] = datetime.now(timezone.utc).isoformat()
    second = dict(first)
    second["capture_id"] = "separate-observation"
    second["store_sequence"] = first["store_sequence"] + 1
    second["collector_sequence"] = first["collector_sequence"] + 1
    second["received_at"] = datetime.now(timezone.utc).isoformat()
    db = tmp_path / "distinct.sqlite3"
    _write_capture_db(db, [first, second])
    runtime = ConsumerRuntime()
    poller = SQLiteMarketCapturePoller(
        MarketCaptureConsumerIngestor(runtime),
        database_path=db,
        max_age_seconds=30,
        start_after_sequence=0,
        poll_interval_seconds=0.2,
    )
    # Both distinct captures are observed, but neither is delivered without
    # an authoritative Source-Time; the cursor still accounts for both rows.
    assert await poller.poll_once() == 0
    assert poller.diagnostics()["rows_seen"] == 2
    assert poller.diagnostics()["rows_rejected_unverified_source_time"] == 2
    assert poller.diagnostics()["duplicate_captures"] == 0


@pytest.mark.asyncio
async def test_sqlite_poller_rejects_ka90005_request_date_cntr_tm_inference(tmp_path) -> None:
    record = _record("ka90005", "KOSPI")
    record["received_at"] = datetime.now(timezone.utc).isoformat()
    db = tmp_path / "unverified-ka90005-time.sqlite3"
    _write_capture_db(db, record)
    runtime = ConsumerRuntime()
    poller = SQLiteMarketCapturePoller(
        MarketCaptureConsumerIngestor(runtime),
        database_path=db,
        max_age_seconds=30,
        start_after_sequence=0,
        poll_interval_seconds=0.2,
    )

    assert await poller.poll_once() == 0
    assert runtime.market_snapshot("KOSPI") is None
    diagnostics = poller.diagnostics()
    assert diagnostics["source_time_unverified_rows"] == 1
    assert diagnostics["rows_rejected_unverified_source_time"] == 1
    assert diagnostics["rows_rejected_stale_source_time"] == 0
    assert diagnostics["source_time_checked_rows"] == 0


@pytest.mark.asyncio
async def test_missing_provider_source_time_is_not_replaced_by_received_at(tmp_path) -> None:
    record = _record("ka20001", "KOSPI")
    record["received_at"] = datetime.now(timezone.utc).isoformat()
    record["source_time"] = None
    record["source_time_quality"] = "MISSING"
    db = tmp_path / "missing-source-time.sqlite3"
    _write_capture_db(db, record)
    runtime = ConsumerRuntime()
    poller = SQLiteMarketCapturePoller(
        MarketCaptureConsumerIngestor(runtime),
        database_path=db,
        max_age_seconds=30,
        start_after_sequence=0,
        poll_interval_seconds=0.2,
    )

    assert await poller.poll_once() == 0
    assert runtime.market_snapshot("KOSPI") is None
    diagnostics = poller.diagnostics()
    assert diagnostics["source_time_unverified_rows"] == 1
    assert diagnostics["rows_rejected_unverified_source_time"] == 1
    assert diagnostics["source_time_max_age_seconds"] == 300.0
    assert diagnostics["source_time_policy"].endswith("NO_RECEIVED_AT_SUBSTITUTE")


def test_exact_source_time_gate_uses_fixed_300_second_threshold(tmp_path) -> None:
    record = _record("ka20001", "KOSPI")
    now = datetime.now(timezone.utc)
    record["received_at"] = now.isoformat()
    db = tmp_path / "exact-source-time.sqlite3"
    _write_capture_db(db, record)
    poller = SQLiteMarketCapturePoller(
        MarketCaptureConsumerIngestor(ConsumerRuntime()),
        database_path=db,
        max_age_seconds=30,
        start_after_sequence=0,
        poll_interval_seconds=0.2,
    )

    # Synthetic gate-level EXACT input only; no target endpoint is thereby
    # approved to emit Source-Time.
    fresh_event = {
        "source_time": (now - timedelta(seconds=290)).isoformat(),
        "source_time_quality": "EXACT",
    }
    stale_event = {
        "source_time": (now - timedelta(seconds=301)).isoformat(),
        "source_time_quality": "EXACT",
    }

    assert poller._freshness_gate(record, [fresh_event]) is True
    assert poller._freshness_gate(record, [stale_event]) is False
    diagnostics = poller.diagnostics()
    assert diagnostics["source_time_checked_rows"] == 2
    assert diagnostics["rows_rejected_stale_source_time"] == 1


def test_received_at_delivery_bound_is_independent_of_source_time(tmp_path) -> None:
    record = _record("ka20001", "KOSPI")
    now = datetime.now(timezone.utc)
    record["received_at"] = (now - timedelta(seconds=31)).isoformat()
    db = tmp_path / "independent-received-age.sqlite3"
    _write_capture_db(db, record)
    poller = SQLiteMarketCapturePoller(
        MarketCaptureConsumerIngestor(ConsumerRuntime()),
        database_path=db,
        max_age_seconds=30,
        start_after_sequence=0,
        poll_interval_seconds=0.2,
    )

    exact_event = {
        "source_time": (now - timedelta(seconds=50)).isoformat(),
        "source_time_quality": "EXACT",
    }
    assert poller._freshness_gate(record, [exact_event]) is False
    diagnostics = poller.diagnostics()
    assert diagnostics["source_time_checked_rows"] == 1
    assert diagnostics["rows_rejected_stale_source_time"] == 0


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
    poller = SQLiteMarketCapturePoller(
        MarketCaptureConsumerIngestor(ConsumerRuntime()),
        database_path=db,
        max_age_seconds=30,
        start_after_sequence=0,
        poll_interval_seconds=0.2,
    )
    assert await poller.poll_once() == 0
    assert poller.diagnostics()["integrity_failures"] == 1


def test_diagnostics_endpoint_is_disabled_without_capture_db() -> None:
    with TestClient(create_app(ConsumerRuntime())) as client:
        response = client.get("/v1/diagnostics/market-ingest")
    assert response.status_code == 200
    assert response.json()["status"] == "DISABLED"
    assert response.json()["production_requests_enabled"] is False