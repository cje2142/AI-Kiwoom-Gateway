from __future__ import annotations

import asyncio
from dataclasses import replace
import hashlib
import json
import sqlite3
import pytest

from ai_kiwoom_gateway.errors import StorageError
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.consumer.market_rest_bridge import (
    MarketCaptureConsumerIngestor,
    SQLiteMarketCapturePoller,
)
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime
from ai_kiwoom_gateway.consumer.market_feed_state import MarketFeedStateStore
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
        assert diagnostics["ingestion_failure_reasons"] == {"FRESHNESS_GATE_REJECTED": 1}
        assert runtime.market_snapshot("KOSPI") is None
    finally:
        store.finish_session(session_id="issue22-synthetic-session", status="CLOSED")
        store.close()


def test_shared_writer_poller_synthetic_contract_readonly_and_localhost_safety() -> None:
    # The contract is represented as explicit runtime invariants; this test has
    # no live broker/client dependency.
    assert MarketCaptureConsumerIngestor(ConsumerRuntime()).diagnostics()["production_requests_enabled"] is False

def _record_from_capture(capture: PendingRawCapture, *, store_sequence: int) -> dict[str, object]:
    return {
        "capture_id": capture.capture_id,
        "collector_id": capture.collector_id,
        "collector_sequence": capture.collector_sequence,
        "store_sequence": store_sequence,
        "received_at": capture.received_at.isoformat(),
        "request_context_json": dict(capture.request_context),
        "payload_raw": json.loads(capture.payload_raw.decode("utf-8")),
        "source_endpoint": capture.source_endpoint,
    }


def test_six_market_endpoint_combinations_produce_complete_snapshots(tmp_path) -> None:
    db = tmp_path / "six-combinations.raw.sqlite3"
    store = _open_store(db)
    _create_session(store, "issue22-six-combinations")
    allocator = StoreSequenceAllocator(store.connection, range_size=16)
    runtime = ConsumerRuntime()
    poller = SQLiteMarketCapturePoller(
        MarketCaptureConsumerIngestor(runtime),
        database_path=db,
        max_age_seconds=60,
        start_after_sequence=0,
        poll_interval_seconds=0.2,
    )
    combinations = [
        (market, endpoint)
        for market in ("KOSPI", "KOSDAQ")
        for endpoint in ("ka90005", "ka20001", "ka10051")
    ]
    sequences: list[int] = []
    try:
        for index, (market, endpoint) in enumerate(combinations, start=1):
            sequence = asyncio.run(
                _write_one(
                    store,
                    allocator,
                    _capture(
                        endpoint=endpoint,
                        market=market,
                        session_id="issue22-six-combinations",
                        collector_sequence=index,
                    ),
                )
            )
            sequences.append(sequence)
            assert asyncio.run(poller.poll_once()) == 1

        assert sequences == sorted(sequences)
        diagnostics = poller.diagnostics()
        assert diagnostics["cursor"] == sequences[-1]
        assert diagnostics["rows_seen"] == 6
        for market in ("KOSPI", "KOSDAQ"):
            snapshot = runtime.market_snapshot(market)
            assert snapshot is not None
            assert snapshot["data_quality"]["market_snapshot_completeness"] == "COMPLETE"
            status = snapshot["component_status"]
            for key in ("program_flow", "primary_market_index", "investor_flow"):
                assert status[key]["gate_action"] != "BLOCK"
    finally:
        store.finish_session(session_id="issue22-six-combinations", status="CLOSED")
        store.close()


def test_readonly_poller_does_not_mutate_writer_database(tmp_path) -> None:
    db = tmp_path / "readonly-invariant.raw.sqlite3"
    store = _open_store(db)
    _create_session(store, "issue22-readonly-invariant")
    allocator = StoreSequenceAllocator(store.connection, range_size=16)
    try:
        asyncio.run(
            _write_one(
                store,
                allocator,
                _capture(
                    endpoint="ka20001",
                    market="KOSPI",
                    session_id="issue22-readonly-invariant",
                    collector_sequence=1,
                ),
            )
        )

        def metadata() -> tuple[int, int, str, int]:
            row_count = int(
                store.connection.execute("SELECT COUNT(*) FROM raw_capture").fetchone()[0]
            )
            allocator_next = int(
                store.connection.execute(
                    "SELECT next_value FROM sequence_allocator WHERE name = 'store_sequence'"
                ).fetchone()[0]
            )
            session_status = str(
                store.connection.execute(
                    "SELECT status FROM capture_session WHERE session_id = ?",
                    ("issue22-readonly-invariant",),
                ).fetchone()[0]
            )
            session_count = int(
                store.connection.execute("SELECT COUNT(*) FROM capture_session").fetchone()[0]
            )
            return row_count, allocator_next, session_status, session_count

        before = metadata()
        poller = SQLiteMarketCapturePoller(
            MarketCaptureConsumerIngestor(ConsumerRuntime()),
            database_path=db,
            max_age_seconds=60,
            start_after_sequence=0,
            poll_interval_seconds=0.2,
        )
        assert asyncio.run(poller.poll_once()) == 1
        after = metadata()
        assert after == before
    finally:
        store.finish_session(session_id="issue22-readonly-invariant", status="CLOSED")
        store.close()


@pytest.mark.asyncio
async def test_ingestor_diagnostics_distinguish_runtime_rejection_and_bad_provider_response() -> None:
    runtime = ConsumerRuntime()

    async def reject_event(_event: dict) -> bool:
        return False

    runtime.ingest_event = reject_event
    accepted_ingestor = MarketCaptureConsumerIngestor(
        runtime,
        freshness_gate=lambda _record, _events: True,
    )
    valid_capture = _capture(
        endpoint="ka20001",
        market="KOSPI",
        session_id="issue22-reason-runtime",
        collector_sequence=1,
    )
    assert await accepted_ingestor.ingest_capture(
        _record_from_capture(valid_capture, store_sequence=1)
    ) == 0
    accepted_diag = accepted_ingestor.diagnostics()
    assert accepted_diag["events_rejected"] == 1
    assert accepted_diag["event_rejection_reasons"] == {"RUNTIME_REJECTED_EVENT": 1}

    provider_payload = json.loads(valid_capture.payload_raw.decode("utf-8"))
    provider_payload["return_code"] = 123
    provider_bytes = json.dumps(
        provider_payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    bad_capture = replace(
        valid_capture,
        capture_id="synthetic-provider-error",
        payload_raw=provider_bytes,
        payload_sha256=hashlib.sha256(provider_bytes).hexdigest(),
        payload_size_bytes=len(provider_bytes),
    )
    failing_ingestor = MarketCaptureConsumerIngestor(
        ConsumerRuntime(),
        freshness_gate=lambda _record, _events: True,
    )
    with pytest.raises(ValueError, match="capture normalization failed"):
        await failing_ingestor.ingest_capture(
            _record_from_capture(bad_capture, store_sequence=2)
        )
    failed_diag = failing_ingestor.diagnostics()
    assert failed_diag["captures_failed"] == 1
    assert failed_diag["capture_failure_reasons"] == {"NORMALIZATION_FAILED": 1}


def test_poller_diagnostics_identify_payload_hash_mismatch(tmp_path) -> None:
    db = tmp_path / "hash-mismatch.raw.sqlite3"
    store = _open_store(db)
    _create_session(store, "issue22-hash-mismatch")
    allocator = StoreSequenceAllocator(store.connection, range_size=16)
    try:
        asyncio.run(
            _write_one(
                store,
                allocator,
                _capture(
                    endpoint="ka20001",
                    market="KOSPI",
                    session_id="issue22-hash-mismatch",
                    collector_sequence=1,
                ),
            )
        )
        row = store.connection.execute(
            "SELECT capture_id, payload_raw FROM raw_capture"
        ).fetchone()
        payload = bytes(row["payload_raw"])
        first_byte = b" " if payload[:1] != b" " else b"\\n"
        # Preserve byte length so this specifically exercises SHA-256 mismatch.
        store.connection.execute(
            "UPDATE raw_capture SET payload_raw = ? WHERE capture_id = ?",
            (first_byte + payload[1:], row["capture_id"]),
        )
        store.connection.commit()

        poller = SQLiteMarketCapturePoller(
            MarketCaptureConsumerIngestor(ConsumerRuntime()),
            database_path=db,
            max_age_seconds=60,
            start_after_sequence=0,
            poll_interval_seconds=0.2,
        )
        assert asyncio.run(poller.poll_once()) == 0
        diagnostics = poller.diagnostics()
        assert diagnostics["integrity_failures"] == 1
        assert diagnostics["integrity_failure_reasons"] == {"PAYLOAD_SHA256_MISMATCH": 1}
        assert diagnostics["cursor"] > 0
    finally:
        store.finish_session(session_id="issue22-hash-mismatch", status="CLOSED")
        store.close()


def test_wal_poller_does_not_observe_uncommitted_writer_row_until_commit(tmp_path) -> None:
    db = tmp_path / "wal-visibility.raw.sqlite3"
    store = _open_store(db)
    session_id = "issue22-wal-visibility"
    _create_session(store, session_id)
    allocator = StoreSequenceAllocator(store.connection, range_size=16)
    writer_connection = None
    try:
        first_sequence = asyncio.run(
            _write_one(
                store,
                allocator,
                _capture(
                    endpoint="ka20001",
                    market="KOSPI",
                    session_id=session_id,
                    collector_sequence=1,
                ),
            )
        )
        runtime = ConsumerRuntime()
        poller = SQLiteMarketCapturePoller(
            MarketCaptureConsumerIngestor(runtime),
            database_path=db,
            max_age_seconds=60,
            start_after_sequence=first_sequence,
            poll_interval_seconds=0.2,
        )

        writer_connection = sqlite3.connect(
            db, timeout=1.0, isolation_level=None
        )
        mode = str(writer_connection.execute("PRAGMA journal_mode").fetchone()[0]).lower()
        assert mode == "wal"

        row = dict(
            store.connection.execute(
                "SELECT * FROM raw_capture WHERE store_sequence = ?",
                (first_sequence,),
            ).fetchone()
        )
        row["capture_id"] = "synthetic-uncommitted-wal-row"
        row["store_sequence"] = first_sequence + 1
        row["collector_id"] = "issue22-uncommitted-writer"
        row["collector_sequence"] = 1
        row["request_id"] = "issue22-uncommitted-request"
        columns = [
            str(info[1])
            for info in writer_connection.execute(
                "PRAGMA table_info(raw_capture)"
            ).fetchall()
        ]
        quoted_columns = ", ".join(f'"{column}"' for column in columns)
        placeholders = ", ".join("?" for _ in columns)
        insert_sql = (
            f"INSERT INTO raw_capture ({quoted_columns}) "
            f"VALUES ({placeholders})"
        )

        writer_connection.execute("BEGIN IMMEDIATE")
        writer_connection.execute(insert_sql, [row[column] for column in columns])

        # A WAL reader must see only committed rows while the writer holds
        # a transaction. It must not advance its cursor through the hidden row.
        assert asyncio.run(poller.poll_once()) == 0
        assert poller.cursor == first_sequence
        assert poller.rows_seen == 0
        assert runtime.market_snapshot("KOSPI") is None

        writer_connection.commit()
        assert asyncio.run(poller.poll_once()) == 1
        assert poller.cursor == first_sequence + 1
        assert poller.rows_seen == 1
        assert runtime.market_snapshot("KOSPI") is not None
        assert poller.diagnostics()["read_only_database"] is True
        assert poller.diagnostics()["production_requests_enabled"] is False
    finally:
        if writer_connection is not None:
            if writer_connection.in_transaction:
                writer_connection.rollback()
            writer_connection.close()
        store.finish_session(session_id=session_id, status="CLOSED")
        store.close()


def test_poller_run_stops_cleanly_after_stop_signal_without_production_io(tmp_path) -> None:
    db = tmp_path / "poller-stop.raw.sqlite3"
    store = _open_store(db)
    session_id = "issue22-poller-stop"
    _create_session(store, session_id)
    poller = SQLiteMarketCapturePoller(
        MarketCaptureConsumerIngestor(ConsumerRuntime()),
        database_path=db,
        max_age_seconds=60,
        start_after_sequence=0,
        poll_interval_seconds=0.2,
    )

    async def run_and_stop() -> None:
        task = asyncio.create_task(poller.run())
        await asyncio.sleep(0.05)
        poller.stop()
        await asyncio.wait_for(task, timeout=2.0)

    try:
        asyncio.run(run_and_stop())
        assert poller.running is False
        assert poller.read_errors == 0
        assert poller.rows_seen == 0
        assert poller.diagnostics()["production_requests_enabled"] is False
        assert store.connection.execute(
            "SELECT COUNT(*) FROM raw_capture"
        ).fetchone()[0] == 0
    finally:
        store.finish_session(session_id=session_id, status="CLOSED")
        store.close()


def test_poller_restart_with_explicit_cursor_reads_only_rows_after_checkpoint(tmp_path) -> None:
    db = tmp_path / "explicit-cursor-restart.raw.sqlite3"
    store = _open_store(db)
    session_id = "issue22-explicit-cursor-restart"
    _create_session(store, session_id)
    allocator = StoreSequenceAllocator(store.connection, range_size=16)
    try:
        first_sequence = asyncio.run(
            _write_one(
                store,
                allocator,
                _capture(
                    endpoint="ka20001",
                    market="KOSPI",
                    session_id=session_id,
                    collector_sequence=1,
                ),
            )
        )

        first_runtime = ConsumerRuntime()
        first_poller = SQLiteMarketCapturePoller(
            MarketCaptureConsumerIngestor(first_runtime),
            database_path=db,
            max_age_seconds=60,
            start_after_sequence=0,
            poll_interval_seconds=0.2,
        )
        assert asyncio.run(first_poller.poll_once()) == 1
        assert first_poller.cursor == first_sequence
        assert first_poller.rows_seen == 1

        second_sequence = asyncio.run(
            _write_one(
                store,
                allocator,
                _capture(
                    endpoint="ka10051",
                    market="KOSPI",
                    session_id=session_id,
                    collector_sequence=2,
                ),
            )
        )
        assert second_sequence > first_sequence

        # A new runtime/poller approximates a Consumer restart. The cursor is
        # supplied explicitly by the caller; the poller does not persist it.
        restarted_runtime = ConsumerRuntime()
        restarted_ingestor = MarketCaptureConsumerIngestor(restarted_runtime)
        restarted_poller = SQLiteMarketCapturePoller(
            restarted_ingestor,
            database_path=db,
            max_age_seconds=60,
            start_after_sequence=first_sequence,
            poll_interval_seconds=0.2,
        )
        assert asyncio.run(restarted_poller.poll_once()) == 1
        diagnostics = restarted_poller.diagnostics()
        assert diagnostics["cursor"] == second_sequence
        assert diagnostics["rows_seen"] == 1
        assert restarted_ingestor.diagnostics()["captures_seen"] == 1
        assert restarted_ingestor.diagnostics()["events_ingested"] == 1
        assert restarted_poller.diagnostics()["production_requests_enabled"] is False
    finally:
        store.finish_session(session_id=session_id, status="CLOSED")
        store.close()


def test_poller_refuses_missing_database_without_creating_it(tmp_path) -> None:
    db = tmp_path / "missing-market-capture.sqlite3"
    assert not db.exists()

    with pytest.raises(FileNotFoundError, match="market capture database does not exist"):
        SQLiteMarketCapturePoller(
            MarketCaptureConsumerIngestor(ConsumerRuntime()),
            database_path=db,
            max_age_seconds=60,
            start_after_sequence=0,
        )

    assert not db.exists()


def test_poller_refuses_incompatible_schema_without_modifying_database(tmp_path) -> None:
    db = tmp_path / "incompatible-market-capture.sqlite3"
    connection = sqlite3.connect(db)
    try:
        connection.execute("CREATE TABLE raw_capture (capture_id TEXT PRIMARY KEY)")
        connection.commit()
    finally:
        connection.close()

    before = db.read_bytes()
    with pytest.raises(ValueError, match="market capture DB schema missing required columns"):
        SQLiteMarketCapturePoller(
            MarketCaptureConsumerIngestor(ConsumerRuntime()),
            database_path=db,
            max_age_seconds=60,
            start_after_sequence=0,
        )
    after = db.read_bytes()
    assert after == before


@pytest.mark.parametrize("final_status", ["CLOSED", "CRASHED"])
def test_storage_session_finalization_persists_terminal_status_and_rejects_second_finalize(
    tmp_path, final_status: str
) -> None:
    db = tmp_path / f"session-finalize-{final_status.lower()}.sqlite3"
    store = _open_store(db)
    session_id = f"issue22-session-finalize-{final_status.lower()}"
    _create_session(store, session_id)
    try:
        store.finish_session(
            session_id=session_id,
            status=final_status,
            notes="synthetic lifecycle acceptance",
        )
        row = store.connection.execute(
            "SELECT status, ended_at, notes FROM capture_session WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        assert row is not None
        assert row["status"] == final_status
        assert row["ended_at"] is not None
        assert row["notes"] == "synthetic lifecycle acceptance"

        with pytest.raises(StorageError, match="already finalized"):
            store.finish_session(session_id=session_id, status="CLOSED")
    finally:
        store.close()


def test_storage_writer_reports_busy_database_without_persisting_capture(tmp_path) -> None:
    db = tmp_path / "writer-busy.sqlite3"
    store = _open_store(db)
    session_id = "issue22-writer-busy"
    _create_session(store, session_id)
    store.connection.execute("PRAGMA busy_timeout = 100")
    allocator = StoreSequenceAllocator(store.connection, range_size=16)
    capture = _capture(
        endpoint="ka20001",
        market="KOSPI",
        session_id=session_id,
        collector_sequence=1,
    )
    lock_connection = sqlite3.connect(db, timeout=1.0, isolation_level=None)
    writer = StorageWriter(store, allocator)
    try:
        mode = str(lock_connection.execute("PRAGMA journal_mode").fetchone()[0]).lower()
        assert mode == "wal"
        lock_connection.execute("BEGIN IMMEDIATE")

        async def submit_under_lock():
            await writer.start()
            try:
                return await writer.submit(capture)
            finally:
                await writer.stop()

        ack = asyncio.run(submit_under_lock())
        assert ack.status == "COLLECTED_NOT_PERSISTED"
        assert ack.error_code == "StorageError"
        assert ack.store_sequence is None
        assert store.connection.execute(
            "SELECT COUNT(*) FROM raw_capture WHERE capture_id = ?",
            (capture.capture_id,),
        ).fetchone()[0] == 0
    finally:
        if lock_connection.in_transaction:
            lock_connection.rollback()
        lock_connection.close()
        store.finish_session(session_id=session_id, status="CLOSED")
        store.close()



def test_poller_durable_checkpoint_survives_reconstruction_without_writing_source_db(tmp_path) -> None:
    db = tmp_path / "durable-checkpoint-source.sqlite3"
    state_db = tmp_path / "durable-checkpoint-state.sqlite3"
    store = _open_store(db)
    _create_session(store, "issue22-durable-checkpoint")
    allocator = StoreSequenceAllocator(store.connection, range_size=16)
    sequence = asyncio.run(
        _write_one(
            store,
            allocator,
            _capture(
                endpoint="ka20001",
                market="KOSPI",
                session_id="issue22-durable-checkpoint",
                collector_sequence=1,
            ),
        )
    )
    checkpoint = MarketFeedStateStore(state_db)
    source_before = (
        int(store.connection.execute("SELECT COUNT(*) FROM raw_capture").fetchone()[0]),
        int(store.connection.execute(
            "SELECT next_value FROM sequence_allocator WHERE name = 'store_sequence'"
        ).fetchone()[0]),
    )

    first = SQLiteMarketCapturePoller(
        MarketCaptureConsumerIngestor(ConsumerRuntime()),
        database_path=db,
        max_age_seconds=300,
        start_after_sequence=0,
        poll_interval_seconds=0.2,
        checkpoint_store=checkpoint,
        checkpoint_consumer_id="market-master",
    )
    try:
        assert first.cursor == 0
        assert asyncio.run(first.poll_once()) >= 1
        assert first.cursor == sequence
        assert checkpoint.get_cursor(
            consumer_id="market-master",
            source_id=first._source_id,
        ) == sequence
        assert first.diagnostics()["cursor_policy"] == "DURABLE_CHECKPOINT_AT_LEAST_ONCE"

        # Reconstructing the poller represents process restart. The persisted
        # checkpoint wins over the bootstrap cursor; previously processed rows
        # are not silently replayed into a new in-memory runtime.
        restarted = SQLiteMarketCapturePoller(
            MarketCaptureConsumerIngestor(ConsumerRuntime()),
            database_path=db,
            max_age_seconds=300,
            start_after_sequence=0,
            poll_interval_seconds=0.2,
            checkpoint_store=MarketFeedStateStore(state_db),
            checkpoint_consumer_id="market-master",
        )
        assert restarted.cursor == sequence
        assert asyncio.run(restarted.poll_once()) == 0
        assert restarted.rows_seen == 0
        source_after = (
            int(store.connection.execute("SELECT COUNT(*) FROM raw_capture").fetchone()[0]),
            int(store.connection.execute(
                "SELECT next_value FROM sequence_allocator WHERE name = 'store_sequence'"
            ).fetchone()[0]),
        )
        assert source_after == source_before
    finally:
        store.finish_session(session_id="issue22-durable-checkpoint", status="CLOSED")
        store.close()


def test_poller_stops_if_durable_checkpoint_write_fails(tmp_path) -> None:
    db = tmp_path / "checkpoint-failure-source.sqlite3"
    state_db = tmp_path / "checkpoint-failure-state.sqlite3"
    store = _open_store(db)
    _create_session(store, "issue22-checkpoint-failure")
    allocator = StoreSequenceAllocator(store.connection, range_size=16)
    asyncio.run(
        _write_one(
            store,
            allocator,
            _capture(
                endpoint="ka20001",
                market="KOSPI",
                session_id="issue22-checkpoint-failure",
                collector_sequence=1,
            ),
        )
    )
    checkpoint = MarketFeedStateStore(state_db)
    poller = SQLiteMarketCapturePoller(
        MarketCaptureConsumerIngestor(ConsumerRuntime()),
        database_path=db,
        max_age_seconds=300,
        start_after_sequence=0,
        checkpoint_store=checkpoint,
        checkpoint_consumer_id="market-master",
    )

    try:
        # Simulate lost checkpoint state. The poller must not create a fresh
        # state DB or advance only its in-memory cursor.
        state_db.unlink()
        with pytest.raises(RuntimeError, match="checkpoint write failed"):
            asyncio.run(poller.poll_once())
        assert poller.cursor == 0
        assert poller.checkpoint_write_failures == 1
        assert poller.last_error == "CHECKPOINT_WRITE_FAILED"
        assert poller.running is False
        assert not state_db.exists()
    finally:
        store.finish_session(session_id="issue22-checkpoint-failure", status="CLOSED")
        store.close()



def test_poller_refuses_freshness_ceiling_above_300_seconds() -> None:
    with pytest.raises(ValueError, match="300-second policy ceiling"):
        SQLiteMarketCapturePoller(
            MarketCaptureConsumerIngestor(ConsumerRuntime()),
            database_path=Path("unused-synthetic-path.sqlite3"),
            max_age_seconds=300.1,
            start_after_sequence=0,
        )


def test_integrated_synthetic_feed_lifecycle_two_passes_uses_durable_ledger_writer_and_cursor(
    tmp_path,
) -> None:
    """One synthetic-only lifecycle composes ledger, writer, poller and checkpoint.

    The injected dispatcher below only creates local fixture data. There is no
    provider client, HTTP request, credential access, scheduler, or live process.
    """
    raw_db = tmp_path / "integrated-lifecycle.raw.sqlite3"
    state_db = tmp_path / "integrated-lifecycle.state.sqlite3"
    session_id = "issue22-integrated-lifecycle"
    owner_id = "synthetic-lifecycle-producer"
    base_epoch = 1_000_000.0

    state = MarketFeedStateStore(state_db)
    state.acquire_producer_lease(
        owner_id=owner_id, at_epoch=base_epoch, lease_seconds=7200.0
    )
    store = _open_store(raw_db)
    _create_session(store, session_id)
    allocator = StoreSequenceAllocator(store.connection, range_size=16)
    runtime = ConsumerRuntime()
    checkpoint_store = MarketFeedStateStore(state_db)
    poller = SQLiteMarketCapturePoller(
        MarketCaptureConsumerIngestor(runtime),
        database_path=raw_db,
        max_age_seconds=300,
        start_after_sequence=0,
        poll_interval_seconds=0.2,
        checkpoint_store=checkpoint_store,
        checkpoint_consumer_id="market-master-synthetic",
    )
    writer = StorageWriter(store, allocator)

    combinations = [
        (market, endpoint)
        for market in ("KOSPI", "KOSDAQ")
        for endpoint in ("ka90005", "ka20001", "ka10051")
    ]
    dispatched_attempts: list[str] = []
    persisted_sequences: list[int] = []

    def source_metadata() -> tuple[int, int, str, int]:
        raw_count = int(
            store.connection.execute(
                "SELECT COUNT(*) FROM raw_capture"
            ).fetchone()[0]
        )
        next_sequence = int(
            store.connection.execute(
                "SELECT next_value FROM sequence_allocator WHERE name = 'store_sequence'"
            ).fetchone()[0]
        )
        status = str(
            store.connection.execute(
                "SELECT status FROM capture_session WHERE session_id = ?",
                (session_id,),
            ).fetchone()[0]
        )
        sessions = int(
            store.connection.execute("SELECT COUNT(*) FROM capture_session").fetchone()[0]
        )
        return raw_count, next_sequence, status, sessions

    async def synthetic_dispatch(
        *,
        attempt_id: str,
        market: str,
        endpoint: str,
        collector_sequence: int,
        at_epoch: float,
        expected_ledger_count: int,
    ) -> PendingRawCapture:
        # Verify the durable reservation already exists before "dispatch".
        assert state.request_attempts_in_window(at_epoch=at_epoch) == expected_ledger_count
        dispatched_attempts.append(attempt_id)
        return _capture(
            endpoint=endpoint,
            market=market,
            session_id=session_id,
            collector_sequence=collector_sequence,
            now=datetime.now(timezone.utc),
        )

    async def run_two_synthetic_cycles() -> None:
        nonlocal state
        await writer.start()
        try:
            for cycle in range(2):
                if cycle == 1:
                    # Simulate state-store reconstruction between cycles.
                    # The lease and request ledger must not reset on reopen.
                    state = MarketFeedStateStore(state_db)
                for index, (market, endpoint) in enumerate(combinations):
                    collector_sequence = cycle * len(combinations) + index + 1
                    attempt_id = f"cycle-{cycle + 1}-{market}-{endpoint}"
                    at_epoch = base_epoch + cycle * 600.0 + index * 3.0
                    expected_usage = collector_sequence

                    reserved = state.reserve_market_request_attempt(
                        attempt_id=attempt_id,
                        owner_id=owner_id,
                        market=market,
                        endpoint=endpoint,
                        at_epoch=at_epoch,
                    )
                    assert reserved == expected_usage

                    capture = await synthetic_dispatch(
                        attempt_id=attempt_id,
                        market=market,
                        endpoint=endpoint,
                        collector_sequence=collector_sequence,
                        at_epoch=at_epoch,
                        expected_ledger_count=expected_usage,
                    )
                    ack = await writer.submit(capture)
                    assert ack.status == "PERSISTED", ack.error_code
                    assert ack.store_sequence is not None
                    persisted_sequences.append(int(ack.store_sequence))

                    # Polling must not mutate the source DB or its allocator/session.
                    before_poll = source_metadata()
                    assert await poller.poll_once() == 1
                    after_poll = source_metadata()
                    assert after_poll == before_poll
                    assert poller.cursor == int(ack.store_sequence)
        finally:
            await writer.stop()

    try:
        asyncio.run(run_two_synthetic_cycles())

        assert len(dispatched_attempts) == 12
        assert len(set(dispatched_attempts)) == 12
        assert len(persisted_sequences) == 12
        assert persisted_sequences == sorted(persisted_sequences)
        assert len(set(persisted_sequences)) == 12

        # Both cycles cover the six allowed market/endpoint combinations.
        expected_attempt_ids = {
            f"cycle-{cycle}-{market}-{endpoint}"
            for cycle in (1, 2)
            for market, endpoint in combinations
        }
        assert set(dispatched_attempts) == expected_attempt_ids
        assert state.request_attempts_in_window(
            at_epoch=base_epoch + 615.0
        ) == 12

        raw_rows = store.connection.execute(
            "SELECT store_sequence, capture_id FROM raw_capture ORDER BY store_sequence"
        ).fetchall()
        assert len(raw_rows) == 12
        assert [int(row["store_sequence"]) for row in raw_rows] == persisted_sequences
        assert len({str(row["capture_id"]) for row in raw_rows}) == 12

        for market in ("KOSPI", "KOSDAQ"):
            snapshot = runtime.market_snapshot(market)
            assert snapshot is not None
            assert snapshot["data_quality"]["market_snapshot_completeness"] == "COMPLETE"
            for component in (
                "program_flow",
                "primary_market_index",
                "investor_flow",
            ):
                assert snapshot["component_status"][component]["gate_action"] != "BLOCK"

        checkpoint = state.get_cursor(
            consumer_id="market-master-synthetic",
            source_id=poller._source_id,
        )
        assert checkpoint == persisted_sequences[-1]
        assert poller.diagnostics()["read_only_database"] is True
        assert poller.diagnostics()["durable_checkpoint"] is True
        assert poller.diagnostics()["production_requests_enabled"] is False

        assert state.release_producer_lease(owner_id=owner_id) is True
        assert state.release_producer_lease(owner_id=owner_id) is False
        store.finish_session(session_id=session_id, status="CLOSED")
        final_status = store.connection.execute(
            "SELECT status FROM capture_session WHERE session_id = ?",
            (session_id,),
        ).fetchone()[0]
        assert final_status == "CLOSED"
    finally:
        if store.connection:
            row = store.connection.execute(
                "SELECT status FROM capture_session WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            if row is not None and row[0] == "RUNNING":
                store.finish_session(session_id=session_id, status="CLOSED")
            store.close()


@pytest.mark.parametrize(
    "start_after_sequence",
    [None, -1, True, "1", 1.5],
)
def test_poller_rejects_invalid_start_after_sequence_before_path_access(
    start_after_sequence,
) -> None:
    """Invalid cursors must fail closed before any source DB path is inspected."""
    with pytest.raises(
        ValueError,
        match="start_after_sequence must be an explicit non-negative integer",
    ):
        SQLiteMarketCapturePoller(
            MarketCaptureConsumerIngestor(ConsumerRuntime()),
            database_path=Path("this-source-path-must-not-be-inspected.sqlite3"),
            max_age_seconds=60,
            start_after_sequence=start_after_sequence,
        )
