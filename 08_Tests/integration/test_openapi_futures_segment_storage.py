from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.capture.openapi_futures_raw_builder import (
    OpenApiFuturesRawBuilder,
)
from ai_kiwoom_gateway.runtime.storage_ingestion import (
    StorageIngestionComponents,
    StorageIngestionConfig,
    StorageIngestionRuntime,
)


class _RealtimeCaptureCollector:
    """Synthetic collector exposing the Runtime's documented injection point."""

    def __init__(self, capture):
        self._storage_submitter = self._not_injected
        self.capture = capture

    async def _not_injected(self, _capture):
        raise AssertionError("StorageIngestionRuntime did not inject StorageWriter")

    async def submit_capture(self):
        return await self._storage_submitter(self.capture)


def _futures_raw_event() -> dict:
    return {
        "SchemaVersion": "0.1",
        "SourceIdentity": "synthetic-install/epoch-1",
        "EventType": "FUTURES_TRADE_RAW",
        "Symbol": "A016C000",
        "RealType": "선물시세",
        "AdapterSequence": 1,
        "ReceivedAt": "2026-09-24T01:00:01+00:00",
        "Fields": {
            "20": "100000",
            "10": "-1128.50",
            "15": "+1",
            "13": "10",
            "195": "20",
            "196": "+1",
        },
        "SourceVerification": "VERIFIED_DIRECT_FID_REGISTRY",
        "ExecutionEnabled": False,
    }


@pytest.mark.asyncio
async def test_openapi_futures_realtime_uses_shared_ndjson_segment_store(
    tmp_path: Path,
) -> None:
    session_id = "openapi-futures-storage-composition"
    capture = OpenApiFuturesRawBuilder().build(
        _futures_raw_event(),
        session_id=session_id,
        collector_id="openapi",
    )
    realtime_collector = _RealtimeCaptureCollector(capture)
    database_path = tmp_path / "gateway.sqlite3"
    realtime_root = tmp_path / "raw"

    runtime = StorageIngestionRuntime(
        StorageIngestionConfig(
            database_path=database_path,
            schema_path="04_Core/storage/schema_v0.1.sql",
            realtime_root=realtime_root,
            session_id=session_id,
            gateway_version="0.1.0-test",
            config_hash="synthetic-openapi-futures",
            host_instance_id="pytest-openapi-futures",
            queue_maxsize=8,
            sequence_range_size=10,
            realtime_max_events=1,
        ),
        components=StorageIngestionComponents(
            realtime_collectors=(realtime_collector,),
        ),
    )

    # Composition is inert until explicit start; Runtime owns the DB/allocator/
    # realtime backend/central Writer and injects only the shared submit method.
    assert runtime.state == "NEW"
    with pytest.raises(StorageError, match="not available"):
        _ = runtime.writer
    original_submitter = realtime_collector._storage_submitter

    await runtime.start()
    try:
        assert runtime.state == "RUNNING"
        assert runtime.writer._allocator._connection is runtime.store.connection
        assert realtime_collector._storage_submitter != original_submitter
        assert realtime_collector._storage_submitter.__self__ is runtime.writer
        assert realtime_collector._storage_submitter.__func__ is runtime.writer.submit.__func__

        ack = await realtime_collector.submit_capture()
        assert ack.status == "PERSISTED"
        assert ack.store_sequence == 1
        assert ack.storage_location is not None
        assert ack.storage_location.startswith("NDJSON:")

        # The sequence allocator is owned by the central StorageWriter and uses
        # the same SQLite connection as the Runtime's catalog store.
        assert runtime.writer._allocator._connection is runtime.store.connection

        catalog_rows = runtime.store.list_raw_segments(session_id)
        assert len(catalog_rows) == 1
        row = catalog_rows[0]
        assert row["source"] == "KIWOOM"
        assert row["source_channel"] == "KIWOOM_OPENAPI_PLUS"
        assert row["source_endpoint"] == "openapi_plus.futures.trades"
        assert row["symbol"] == "A016C000"
        assert row["event_count"] == 1
        assert row["first_store_sequence"] == 1
        assert row["last_store_sequence"] == 1
        assert row["status"] == "CLOSED"

        segment_path = Path(row["file_path"])
        assert segment_path.exists()
        lines = segment_path.read_text(encoding="utf-8").splitlines()
        assert len(lines) == 1
        raw_record = json.loads(lines[0])
        assert raw_record["source_channel"] == "KIWOOM_OPENAPI_PLUS"
        assert raw_record["source_endpoint"] == "openapi_plus.futures.trades"
        assert raw_record["symbol"] == "A016C000"
        assert raw_record["collector_sequence"] == 1
        assert raw_record["store_sequence"] == 1
        assert raw_record["payload_raw_utf8"]
    finally:
        await runtime.stop(notes="synthetic OpenAPI futures segment integration test")

    assert runtime.state == "CLOSED"

    # Runtime closed its only connection; verify finalized catalog/session via
    # an independent read-only SQLite connection after shutdown.
    connection = sqlite3.connect(f"file:{database_path.as_posix()}?mode=ro", uri=True)
    try:
        session = connection.execute(
            "SELECT status FROM capture_session WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        assert session == ("CLOSED",)
        segment = connection.execute(
            """
            SELECT source_channel, source_endpoint, event_count,
                   first_store_sequence, last_store_sequence, status
            FROM raw_segment WHERE session_id = ?
            """,
            (session_id,),
        ).fetchone()
        assert segment == (
            "KIWOOM_OPENAPI_PLUS",
            "openapi_plus.futures.trades",
            1,
            1,
            1,
            "CLOSED",
        )
    finally:
        connection.close()
