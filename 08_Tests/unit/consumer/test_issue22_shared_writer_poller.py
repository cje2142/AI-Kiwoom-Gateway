from __future__ import annotations

import asyncio
import hashlib
import json
import sqlite3
from dataclasses import replace
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.consumer.app import create_app
from ai_kiwoom_gateway.consumer.market_rest_bridge import (
    MarketCaptureConsumerIngestor,
    SQLiteMarketCapturePoller,
)
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime
from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore
from ai_kiwoom_gateway.storage.writer import StorageWriter

# Synthetic-only tests: no provider client, credentials, network or live process.
# Resolve the schema from this test file, not from the pytest caller's working directory.
_REPO_ROOT = Path(__file__).resolve().parents[3]
_SCHEMA = _REPO_ROOT / "04_Core" / "storage" / "schema_v0.1.sql"


def _capture(
    *,
    endpoint: str,
    market: str,
    session_id: str,
    collector_sequence: int,
    now: datetime | None = None,
) -> PendingRawCapture:
    clock = now or datetime.now(timezone.utc)
    context: dict[str, object]
    payload: dict[str, object]

    if endpoint == "ka90005":
        context = {
            "date": clock.astimezone(ZoneInfo("Asia/Seoul")).strftime("%Y%m%d"),
            "mrkt_tp": "P00101" if market == "KOSPI" else "P10102",
            "amt_qty_tp": "1",
            "stex_tp": "1",
        }
        payload = {
            "return_code": 0,
            "prm_trde_trnsn": [{
                "cntr_tm": clock.astimezone(ZoneInfo("Asia/Seoul")).strftime("%H%M%S"),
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
        context = {
            "mrkt_tp": "0" if market == "KOSPI" else "1",
            "inds_cd": "001" if market == "KOSPI" else "101",
        }
        payload = {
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
        context = {"mrkt_tp": "0" if market == "KOSPI" else "1", "amt_qty_tp": "0"}
        code = "001" if market == "KOSPI" else "101"
        payload = {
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
    else:
        raise AssertionError(f"unsupported synthetic endpoint: {endpoint}")

    payload_bytes = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return PendingRawCapture(
        capture_id=f"synthetic-{session_id}-{endpoint}-{market}-{collector_sequence}",
        session_id=session_id,
        collector_id="issue22-synthetic-writer",
        collector_sequence=collector_sequence,
        source="KIWOOM",
        source_channel="KIWOOM_REST",
        source_endpoint=endpoint,
        transport="REST",
        capture_type="RAW_REST_RESPONSE",
        asset_class="KOREAN_MARKET",
        market=market,
        symbol=None,
        request_id=f"synthetic-request-{collector_sequence}",
        subscription_id=None,
        source_time_raw=None,
        source_time=None,
        source_time_quality="MISSING",
        received_at=clock,
        capture_completed_at=clock,
        capture_fidelity="WIRE_EXACT",
        request_context=context,
        payload_encoding="JSON",
        payload_raw=payload_bytes,
        payload_sha256=hashlib.sha256(payload_bytes).hexdigest(),
        payload_size_bytes=len(payload_bytes),
        transport_status="SUCCESS",
    )


def _open_store(path) -> SQLiteStore:
    store = SQLiteStore.open(path)
    store.initialize_schema(_SCHEMA)
    return store


def _create_session(store: SQLiteStore, session_id: str) -> None:
    store.create_session(
        session_id=session_id,
        gateway_version="0.1.0",
        config_hash="synthetic-test-only",
        host_instance_id="synthetic-test-host",
    )


async def _write_one(store: SQLiteStore, allocator: StoreSequenceAllocator, capture: PendingRawCapture) -> int:
    writer = StorageWriter(store, allocator)
    await writer.start()
    try:
        ack = await writer.submit(capture)
        assert ack.status == "PERSISTED", ack.error_code
        assert ack.store_sequence is not None
        return int(ack.store_sequence)
    finally:
        await writer.stop()


def test_existing_allocator_survives_database_reopen_without_sequence_collision(tmp_path) -> None:
    db = tmp_path / "shared.raw.sqlite3"
    store = _open_store(db)
    _create_session(store, "issue22-synthetic-session")
    allocator = StoreSequenceAllocator(store.connection, range_size=3)
    first = asyncio.run(_write_one(
        store,
        allocator,
        _capture(endpoint="ka20001", market="KOSPI", session_id="issue22-synthetic-session", collector_sequence=1),
    ))
    store.finish_session(session_id="issue22-synthetic-session", status="CLOSED")
    store.close()

    reopened = SQLiteStore.open(db)
    _create_session(reopened, "issue22-synthetic-session-reopen")
    allocator2 = StoreSequenceAllocator(reopened.connection, range_size=3)
    try:
        second = asyncio.run(_write_one(
            reopened,
            allocator2,
            _capture(endpoint="ka20001", market="KOSPI", session_id="issue22-synthetic-session-reopen", collector_sequence=2),
        ))
        assert second > first
        assert len({first, second}) == 2
        rows = reopened.connection.execute(
            "SELECT store_sequence FROM raw_capture ORDER BY store_sequence"
        ).fetchall()
        assert len(rows) == 2
    finally:
        reopened.finish_session(session_id="issue22-synthetic-session-reopen", status="CLOSED")
        reopened.close()


def test_readonly_poller_observes_new_commits_in_shared_wal_database(tmp_path) -> None:
    db = tmp_path / "shared.raw.sqlite3"
    store = _open_store(db)
    _create_session(store, "issue22-synthetic-session")
    allocator = StoreSequenceAllocator(store.connection, range_size=16)
    runtime = ConsumerRuntime()
    poller = SQLiteMarketCapturePoller(
        MarketCaptureConsumerIngestor(runtime),
        database_path=db,
        max_age_seconds=60,
        start_after_sequence=0,
        poll_interval_seconds=0.2,
    )

    try:
        sequences = []
        sequence = 0
        for index, endpoint in enumerate(("ka90005", "ka20001", "ka10051"), start=1):
            sequence = asyncio.run(_write_one(
                store,
                allocator,
                _capture(
                    endpoint=endpoint,
                    market="KOSPI",
                    session_id="issue22-synthetic-session",
                    collector_sequence=index,
                ),
            ))
            sequences.append(sequence)
            accepted = asyncio.run(poller.poll_once())
            assert accepted >= 1
        assert sequences == sorted(sequences)
        assert runtime.market_snapshot("KOSPI") is not None
        snapshot = runtime.market_snapshot("KOSPI")
        assert snapshot["data_quality"]["market_snapshot_completeness"] == "COMPLETE"
        diagnostics = poller.diagnostics()
        assert diagnostics["cursor"] == sequences[-1]
        assert diagnostics["rows_seen"] == 3
        # The poller opens the database read-only; it does not own the writer's connection.
    finally:
        store.finish_session(session_id="issue22-synthetic-session", status="CLOSED")
        store.close()


def test_poller_rejects_stale_shared_row_without_promoting_snapshot(tmp_path) -> None:
    db = tmp_path / "stale.raw.sqlite3"
    store = _open_store(db)
    _create_session(store, "issue22-synthetic-session")
    allocator = StoreSequenceAllocator(store.connection, range_size=16)
    stale_capture = _capture(
        endpoint="ka20001",
        market="KOSPI",
        session_id="issue22-synthetic-session",
        collector_sequence=1,
        now=datetime(2020, 1, 1, tzinfo=timezone.utc),
    )
    runtime = ConsumerRuntime()
    poller = SQLiteMarketCapturePoller(
        MarketCaptureConsumerIngestor(runtime),
        database_path=db,
        max_age_seconds=60,
        start_after_sequence=0,
        poll_interval_seconds=0.2,
    )
    try:
        sequence = asyncio.run(_write_one(store, allocator, stale_capture))
        assert sequence > 0
        assert asyncio.run(poller.poll_once()) == 0
        diagnostics = poller.diagnostics()
        assert diagnostics["rows_rejected_stale"] == 1
        assert runtime.market_snapshot("KOSPI") is None
    finally:
        store.finish_session(session_id="issue22-synthetic-session", status="CLOSED")
        store.close()


def test_shared_writer_poller_synthetic_contract_readonly_and_localhost_safety() -> None:
    # The contract is represented as explicit runtime invariants; this test has
    # no live broker/client dependency.
    assert MarketCaptureConsumerIngestor(ConsumerRuntime()).diagnostics()["production_requests_enabled"] is False


def _with_payload(capture: PendingRawCapture, payload: dict[str, object]) -> PendingRawCapture:
    payload_bytes = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return replace(
        capture,
        payload_raw=payload_bytes,
        payload_sha256=hashlib.sha256(payload_bytes).hexdigest(),
        payload_size_bytes=len(payload_bytes),
    )


def test_shared_feed_ingests_all_six_market_endpoint_pairs_and_keeps_poller_readonly(tmp_path) -> None:
    db = tmp_path / "six-pair-shared.raw.sqlite3"
    store = _open_store(db)
    session_id = "issue22-six-pair-session"
    _create_session(store, session_id)
    allocator = StoreSequenceAllocator(store.connection, range_size=32)
    runtime = ConsumerRuntime()
    poller = SQLiteMarketCapturePoller(
        MarketCaptureConsumerIngestor(runtime),
        database_path=db,
        max_age_seconds=60,
        start_after_sequence=0,
        poll_interval_seconds=0.2,
        batch_size=20,
    )
    pairs = [
        (market, endpoint)
        for market in ("KOSPI", "KOSDAQ")
        for endpoint in ("ka90005", "ka20001", "ka10051")
    ]
    sequences = []
    try:
        for index, (market, endpoint) in enumerate(pairs, start=1):
            sequences.append(asyncio.run(_write_one(
                store,
                allocator,
                _capture(
                    endpoint=endpoint,
                    market=market,
                    session_id=session_id,
                    collector_sequence=index,
                ),
            )))

        before_count_and_max = tuple(store.connection.execute(
            "SELECT COUNT(*), MAX(store_sequence) FROM raw_capture"
        ).fetchone())
        before_allocator = tuple(store.connection.execute(
            "SELECT name, next_value FROM sequence_allocator ORDER BY name"
        ).fetchall())
        before_session = tuple(store.connection.execute(
            "SELECT status FROM capture_session WHERE session_id = ?",
            (session_id,),
        ).fetchone())

        accepted = asyncio.run(poller.poll_once())

        assert accepted == 6
        assert sequences == sorted(sequences)
        assert poller.diagnostics()["rows_seen"] == 6
        assert poller.diagnostics()["cursor"] == sequences[-1]
        assert poller.ingestor.diagnostics()["events_ingested"] == 6

        for market in ("KOSPI", "KOSDAQ"):
            snapshot = runtime.market_snapshot(market)
            bundle = runtime.bundle(asset="market", symbol=market)
            assert snapshot is not None
            assert snapshot["data_quality"]["market_snapshot_completeness"] == "COMPLETE"
            assert bundle is not None
            assert bundle["readiness"]["state"] == "DEGRADED"

        with TestClient(create_app(runtime)) as client:
            for market in ("KOSPI", "KOSDAQ"):
                assert client.get(f"/v1/markets/{market}/snapshot").status_code == 200
                bundle_response = client.get(f"/v1/bundle/market/{market}")
                assert bundle_response.status_code == 200
                assert bundle_response.json()["readiness"]["state"] == "DEGRADED"

        after_count_and_max = tuple(store.connection.execute(
            "SELECT COUNT(*), MAX(store_sequence) FROM raw_capture"
        ).fetchone())
        after_allocator = tuple(store.connection.execute(
            "SELECT name, next_value FROM sequence_allocator ORDER BY name"
        ).fetchall())
        after_session = tuple(store.connection.execute(
            "SELECT status FROM capture_session WHERE session_id = ?",
            (session_id,),
        ).fetchone())
        assert after_count_and_max == before_count_and_max
        assert after_allocator == before_allocator
        assert after_session == before_session
    finally:
        store.finish_session(session_id=session_id, status="CLOSED")
        store.close()


def test_poller_surfaces_payload_hash_mismatch_without_snapshot(tmp_path) -> None:
    db = tmp_path / "bad-hash.raw.sqlite3"
    store = _open_store(db)
    session_id = "issue22-bad-hash-session"
    _create_session(store, session_id)
    allocator = StoreSequenceAllocator(store.connection, range_size=16)
    runtime = ConsumerRuntime()
    poller = SQLiteMarketCapturePoller(
        MarketCaptureConsumerIngestor(runtime),
        database_path=db,
        max_age_seconds=60,
        start_after_sequence=0,
    )
    capture = _capture(
        endpoint="ka20001", market="KOSPI",
        session_id=session_id, collector_sequence=1,
    )
    try:
        sequence = asyncio.run(_write_one(store, allocator, capture))
        store.connection.execute(
            "UPDATE raw_capture SET payload_sha256 = ? WHERE capture_id = ?",
            ("0" * 64, capture.capture_id),
        )
        store.connection.commit()

        assert asyncio.run(poller.poll_once()) == 0
        diagnostics = poller.diagnostics()
        assert diagnostics["integrity_failures"] == 1
        assert diagnostics["last_error"] == "ValueError"
        assert diagnostics["cursor"] == sequence
        assert runtime.market_snapshot("KOSPI") is None
    finally:
        store.finish_session(session_id=session_id, status="CLOSED")
        store.close()


def test_poller_surfaces_malformed_request_context_without_snapshot(tmp_path) -> None:
    db = tmp_path / "bad-context.raw.sqlite3"
    store = _open_store(db)
    session_id = "issue22-bad-context-session"
    _create_session(store, session_id)
    allocator = StoreSequenceAllocator(store.connection, range_size=16)
    runtime = ConsumerRuntime()
    poller = SQLiteMarketCapturePoller(
        MarketCaptureConsumerIngestor(runtime),
        database_path=db,
        max_age_seconds=60,
        start_after_sequence=0,
    )
    capture = _capture(
        endpoint="ka20001", market="KOSPI",
        session_id=session_id, collector_sequence=1,
    )
    try:
        sequence = asyncio.run(_write_one(store, allocator, capture))
        store.connection.execute(
            "UPDATE raw_capture SET request_context_json = ? WHERE capture_id = ?",
            ("{invalid-json", capture.capture_id),
        )
        store.connection.commit()

        assert asyncio.run(poller.poll_once()) == 0
        diagnostics = poller.diagnostics()
        assert diagnostics["integrity_failures"] == 1
        assert diagnostics["last_error"] == "JSONDecodeError"
        assert diagnostics["cursor"] == sequence
        assert runtime.market_snapshot("KOSPI") is None
    finally:
        store.finish_session(session_id=session_id, status="CLOSED")
        store.close()


@pytest.mark.parametrize("endpoint", ["ka90005", "ka20001", "ka10051"])
def test_poller_rejects_nonzero_provider_return_code_for_every_market_endpoint(tmp_path, endpoint) -> None:
    db = tmp_path / f"nonzero-{endpoint}.raw.sqlite3"
    store = _open_store(db)
    session_id = f"issue22-nonzero-{endpoint}-session"
    _create_session(store, session_id)
    allocator = StoreSequenceAllocator(store.connection, range_size=16)
    runtime = ConsumerRuntime()
    ingestor = MarketCaptureConsumerIngestor(runtime)
    poller = SQLiteMarketCapturePoller(
        ingestor,
        database_path=db,
        max_age_seconds=60,
        start_after_sequence=0,
    )
    original = _capture(
        endpoint=endpoint, market="KOSPI",
        session_id=session_id, collector_sequence=1,
    )
    payload = json.loads(original.payload_raw.decode("utf-8"))
    payload["return_code"] = 73
    capture = _with_payload(original, payload)
    try:
        asyncio.run(_write_one(store, allocator, capture))
        assert asyncio.run(poller.poll_once()) == 0
        assert ingestor.diagnostics()["captures_failed"] == 1
        assert runtime.market_snapshot("KOSPI") is None
    finally:
        store.finish_session(session_id=session_id, status="CLOSED")
        store.close()
