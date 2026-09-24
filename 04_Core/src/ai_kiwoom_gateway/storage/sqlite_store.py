"""SQLite persistence for low-frequency Raw captures and metadata."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.errors import StorageError


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


class SQLiteStore:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    @classmethod
    def open(cls, db_path: str | Path) -> "SQLiteStore":
        connection = sqlite3.connect(str(db_path))
        connection.row_factory = sqlite3.Row
        return cls(connection)

    def initialize_schema(self, schema_path: str | Path) -> None:
        try:
            script = Path(schema_path).read_text(encoding="utf-8")
            self.connection.executescript(script)
            self.connection.commit()
        except (OSError, sqlite3.Error) as exc:
            self.connection.rollback()
            raise StorageError("failed to initialize SQLite schema") from exc

    def create_session(
        self,
        *,
        session_id: str,
        gateway_version: str,
        config_hash: str,
        host_instance_id: str,
        gateway_commit: str | None = None,
        started_at: datetime | None = None,
    ) -> None:
        started = started_at or datetime.now(timezone.utc)
        try:
            self.connection.execute(
                """INSERT INTO capture_session(
                    session_id, started_at, gateway_version, gateway_commit,
                    config_hash, host_instance_id, status
                ) VALUES (?, ?, ?, ?, ?, ?, 'RUNNING')""",
                (
                    session_id,
                    started.isoformat(),
                    gateway_version,
                    gateway_commit,
                    config_hash,
                    host_instance_id,
                ),
            )
            self.connection.commit()
        except sqlite3.Error as exc:
            self.connection.rollback()
            raise StorageError("failed to create capture session") from exc

    def insert_raw_capture(
        self,
        capture: PendingRawCapture,
        *,
        store_sequence: int,
    ) -> None:
        try:
            self.connection.execute(
                """INSERT INTO raw_capture(
                    capture_id, store_sequence, session_id,
                    collector_id, collector_sequence,
                    source, source_channel, source_endpoint, transport, capture_type,
                    asset_class, market, symbol,
                    request_id, subscription_id,
                    source_time_raw, source_time, source_time_quality,
                    received_at, capture_completed_at,
                    capture_fidelity, request_context_json,
                    payload_encoding, payload_raw, payload_sha256, payload_size_bytes,
                    transport_status, validation_json, metadata_json, created_at
                ) VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                )""",
                (
                    capture.capture_id,
                    store_sequence,
                    capture.session_id,
                    capture.collector_id,
                    capture.collector_sequence,
                    capture.source,
                    capture.source_channel,
                    capture.source_endpoint,
                    capture.transport,
                    capture.capture_type,
                    capture.asset_class,
                    capture.market,
                    capture.symbol,
                    capture.request_id,
                    capture.subscription_id,
                    capture.source_time_raw,
                    _iso(capture.source_time),
                    capture.source_time_quality,
                    _iso(capture.received_at),
                    _iso(capture.capture_completed_at),
                    capture.capture_fidelity,
                    json.dumps(
                        dict(capture.request_context),
                        ensure_ascii=False,
                        sort_keys=True,
                    ),
                    capture.payload_encoding,
                    sqlite3.Binary(capture.payload_raw),
                    capture.payload_sha256,
                    capture.payload_size_bytes,
                    capture.transport_status,
                    json.dumps(
                        dict(capture.validation),
                        ensure_ascii=False,
                        sort_keys=True,
                    ),
                    json.dumps(
                        dict(capture.metadata),
                        ensure_ascii=False,
                        sort_keys=True,
                    ),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            self.connection.commit()
        except sqlite3.Error as exc:
            self.connection.rollback()
            raise StorageError("failed to persist raw capture") from exc

    def fetch_raw_capture(self, capture_id: str) -> sqlite3.Row | None:
        return self.connection.execute(
            "SELECT * FROM raw_capture WHERE capture_id = ?",
            (capture_id,),
        ).fetchone()

    def close(self) -> None:
        self.connection.close()
