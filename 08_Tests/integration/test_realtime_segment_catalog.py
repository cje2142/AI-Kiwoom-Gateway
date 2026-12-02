from datetime import datetime, timezone

import pytest

from ai_kiwoom_gateway.capture.realtime_raw_builder import RealtimeRawCaptureBuilder
from ai_kiwoom_gateway.collectors.realtime.endpoint_registry import get_realtime_endpoint
from ai_kiwoom_gateway.errors import AmbiguousStorageCommitError
from ai_kiwoom_gateway.storage.realtime_catalog_writer import RealtimeSegmentStorageWriter
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore


def _capture(session_id: str, seq: int):
    return RealtimeRawCaptureBuilder().build_real_entry_capture(
        session_id=session_id,
        collector_id="rt",
        collector_sequence=seq,
        subscription_id="sub",
        endpoint=get_realtime_endpoint("0B"),
        entry={
            "type": "0B",
            "name": "주식체결",
            "item": "005930",
            "values": {"20": f"10000{seq}", "15": f"+{seq}"},
        },
        received_at=datetime(2026, 9, 24, 1, 0, seq, tzinfo=timezone.utc),
    )


@pytest.mark.asyncio
async def test_catalog_writer_rotates_and_closes_segments(tmp_path) -> None:
    store = SQLiteStore.open(tmp_path / "gateway.sqlite3")
    store.initialize_schema("04_Core/storage/schema_v0.1.sql")
    store.create_session(
        session_id="s",
        gateway_version="0.1.0",
        config_hash="cfg",
        host_instance_id="test",
    )
    writer = RealtimeSegmentStorageWriter(
        store=store,
        root=tmp_path / "raw",
        max_events=2,
    )

    a1 = writer.append(_capture("s", 1), store_sequence=1)
    a2 = writer.append(_capture("s", 2), store_sequence=2)
    a3 = writer.append(_capture("s", 3), store_sequence=3)
    writer.close_all()

    assert all(item.startswith("NDJSON:") for item in (a1, a2, a3))

    rows = store.connection.execute(
        "SELECT * FROM raw_segment ORDER BY first_store_sequence"
    ).fetchall()
    assert len(rows) == 2
    assert rows[0]["event_count"] == 2
    assert rows[0]["status"] == "CLOSED"
    assert rows[0]["segment_sha256"]
    assert rows[1]["event_count"] == 1
    assert rows[1]["status"] == "CLOSED"
    store.close()


@pytest.mark.asyncio
async def test_segment_partition_uses_explicit_seoul_trading_date(tmp_path) -> None:
    store = SQLiteStore.open(tmp_path / "gateway.sqlite3")
    store.initialize_schema("04_Core/storage/schema_v0.1.sql")
    store.create_session(
        session_id="s2",
        gateway_version="0.1.0",
        config_hash="cfg",
        host_instance_id="test",
    )
    writer = RealtimeSegmentStorageWriter(
        store=store,
        root=tmp_path / "raw",
        max_events=1,
    )
    capture = RealtimeRawCaptureBuilder().build_real_entry_capture(
        session_id="s2",
        collector_id="rt",
        collector_sequence=1,
        subscription_id="sub",
        endpoint=get_realtime_endpoint("0B"),
        entry={
            "type": "0B",
            "item": "005930",
            "values": {"20": "003001", "15": "+1"},
        },
        received_at=datetime(2026, 9, 23, 15, 30, 1, tzinfo=timezone.utc),
    )
    writer.append(capture, store_sequence=1)
    writer.close_all()
    row = store.list_raw_segments("s2")[0]
    assert "20260924" in row["file_path"].replace("\\", "/")
    store.close()


@pytest.mark.asyncio
async def test_close_failure_preserves_open_segment_tracking(tmp_path, monkeypatch) -> None:
    store = SQLiteStore.open(tmp_path / "close-failure.sqlite3")
    store.initialize_schema("04_Core/storage/schema_v0.1.sql")
    store.create_session(
        session_id="close-failure-session",
        gateway_version="0.1.0",
        config_hash="cfg",
        host_instance_id="test",
    )
    writer = RealtimeSegmentStorageWriter(
        store=store,
        root=tmp_path / "raw",
    )
    writer.append(_capture("close-failure-session", 1), store_sequence=1)
    key = next(iter(writer._open))
    segment_id = writer._open[key].segment_id
    original_close = store.close_raw_segment

    def fail_close(**kwargs):
        raise RuntimeError("synthetic catalog close failure")

    monkeypatch.setattr(store, "close_raw_segment", fail_close)
    with pytest.raises(RuntimeError, match="synthetic catalog close failure"):
        writer._close_key(key)
    assert key in writer._open

    monkeypatch.setattr(store, "close_raw_segment", original_close)
    writer.close_all()
    assert writer._open == {}
    assert store.fetch_raw_segment(segment_id)["status"] == "CLOSED"
    store.close()

@pytest.mark.asyncio
async def test_catalog_progress_failure_quarantines_segment_without_reappend(
    tmp_path, monkeypatch
) -> None:
    store = SQLiteStore.open(tmp_path / "ambiguous-progress.sqlite3")
    store.initialize_schema("04_Core/storage/schema_v0.1.sql")
    store.create_session(
        session_id="ambiguous-session",
        gateway_version="0.1.0",
        config_hash="cfg",
        host_instance_id="test",
    )
    writer = RealtimeSegmentStorageWriter(store=store, root=tmp_path / "raw")
    original_progress = store.update_raw_segment_progress
    calls = 0

    def fail_first_progress(**kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("synthetic progress commit failure")
        return original_progress(**kwargs)

    monkeypatch.setattr(store, "update_raw_segment_progress", fail_first_progress)
    capture = _capture("ambiguous-session", 1)
    with pytest.raises(AmbiguousStorageCommitError, match="segment quarantined pending read-only reconciliation"):
        writer.append(capture, store_sequence=1)

    key = next(iter(writer._open))
    segment = writer._open[key]
    assert segment.writer.event_count == 1
    assert key in writer._ambiguous
    with pytest.raises(AmbiguousStorageCommitError, match="quarantined"):
        writer.append(_capture("ambiguous-session", 2), store_sequence=2)
    with pytest.raises(AmbiguousStorageCommitError, match="reconciliation"):
        writer.close_all()
    assert segment.writer.event_count == 1
    assert calls == 1
    store.close()

@pytest.mark.asyncio
async def test_append_failure_quarantines_segment(tmp_path, monkeypatch) -> None:
    store = SQLiteStore.open(tmp_path / "append-failure.sqlite3")
    store.initialize_schema("04_Core/storage/schema_v0.1.sql")
    store.create_session(
        session_id="append-failure-session",
        gateway_version="0.1.0",
        config_hash="cfg",
        host_instance_id="test",
    )
    writer = RealtimeSegmentStorageWriter(
        store=store,
        root=tmp_path / "raw",
    )
    capture = _capture("append-failure-session", 1)
    original_append = __import__(
        "ai_kiwoom_gateway.storage.realtime_segment",
        fromlist=["RealtimeNdjsonSegmentWriter"],
    ).RealtimeNdjsonSegmentWriter.append

    def fail_append(self, capture, *, store_sequence):
        raise OSError("synthetic short write")

    monkeypatch.setattr(
        "ai_kiwoom_gateway.storage.realtime_segment.RealtimeNdjsonSegmentWriter.append",
        fail_append,
    )
    with pytest.raises(OSError, match="synthetic short write"):
        writer.append(capture, store_sequence=1)

    key = next(iter(writer._open))
    assert key in writer._ambiguous
    with pytest.raises(AmbiguousStorageCommitError, match="quarantined"):
        writer.append(_capture("append-failure-session", 2), store_sequence=2)
    assert writer._open[key].writer.event_count == 0
    monkeypatch.setattr(
        "ai_kiwoom_gateway.storage.realtime_segment.RealtimeNdjsonSegmentWriter.append",
        original_append,
    )
    store.close()

@pytest.mark.asyncio
async def test_read_only_reconciliation_reports_clean_and_mismatch_without_mutation(
    tmp_path,
) -> None:
    store = SQLiteStore.open(tmp_path / "reconcile.sqlite3")
    store.initialize_schema("04_Core/storage/schema_v0.1.sql")
    store.create_session(
        session_id="reconcile-session",
        gateway_version="0.1.0",
        config_hash="cfg",
        host_instance_id="test",
    )
    writer = RealtimeSegmentStorageWriter(
        store=store,
        root=tmp_path / "raw",
        max_events=1,
    )
    writer.append(_capture("reconcile-session", 1), store_sequence=7)
    row = store.list_raw_segments("reconcile-session")[0]
    path = __import__("pathlib").Path(row["file_path"])
    before = path.read_bytes()
    clean = writer.reconcile_session("reconcile-session")
    assert len(clean) == 1
    assert clean[0]["status"] == "CLEAN"
    assert clean[0]["issues"] == []
    assert path.read_bytes() == before

    path.write_bytes(before + b'{"capture_id":"tampered","store_sequence":8}')
    tampered = path.read_bytes()
    mismatch = writer.reconcile_session("reconcile-session")
    assert mismatch[0]["status"] == "MISMATCH"
    assert "TRAILING_PARTIAL_LINE" in mismatch[0]["issues"]
    assert "EVENT_COUNT_MISMATCH" in mismatch[0]["issues"]
    assert path.read_bytes() == tampered
    store.close()

