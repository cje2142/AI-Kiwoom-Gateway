from __future__ import annotations

from pathlib import Path
from datetime import datetime, timedelta, timezone

import apsw
import pytest

from ai_kiwoom_gateway.consumer.market_rest_bridge import (
    MarketCaptureConsumerIngestor,
    SQLiteMarketCapturePoller,
)
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime
from ai_kiwoom_gateway.storage.sqlite_identity import VerifiedDatabaseIdentity
from ai_kiwoom_gateway.consumer.trust_snapshot import (
    ConsumerManifestTrustRecord,
    ConsumerManifestTrustSnapshot,
    ConsumerTrustPolicy,
)
from n2e_manifest_test_support import (
    verified_identity_for,
    _SyntheticConsumerTrustRoot,
    _SyntheticConsumerRevisionState,
)
from dataclasses import replace
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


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


def test_signature_trust_failure_never_mints_verified_identity(tmp_path: Path):
    writer_path = tmp_path / "writer.sqlite3"
    writer = _db(writer_path)
    try:
        signed, public, _ = __import__(
            "n2e_manifest_test_support"
        ).signed_manifest_for(writer_path)
        now = datetime.now(timezone.utc)
        root_private = Ed25519PrivateKey.generate()
        record = ConsumerManifestTrustRecord(
            key_id="test-key", algorithm="Ed25519", public_key=public,
            status="REVOKED", not_before=now-timedelta(minutes=1),
            not_after=now+timedelta(hours=1), provenance="test-revoked",
        )
        unsigned = ConsumerManifestTrustSnapshot(
            schema_version=1, registry_id="consumer-test-registry",
            authority_id="consumer-test-authority", audience="consumer-test-deployment",
            revision=1, issued_at=now-timedelta(seconds=1),
            expires_at=now+timedelta(minutes=5), records=(record,),
            signature_algorithm="Ed25519", signing_key_id="consumer-root-test",
            signature=b"\\x00"*64,
        )
        snapshot = replace(
            unsigned,
            signature=root_private.sign(
                b"ai-kiwoom-gateway-consumer-trust-snapshot-v1:" + unsigned.canonical_bytes()
            ),
        )
        root_public = root_private.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        policy = ConsumerTrustPolicy(
            expected_registry_id="consumer-test-registry",
            expected_authority_id="consumer-test-authority",
            expected_audience="consumer-test-deployment",
            maximum_snapshot_age=timedelta(minutes=10),
        )
        with pytest.raises(ValueError, match="rejected Manifest key"):
            from ai_kiwoom_gateway.capture.manifest_signing import verify_writer_manifest
            verify_writer_manifest(
                signed, trust_snapshot=snapshot,
                trust_root=_SyntheticConsumerTrustRoot(root_public),
                trust_policy=policy,
                revision_state=_SyntheticConsumerRevisionState(),
            )
    finally:
        writer.close()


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
