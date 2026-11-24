from __future__ import annotations

import sqlite3
from pathlib import Path
import pytest

from ai_kiwoom_gateway.consumer.market_rest_bridge import MarketCaptureConsumerIngestor, SQLiteMarketCapturePoller
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore


def _db(path: Path) -> SQLiteStore:
    store = SQLiteStore.open(path)
    store.connection.execute("""CREATE TABLE raw_capture (
        capture_id TEXT, store_sequence INTEGER, collector_id TEXT,
        collector_sequence INTEGER, request_id TEXT, source_endpoint TEXT,
        received_at TEXT, request_context_json TEXT, payload_raw BLOB,
        payload_sha256 TEXT, payload_size_bytes INTEGER, session_id TEXT,
        payload_encoding TEXT, capture_fidelity TEXT, transport_status TEXT
    )""")
    store.connection.commit()
    return store


def _poll(path: Path, expected=None):
    return SQLiteMarketCapturePoller(
        MarketCaptureConsumerIngestor(ConsumerRuntime()),
        database_path=path, max_age_seconds=30, start_after_sequence=0,
        poll_interval_seconds=0.2, expected_database_identity=expected,
    )


def test_writer_consumer_same_physical_file_matches(tmp_path: Path):
    path = tmp_path / "shared.sqlite3"
    writer = _db(path)
    try:
        expected = writer.main_database_identity()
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
    writer = _db(tmp_path / "writer.sqlite3")
    consumer = _db(tmp_path / "consumer.sqlite3")
    try:
        expected = writer.main_database_identity()
        with pytest.raises(ValueError, match="does not match expected Writer physical identity"):
            _poll(tmp_path / "consumer.sqlite3", expected)
    finally:
        consumer.close()
        writer.close()


def test_missing_expected_identity_is_explicitly_not_configured(tmp_path: Path):
    store = _db(tmp_path / "raw.sqlite3")
    try:
        poller = _poll(tmp_path / "raw.sqlite3")
        assert poller.diagnostics()["database_identity_handshake_status"] == "NOT_CONFIGURED"
    finally:
        store.close()
