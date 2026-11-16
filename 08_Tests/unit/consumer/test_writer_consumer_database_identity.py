from __future__ import annotations

from pathlib import Path

import pytest

from ai_kiwoom_gateway.consumer.market_rest_bridge import (
    MarketCaptureConsumerIngestor,
    SQLiteMarketCapturePoller,
)
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime
from ai_kiwoom_gateway.storage.sqlite_identity import same_sqlite_file_identity
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore


REPO_ROOT = Path(__file__).resolve().parents[3]
SCHEMA_PATH = REPO_ROOT / "04_Core" / "storage" / "schema_v0.1.sql"


def _initialize_writer_database(path: Path) -> SQLiteStore:
    store = SQLiteStore.open(path)
    try:
        store.initialize_schema(SCHEMA_PATH)
    except Exception:
        store.close()
        raise
    return store


def _open_consumer_poller(
    path: Path,
    *,
    expected_database_identity: dict[str, str] | None = None,
) -> SQLiteMarketCapturePoller:
    return SQLiteMarketCapturePoller(
        MarketCaptureConsumerIngestor(ConsumerRuntime()),
        database_path=path,
        max_age_seconds=30,
        start_after_sequence=0,
        poll_interval_seconds=0.2,
        expected_database_identity=expected_database_identity,
    )


def test_writer_and_consumer_poller_report_same_physical_database(tmp_path: Path) -> None:
    database_path = tmp_path / "shared-market-raw.sqlite3"
    writer = _initialize_writer_database(database_path)
    try:
        writer_identity = writer.main_database_identity()
        poller = _open_consumer_poller(
            database_path,
            expected_database_identity=writer_identity,
        )
        diagnostics = poller.diagnostics()
        consumer_identity = diagnostics["database_identity"]
        assert diagnostics["database_identity_handshake_status"] == "MATCH"

        assert writer_identity["identity_key"]
        assert consumer_identity["identity_key"]
        assert writer_identity["database_path"] == consumer_identity["database_path"]
        assert same_sqlite_file_identity(writer_identity, consumer_identity)
    finally:
        writer.close()


def test_writer_and_consumer_poller_detect_distinct_physical_databases(
    tmp_path: Path,
) -> None:
    writer_path = tmp_path / "writer-market-raw.sqlite3"
    consumer_path = tmp_path / "consumer-market-raw.sqlite3"
    writer = _initialize_writer_database(writer_path)
    consumer_seed = _initialize_writer_database(consumer_path)
    try:
        writer_identity = writer.main_database_identity()
        consumer_seed_identity = consumer_seed.main_database_identity()
        poller = _open_consumer_poller(consumer_path)
        consumer_identity = poller.diagnostics()["database_identity"]

        assert not same_sqlite_file_identity(writer_identity, consumer_identity)
        assert same_sqlite_file_identity(consumer_seed_identity, consumer_identity)
    finally:
        consumer_seed.close()
        writer.close()

def test_writer_consumer_runtime_handshake_fails_closed_on_different_database(
    tmp_path: Path,
) -> None:
    writer_path = tmp_path / "writer-expected.sqlite3"
    consumer_path = tmp_path / "consumer-actual.sqlite3"
    writer = _initialize_writer_database(writer_path)
    consumer_seed = _initialize_writer_database(consumer_path)
    try:
        expected_writer_identity = writer.main_database_identity()
        with pytest.raises(ValueError, match="does not match expected Writer physical identity"):
            _open_consumer_poller(
                consumer_path,
                expected_database_identity=expected_writer_identity,
            )
    finally:
        consumer_seed.close()
        writer.close()


def test_writer_consumer_runtime_handshake_accepts_same_physical_database(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "writer-consumer-shared.sqlite3"
    writer = _initialize_writer_database(database_path)
    try:
        expected_writer_identity = writer.main_database_identity()
        poller = _open_consumer_poller(
            database_path,
            expected_database_identity=expected_writer_identity,
        )
        diagnostics = poller.diagnostics()
        assert diagnostics["database_identity_handshake_status"] == "MATCH"
        assert (
            diagnostics["expected_writer_database_identity_key"]
            == expected_writer_identity["identity_key"]
        )
    finally:
        writer.close()

