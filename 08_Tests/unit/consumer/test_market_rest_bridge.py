from __future__ import annotations

import asyncio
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
from ai_kiwoom_gateway.consumer import runtime as consumer_runtime_module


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
                    None, item.get("request_id"), None, None, None, "MISSING",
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


@pytest.mark.parametrize("endpoint", ["ka20001", "ka10051"])
def test_capture_preserves_missing_source_time(endpoint) -> None:
    event = normalize_market_capture(_record(endpoint))[0]
    assert event["source_time"] is None
    assert event["source_time_quality"] == "MISSING"
    assert event["quality_report"]["age_basis"] == "RECEIVED_AT_ONLY_NO_SOURCE_TIMESTAMP"
    assert event["quality_report"]["source_verification"] == "SPEC_VERIFIED"
    assert event["data_quality"] == "PARTIAL"


@pytest.mark.parametrize(
    ("age_seconds", "expected"),
    [
        (0.0, True),
        (0.001, True),
        (299.999, True),
        (300.0, True),
        (300.001, False),
    ],
)
def test_poller_freshness_gate_uses_received_at_age_boundary(
    tmp_path, age_seconds: float, expected: bool
) -> None:
    """The current policy accepts inclusive 0..max_age boundaries using RECEIVED_AT."""
    from unittest.mock import patch

    from ai_kiwoom_gateway.consumer.market_rest_bridge import (
        MAX_MARKET_CAPTURE_AGE_SECONDS,
    )

    record = _record("ka20001", "KOSPI")
    record["received_at"] = (
        datetime(2026, 10, 28, 3, 0, 0, tzinfo=timezone.utc)
        - timedelta(seconds=age_seconds)
    ).isoformat()
    _write_capture_db(tmp_path / "freshness.db", record)
    runtime = ConsumerRuntime()
    ingestor = MarketCaptureConsumerIngestor(
        runtime,
        freshness_gate=lambda _record, _events: True,
    )
    poller = SQLiteMarketCapturePoller(
        ingestor,
        database_path=tmp_path / "freshness.db",
        start_after_sequence=0,
        max_age_seconds=MAX_MARKET_CAPTURE_AGE_SECONDS,
    )

    fixed_now = datetime(2026, 10, 28, 3, 0, 0, tzinfo=timezone.utc)
    with patch(
        "ai_kiwoom_gateway.consumer.market_rest_bridge.datetime"
    ) as mock_datetime:
        mock_datetime.now.return_value = fixed_now
        mock_datetime.fromisoformat = datetime.fromisoformat
        mock_datetime.side_effect = lambda *args, **kwargs: datetime(*args, **kwargs)
        assert poller._freshness_gate(record, []) is expected


@pytest.mark.parametrize(
    ("received_at", "expected"),
    [
        ("2026-10-28T03:00:01+00:00", False),
        ("not-a-timestamp", False),
        ("2026-10-28T03:00:00", False),
    ],
)
def test_poller_freshness_gate_fails_closed_for_future_or_invalid_received_at(
    tmp_path, received_at: str, expected: bool
) -> None:
    from ai_kiwoom_gateway.consumer.market_rest_bridge import (
        MAX_MARKET_CAPTURE_AGE_SECONDS,
    )

    record = _record("ka20001", "KOSPI")
    record["received_at"] = received_at
    _write_capture_db(tmp_path / "invalid-freshness.db", record)
    runtime = ConsumerRuntime()
    ingestor = MarketCaptureConsumerIngestor(
        runtime,
        freshness_gate=lambda _record, _events: True,
    )
    poller = SQLiteMarketCapturePoller(
        ingestor,
        database_path=tmp_path / "invalid-freshness.db",
        start_after_sequence=0,
        max_age_seconds=MAX_MARKET_CAPTURE_AGE_SECONDS,
    )

    assert poller._freshness_gate(record, []) is expected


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
async def test_sqlite_poller_reads_verified_raw_capture_without_restarting_history(tmp_path) -> None:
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
    assert await poller.poll_once() == 1
    assert runtime.market_snapshot("KOSPI") is not None
    assert poller.diagnostics()["cursor_policy"] == "EXPLICIT_START_AFTER_SEQUENCE_NO_DURABLE_CHECKPOINT"
    assert poller.diagnostics()["freshness_basis"] == "RECEIVED_AT_AGE_ONLY"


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
    # Both distinct captures are ingested; poll_once returns accepted event count.
    assert await poller.poll_once() == 2
    assert poller.diagnostics()["rows_seen"] == 2
    assert poller.diagnostics()["duplicate_captures"] == 0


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



def _blocked_program_event() -> dict:
    return {
        "event_type": "PROGRAM_FLOW",
        "symbol": None,
        "market": "KOSPI",
        "source_time": "2026-10-24T10:00:00+09:00",
        "received_at": "2026-10-24T10:00:01+09:00",
        "data_quality": "INVALID",
        "quality_report": {
            "gate_action": "BLOCK",
            "continuity_status": "NOT_APPLICABLE",
        },
        "lineage": {"store_sequence": 10},
        "payload": {"private_detail_must_not_be_exposed": "synthetic-only"},
    }


def _accepted_program_event() -> dict:
    return {
        "event_type": "PROGRAM_FLOW",
        "symbol": None,
        "market": "KOSPI",
        "source_time": "2026-10-24T10:00:00+09:00",
        "received_at": "2026-10-24T10:00:01+09:00",
        "data_quality": "PARTIAL",
        "quality_report": {
            "gate_action": "DEGRADED",
            "continuity_status": "NOT_APPLICABLE",
        },
        "lineage": {"store_sequence": 10},
        "payload": {
            "arbitrage": {"net_buy_amount": 100},
            "non_arbitrage": {"net_buy_amount": 50},
            "total": {"net_buy_amount": 150},
            "context": {"kospi200_index_point": "1126.12", "basis": "0.15"},
        },
    }


def test_market_ingest_diagnostics_distinguishes_disabled_feed_from_no_runtime_events() -> None:
    with TestClient(create_app(ConsumerRuntime())) as client:
        response = client.get("/v1/diagnostics/market-ingest")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "DISABLED"
    assert body["production_requests_enabled"] is False
    assert body["runtime_market_snapshots"]["read_only"] is True
    assert body["runtime_market_snapshots"]["execution_enabled"] is False
    assert body["runtime_market_snapshots"]["raw_payloads_exposed"] is False
    for market in ("KOSPI", "KOSDAQ"):
        state = body["runtime_market_snapshots"]["markets"][market]
        assert state["snapshot_available"] is False
        assert state["snapshot_completeness"] == "MISSING"
        assert state["observed_event_count"] == 0
        assert state["reason_code"] == "NO_MARKET_EVENTS_OBSERVED"


def test_market_ingest_diagnostics_reports_observed_blocked_event_without_snapshot() -> None:
    runtime = ConsumerRuntime()
    asyncio.run(runtime.ingest_event(_blocked_program_event()))

    with TestClient(create_app(runtime)) as client:
        body = client.get("/v1/diagnostics/market-ingest").json()

    state = body["runtime_market_snapshots"]["markets"]["KOSPI"]
    assert state["snapshot_available"] is False
    assert state["bundle_available"] is True
    assert state["readiness_state"] == "HOLD"
    assert state["observed_event_count"] == 1
    assert state["reason_code"] == "OBSERVED_EVENTS_WITHOUT_SNAPSHOT"
    assert state["observed_events"][0]["event_type"] == "PROGRAM_FLOW"
    assert state["observed_events"][0]["gate_action"] == "BLOCK"
    assert "payload" not in state["observed_events"][0]
    assert "private_detail_must_not_be_exposed" not in str(state)


def test_market_ingest_diagnostics_reports_available_partial_snapshot_and_generations() -> None:
    runtime = ConsumerRuntime()
    asyncio.run(runtime.ingest_event(_accepted_program_event()))

    with TestClient(create_app(runtime)) as client:
        body = client.get("/v1/diagnostics/market-ingest").json()

    state = body["runtime_market_snapshots"]["markets"]["KOSPI"]
    assert state["snapshot_available"] is True
    assert state["snapshot_completeness"] == "PARTIAL"
    assert state["bundle_available"] is True
    assert state["readiness_state"] == "DEGRADED"
    assert state["generation"] == 1
    assert state["snapshot_generation"] == 1
    assert state["reason_code"] == "SNAPSHOT_AVAILABLE"
    assert state["component_status"]["primary_market_index"]["status"] == "MISSING"
    assert state["component_status"]["investor_flow"]["status"] == "MISSING"


@pytest.mark.asyncio
async def test_runtime_rejection_diagnostics_classifies_unsupported_event_without_payload() -> None:
    runtime = ConsumerRuntime()
    assert await runtime.ingest_event({
        "event_type": "UNRECOGNIZED_PRIVATE_TEXT",
        "payload": {"private_detail_must_not_be_exposed": "fixture"},
    }) is False
    diag = runtime.ingest_diagnostics()
    assert diag["false_returns"] == 1
    assert diag["false_return_reason_counts"] == {"UNSUPPORTED_EVENT_TYPE": 1}
    assert diag["false_returns_by_event_type"] == {"UNSUPPORTED": {"UNSUPPORTED_EVENT_TYPE": 1}}
    assert diag["last_false_return"] == {"reason_code": "UNSUPPORTED_EVENT_TYPE", "event_type": "UNSUPPORTED"}
    assert "private_detail_must_not_be_exposed" not in str(diag)
    assert diag["raw_payloads_exposed"] is False


@pytest.mark.asyncio
async def test_runtime_rejection_diagnostics_classifies_missing_market_identity() -> None:
    runtime = ConsumerRuntime()
    event = _accepted_program_event()
    event["market"] = None
    assert await runtime.ingest_event(event) is False
    diag = runtime.ingest_diagnostics()
    assert diag["false_return_reason_counts"] == {"MARKET_IDENTITY_MISSING": 1}
    assert diag["false_returns_by_event_type"]["PROGRAM_FLOW"] == {"MARKET_IDENTITY_MISSING": 1}
    assert diag["false_returns_by_market"] == {}


@pytest.mark.asyncio
async def test_runtime_rejection_diagnostics_classifies_quality_gate_block_by_market() -> None:
    runtime = ConsumerRuntime()
    assert await runtime.ingest_event(_blocked_program_event()) is False
    diag = runtime.ingest_diagnostics()
    assert diag["false_return_reason_counts"] == {"QUALITY_GATE_BLOCKED": 1}
    assert diag["false_returns_by_market"] == {"KOSPI": {"QUALITY_GATE_BLOCKED": 1}}
    assert diag["last_false_return"] == {"reason_code": "QUALITY_GATE_BLOCKED", "event_type": "PROGRAM_FLOW", "market": "KOSPI"}


@pytest.mark.asyncio
async def test_runtime_rejection_diagnostics_classifies_non_monotonic_market_event() -> None:
    runtime = ConsumerRuntime()
    assert await runtime.ingest_event(_accepted_program_event()) is True
    stale = _accepted_program_event()
    stale["payload"]["total"]["net_buy_amount"] = 999999
    assert await runtime.ingest_event(stale) is False
    diag = runtime.ingest_diagnostics()
    assert diag["accepted_returns"] == 1
    assert diag["false_returns"] == 1
    assert diag["false_return_reason_counts"] == {"MARKET_EVENT_NOT_NEWER": 1}
    assert diag["false_returns_by_market"] == {"KOSPI": {"MARKET_EVENT_NOT_NEWER": 1}}


@pytest.mark.asyncio
async def test_runtime_rejection_diagnostics_classifies_missing_sector_market() -> None:
    runtime = ConsumerRuntime()
    event = {
        "event_type": "SECTOR_INDEX", "market": None, "symbol": "001",
        "source_time": "2026-10-24T10:00:00+09:00",
        "received_at": "2026-10-24T10:00:01+09:00",
        "data_quality": "PARTIAL", "quality_report": {"gate_action": "DEGRADED"},
        "payload": {},
    }
    assert await runtime.ingest_event(event) is False
    assert runtime.ingest_diagnostics()["false_return_reason_counts"] == {"SECTOR_MARKET_IDENTITY_MISSING": 1}


def test_market_ingest_diagnostics_exposes_runtime_false_return_reason_counts() -> None:
    import asyncio
    runtime = ConsumerRuntime()
    asyncio.run(runtime.ingest_event(_blocked_program_event()))
    with TestClient(create_app(runtime)) as client:
        body = client.get("/v1/diagnostics/market-ingest").json()
    diag = body["consumer_runtime"]
    assert diag["false_returns"] == 1
    assert diag["false_return_reason_counts"] == {"QUALITY_GATE_BLOCKED": 1}
    assert diag["false_returns_by_market"]["KOSPI"] == {"QUALITY_GATE_BLOCKED": 1}
    assert diag["counter_scope"] == "PROCESS_LOCAL_RESET_ON_RESTART"
    assert "private_detail_must_not_be_exposed" not in str(diag)


# Additional coverage for the remaining ConsumerRuntime false-return branches.
def _accepted_sector_index_event(market: str = "KOSPI", store_sequence: int = 20) -> dict:
    return {
        "event_type": "SECTOR_INDEX",
        "market": market,
        "symbol": "001",
        "source_time": "2026-10-24T10:00:00+09:00",
        "received_at": "2026-10-24T10:00:01+09:00",
        "data_quality": "PARTIAL",
        "quality_report": {
            "gate_action": "DEGRADED",
            "continuity_status": "NOT_APPLICABLE",
        },
        "lineage": {"store_sequence": store_sequence},
        "payload": {
            "index": {"value": "100", "change": "1", "change_pct": "1.0"},
            "private_test_detail": "must-not-be-exposed",
        },
    }


@pytest.mark.asyncio
async def test_runtime_rejection_diagnostics_classifies_missing_sector_symbol() -> None:
    runtime = ConsumerRuntime()
    event = _accepted_sector_index_event()
    event["symbol"] = None

    assert await runtime.ingest_event(event) is False

    diag = runtime.ingest_diagnostics()
    assert diag["false_return_reason_counts"] == {"SECTOR_SYMBOL_MISSING": 1}
    assert diag["false_returns_by_market"] == {
        "KOSPI": {"SECTOR_SYMBOL_MISSING": 1}
    }
    assert diag["last_false_return"] == {
        "reason_code": "SECTOR_SYMBOL_MISSING",
        "event_type": "SECTOR_INDEX",
        "market": "KOSPI",
    }
    assert "must-not-be-exposed" not in str(diag)


@pytest.mark.asyncio
async def test_runtime_rejection_diagnostics_classifies_missing_stock_symbol() -> None:
    runtime = ConsumerRuntime()
    event = {
        "event_type": "TRADE_PRINT",
        "symbol": None,
        "source_time": "2026-10-24T10:00:00+09:00",
        "received_at": "2026-10-24T10:00:01+09:00",
        "data_quality": "PARTIAL",
        "quality_report": {"gate_action": "DEGRADED"},
        "lineage": {"store_sequence": 21},
        "payload": {"private_test_detail": "must-not-be-exposed"},
    }

    assert await runtime.ingest_event(event) is False

    diag = runtime.ingest_diagnostics()
    assert diag["false_return_reason_counts"] == {"SYMBOL_MISSING": 1}
    assert diag["false_returns_by_event_type"] == {
        "TRADE_PRINT": {"SYMBOL_MISSING": 1}
    }
    assert "must-not-be-exposed" not in str(diag)


@pytest.mark.asyncio
async def test_runtime_rejection_diagnostics_classifies_market_snapshot_not_built(
    monkeypatch,
) -> None:
    runtime = ConsumerRuntime()
    monkeypatch.setattr(
        consumer_runtime_module,
        "build_market_snapshot",
        lambda **kwargs: None,
    )

    assert await runtime.ingest_event(_accepted_program_event()) is False

    diag = runtime.ingest_diagnostics()
    assert diag["false_return_reason_counts"] == {"MARKET_SNAPSHOT_NOT_BUILT": 1}
    assert diag["false_returns_by_market"] == {
        "KOSPI": {"MARKET_SNAPSHOT_NOT_BUILT": 1}
    }
    assert diag["last_false_return"]["reason_code"] == "MARKET_SNAPSHOT_NOT_BUILT"


@pytest.mark.asyncio
async def test_runtime_rejection_diagnostics_classifies_sector_snapshot_not_built(
    monkeypatch,
) -> None:
    runtime = ConsumerRuntime()
    monkeypatch.setattr(
        consumer_runtime_module,
        "build_sector_snapshot",
        lambda **kwargs: None,
    )

    assert await runtime.ingest_event(
        _accepted_sector_index_event(market="KOSDAQ")
    ) is False

    diag = runtime.ingest_diagnostics()
    assert diag["false_return_reason_counts"] == {"SECTOR_SNAPSHOT_NOT_BUILT": 1}
    assert diag["false_returns_by_market"] == {
        "KOSDAQ": {"SECTOR_SNAPSHOT_NOT_BUILT": 1}
    }
    assert diag["last_false_return"] == {
        "reason_code": "SECTOR_SNAPSHOT_NOT_BUILT",
        "event_type": "SECTOR_INDEX",
        "market": "KOSDAQ",
    }
    assert "must-not-be-exposed" not in str(diag)


@pytest.mark.asyncio
async def test_runtime_rejection_diagnostics_classifies_non_monotonic_sector_event(
    monkeypatch,
) -> None:
    runtime = ConsumerRuntime()

    def _sector_snapshot(*, market, sector_code, **kwargs):
        return {
            "market": market,
            "sector_code": sector_code,
            "relative_strength": None,
        }

    async def _skip_bundle_publish(*, asset, symbol) -> None:
        return None

    monkeypatch.setattr(
        consumer_runtime_module, "build_sector_snapshot", _sector_snapshot
    )
    monkeypatch.setattr(runtime, "_publish_bundle", _skip_bundle_publish)
    event = _accepted_sector_index_event(market="KOSPI", store_sequence=22)

    assert await runtime.ingest_event(event) is True
    assert await runtime.ingest_event(dict(event)) is False

    diag = runtime.ingest_diagnostics()
    assert diag["accepted_returns"] == 1
    assert diag["false_returns"] == 1
    assert diag["false_return_reason_counts"] == {"SECTOR_EVENT_NOT_NEWER": 1}
    assert diag["false_returns_by_market"] == {
        "KOSPI": {"SECTOR_EVENT_NOT_NEWER": 1}
    }


@pytest.mark.asyncio
async def test_runtime_rejection_diagnostics_classifies_latest_event_state_rejected() -> None:
    class _RejectingState:
        def ingest(self, event) -> bool:
            return False

    runtime = ConsumerRuntime(state=_RejectingState())
    event = {
        "event_type": "TRADE_PRINT",
        "symbol": "005930",
        "source_time": "2026-10-24T10:00:00+09:00",
        "received_at": "2026-10-24T10:00:01+09:00",
        "data_quality": "PARTIAL",
        "quality_report": {"gate_action": "DEGRADED"},
        "lineage": {"store_sequence": 23},
        "payload": {"private_test_detail": "must-not-be-exposed"},
    }

    assert await runtime.ingest_event(event) is False

    diag = runtime.ingest_diagnostics()
    assert diag["false_return_reason_counts"] == {
        "LATEST_EVENT_STATE_REJECTED": 1
    }
    assert diag["false_returns_by_event_type"] == {
        "TRADE_PRINT": {"LATEST_EVENT_STATE_REJECTED": 1}
    }
    assert "must-not-be-exposed" not in str(diag)


def test_market_ingest_diagnostics_allowlists_nested_component_status(monkeypatch) -> None:
    runtime = ConsumerRuntime()
    private_marker = "PRIVATE_NESTED_COMPONENT_DETAIL_DO_NOT_EXPOSE"
    injected_snapshot = {
        "market": "KOSPI",
        "snapshot_time": "2026-10-24T10:00:00+09:00",
        "data_quality": {"market_snapshot_completeness": "PARTIAL"},
        "component_status": {
            "program_flow": {
                "status": "PARTIAL",
                "gate_action": "DEGRADED",
                "source_endpoint": "private-endpoint-value",
                "unexpected_nested_field": private_marker,
            },
            "primary_market_index": {
                "status": private_marker,
                "gate_action": private_marker,
                "source_endpoint": private_marker,
            },
            "unexpected_component": {"private": private_marker},
        },
    }

    monkeypatch.setattr(runtime, "market_snapshot", lambda market: injected_snapshot)
    monkeypatch.setattr(
        runtime, "quality_state", lambda *, asset, symbol: {"events": []}
    )
    monkeypatch.setattr(runtime, "bundle", lambda *, asset, symbol: None)

    with TestClient(create_app(runtime)) as client:
        response = client.get("/v1/diagnostics/market-ingest")

    assert response.status_code == 200
    state = response.json()["runtime_market_snapshots"]["markets"]["KOSPI"]
    components = state["component_status"]
    assert components["program_flow"] == {
        "status": "PARTIAL",
        "source_endpoint": "ka90005",
        "gate_action": "DEGRADED",
    }
    assert components["primary_market_index"] == {
        "status": "UNKNOWN",
        "source_endpoint": "ka20001",
    }
    assert components["breadth"] == {
        "status": "UNKNOWN",
        "source_endpoint": "ka20001",
    }
    assert components["investor_flow"] == {
        "status": "UNKNOWN",
        "source_endpoint": "ka10051",
    }
    assert "unexpected_component" not in components
    assert "unexpected_nested_field" not in str(components)
    assert "private-endpoint-value" not in str(components)
    assert private_marker not in str(state)


@pytest.mark.parametrize("capture_enabled", [False, True])
def test_market_ingest_diagnostics_has_bounded_top_level_schema_and_safe_event_metadata(
    monkeypatch, capture_enabled: bool
) -> None:
    """The public diagnostics response must not pass through arbitrary event metadata."""
    runtime = ConsumerRuntime()
    private_marker = "PRIVATE_TOP_LEVEL_DIAGNOSTIC_MARKER"
    injected_event = {
        "event_type": "PROGRAM_FLOW",
        "data_quality": "PARTIAL",
        "gate_action": "DEGRADED",
        "source_time": "2026-10-24T10:00:00+09:00",
        "received_at": "2026-10-24T10:00:01+09:00",
        "store_sequence": 10,
        "payload": {"private": private_marker},
        "unexpected_nested": {"private": private_marker},
        "secret": private_marker,
    }
    snapshot = {
        "market": "KOSPI",
        "snapshot_time": "2026-10-24T10:00:01+09:00",
        "data_quality": {"market_snapshot_completeness": "PARTIAL"},
        "component_status": {},
    }
    monkeypatch.setattr(runtime, "market_snapshot", lambda market: snapshot if capture_enabled else None)
    monkeypatch.setattr(
        runtime,
        "quality_state",
        lambda *, asset, symbol: {"events": [injected_event] if symbol == "KOSPI" else []},
    )
    monkeypatch.setattr(runtime, "bundle", lambda *, asset, symbol: None)
    if capture_enabled:
        # The endpoint checks both poller and ingestor presence. Fake objects expose
        # only a minimal, safe diagnostics method; this does not perform I/O.
        class _FakePoller:
            def diagnostics(self):
                return {"status": "READY", "safe_marker": "OK"}

        class _FakeIngestor:
            def diagnostics(self):
                return {"status": "READY", "safe_marker": "OK"}

        app = create_app(runtime)
        app.state.market_capture_poller = _FakePoller()
        app.state.market_capture_ingestor = _FakeIngestor()
    else:
        app = create_app(runtime)

    with TestClient(app) as client:
        response = client.get("/v1/diagnostics/market-ingest")

    assert response.status_code == 200
    body = response.json()
    assert set(body).issubset({
        "status", "read_only", "execution_enabled", "production_requests_enabled",
        "reason", "poller", "ingestor", "runtime_market_snapshots", "consumer_runtime",
    })
    assert body["read_only"] is True
    assert body["execution_enabled"] is False
    diagnostics = body["runtime_market_snapshots"]
    assert set(diagnostics).issubset({
        "markets", "read_only", "execution_enabled", "raw_payloads_exposed"
    })
    event_items = diagnostics["markets"]["KOSPI"]["observed_events"]
    assert len(event_items) == 1
    assert set(event_items[0]).issubset({
        "event_type", "data_quality", "gate_action", "source_time",
        "received_at", "store_sequence",
    })
    assert "payload" not in event_items[0]
    assert "unexpected_nested" not in str(body)
    assert "secret" not in str(body)
    assert private_marker not in str(body)


@pytest.mark.parametrize(
    ("market", "scenario"),
    [
        ("KOSDAQ", "blocked_without_snapshot"),
        ("KOSDAQ", "partial_snapshot"),
    ],
)
def test_market_ingest_diagnostics_reports_kosdaq_positive_and_negative_states(
    monkeypatch, market: str, scenario: str
) -> None:
    runtime = ConsumerRuntime()
    event = {
        "event_type": "PROGRAM_FLOW",
        "market": market,
        "symbol": None,
        "source_time": "2026-10-24T10:00:00+09:00",
        "received_at": "2026-10-24T10:00:01+09:00",
        "data_quality": "INVALID" if scenario == "blocked_without_snapshot" else "PARTIAL",
        "quality_report": {
            "gate_action": "BLOCK" if scenario == "blocked_without_snapshot" else "DEGRADED",
            "continuity_status": "NOT_APPLICABLE",
        },
        "lineage": {"store_sequence": 20},
        "payload": {"private_test_detail": "must-not-be-exposed"},
    }
    if scenario == "blocked_without_snapshot":
        snapshot = None
        expected_reason = "OBSERVED_EVENTS_WITHOUT_SNAPSHOT"
        expected_available = False
    else:
        snapshot = {
            "market": market,
            "snapshot_time": "2026-10-24T10:00:01+09:00",
            "data_quality": {"market_snapshot_completeness": "PARTIAL"},
            "component_status": {
                "primary_market_index": {"status": "MISSING"},
                "investor_flow": {"status": "MISSING"},
            },
        }
        expected_reason = "SNAPSHOT_AVAILABLE"
        expected_available = True
    monkeypatch.setattr(runtime, "market_snapshot", lambda requested_market: snapshot if requested_market == market else None)
    monkeypatch.setattr(
        runtime,
        "quality_state",
        lambda *, asset, symbol: {"events": [event] if symbol == market else []},
    )
    monkeypatch.setattr(runtime, "bundle", lambda *, asset, symbol: None)

    app = create_app(runtime)
    with TestClient(app) as client:
        body = client.get("/v1/diagnostics/market-ingest").json()

    state = body["runtime_market_snapshots"]["markets"][market]
    assert state["snapshot_available"] is expected_available
    assert state["reason_code"] == expected_reason
    assert state["observed_event_count"] == 1
    assert "must-not-be-exposed" not in str(body)
    assert set(body["runtime_market_snapshots"]["markets"]) == {"KOSPI", "KOSDAQ"}
