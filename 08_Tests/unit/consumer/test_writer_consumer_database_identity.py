from __future__ import annotations

from pathlib import Path

import apsw
import pytest

from ai_kiwoom_gateway.consumer.market_rest_bridge import (
    MarketCaptureConsumerIngestor,
    SQLiteMarketCapturePoller,
)
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime
from ai_kiwoom_gateway.storage.sqlite_identity import VerifiedDatabaseIdentity

from n2e_manifest_test_support import verified_identity_for


def _db(path: Path) -> apsw.Connection:
    connection = apsw.Connection(str(path))
    connection.execute("""CREATE TABLE raw_capture (
        capture_id TEXT, store_sequence INTEGER, collector_id TEXT,
        collector_sequence INTEGER, request_id TEXT, source_endpoint TEXT,
        received_at TEXT, request_context_json TEXT, payload_raw BLOB,
        payload_sha256 TEXT, payload_size_bytes INTEGER, session_id TEXT,
        payload_encoding TEXT, capture_fidelity TEXT, transport_status TEXT
    )""")
    connection.close()
    return apsw.Connection(str(path))


def _poll(path: Path, expected):
    return SQLiteMarketCapturePoller(
        MarketCaptureConsumerIngestor(ConsumerRuntime()),
        database_path=path, max_age_seconds=30, start_after_sequence=0,
        poll_interval_seconds=0.2, expected_database_identity=expected,
    )


def test_writer_consumer_same_physical_file_matches_and_rechecks_reopened_connection(tmp_path: Path):
    path = tmp_path / "shared.sqlite3"
    writer = _db(path)
    try:
        expected = verified_identity_for(path)
        assert isinstance(expected, VerifiedDatabaseIdentity)
        poller = _poll(path, expected)
        diag = poller.diagnostics()
        assert diag["database_identity_handshake_status"] == "MATCH"
        assert diag["database_identity"]["identity_key"] == expected["identity_key"]
        first = diag["database_identity_observations"]
        poller._read_batch()
        assert poller.diagnostics()["database_identity_observations"] == first + 1
    finally:
        writer.close()


def test_different_physical_file_fails_closed_before_poller_start(tmp_path: Path):
    writer_path = tmp_path / "writer.sqlite3"
    consumer_path = tmp_path / "consumer.sqlite3"
    writer = _db(writer_path)
    consumer = _db(consumer_path)
    try:
        expected = verified_identity_for(writer_path)
        with pytest.raises(ValueError, match="does not match expected Writer physical identity"):
            _poll(consumer_path, expected)
    finally:
        consumer.close()
        writer.close()


def test_missing_expected_identity_is_rejected_at_construction(tmp_path: Path):
    path = tmp_path / "raw.sqlite3"
    store = _db(path)
    try:
        with pytest.raises(ValueError, match="signature-verified Writer database identity is required"):
            _poll(path, None)
    finally:
        store.close()


def test_poller_keeps_wal_database_read_only(tmp_path: Path):
    path = tmp_path / "wal.sqlite3"
    writer = _db(path)
    writer.execute("PRAGMA journal_mode = WAL")
    writer.close()
    expected = verified_identity_for(path)
    poller = _poll(path, expected)
    assert poller._read_batch() == []
    uri = path.as_uri() + "?mode=ro"
    reader = apsw.Connection(uri, flags=apsw.SQLITE_OPEN_READONLY | apsw.SQLITE_OPEN_URI)
    try:
        assert str(reader.execute("PRAGMA journal_mode").fetchone()[0]).lower() == "wal"
        with pytest.raises(apsw.ReadOnlyError):
            reader.execute("INSERT INTO raw_capture (capture_id) VALUES ('forbidden')")
    finally:
        reader.close()
