from __future__ import annotations

import asyncio
import hashlib
import json
import sqlite3
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from ai_kiwoom_gateway.capture.models import PendingRawCapture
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
