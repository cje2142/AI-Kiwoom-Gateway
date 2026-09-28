from datetime import datetime, timezone

import pytest

from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.observability.runtime_metrics import RuntimeMetricsRecorder
from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore
from ai_kiwoom_gateway.storage.writer import StorageWriter


@pytest.mark.asyncio
async def test_storage_writer_reports_not_persisted(tmp_path) -> None:
    metrics = RuntimeMetricsRecorder()
    store = SQLiteStore.open(tmp_path / "gateway.sqlite3", metrics=metrics)
    store.initialize_schema("04_Core/storage/schema_v0.1.sql")

    writer = StorageWriter(
        store,
        StoreSequenceAllocator(
            store.connection,
            range_size=5,
            metrics=metrics,
        ),
        metrics=metrics,
    )
    await writer.start()

    now = datetime.now(timezone.utc)
    capture = PendingRawCapture(
        capture_id="missing-session-capture",
        session_id="missing-session",
        collector_id="collector",
        collector_sequence=1,
        source="KIWOOM",
        source_channel="KIWOOM_REST",
        source_endpoint="synthetic",
        transport="REST",
        capture_type="RAW_REST_RESPONSE",
        asset_class=None,
        market=None,
        symbol=None,
        request_id="r1",
        subscription_id=None,
        source_time_raw=None,
        source_time=None,
        source_time_quality="MISSING",
        received_at=now,
        capture_completed_at=now,
        capture_fidelity="WIRE_EXACT",
        request_context={},
        payload_encoding="UTF8_TEXT",
        payload_raw=b"{}",
        payload_sha256="0" * 64,
        payload_size_bytes=2,
        transport_status="HTTP_200",
        validation={},
        metadata={},
    )

    ack = await writer.submit(capture)

    assert ack.status == "COLLECTED_NOT_PERSISTED"
    assert ack.store_sequence == 1
    assert ack.storage_location is None

    snap = metrics.snapshot()
    assert snap["sqlite"]["write_failure_count"] == 1
    assert snap["sqlite"]["last_error_code"] == "IntegrityError"
    assert snap["storage_pipeline"]["failure_count"] == 1
    assert snap["storage_pipeline"]["consecutive_failure_count"] == 1

    await writer.stop()
    store.close()
