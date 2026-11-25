"""SQLite persistence for low-frequency Raw captures and metadata."""

from __future__ import annotations

import json
import apsw
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.observability.runtime_metrics import (
    RuntimeMetricsRecorder,
    get_process_runtime_metrics,
)
from ai_kiwoom_gateway.storage.sqlite_identity import sqlite_main_file_identity


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


class SQLiteStore:
    def __init__(
        self,
        connection: apsw.Connection,
        *,
        metrics: RuntimeMetricsRecorder | None = None,
    ) -> None:
        self.connection = connection
        self._metrics = metrics or get_process_runtime_metrics()

    @classmethod
    def open(
        cls,
        db_path: str | Path,
        *,
        metrics: RuntimeMetricsRecorder | None = None,
    ) -> "SQLiteStore":
        connection = apsw.Connection(str(db_path))
        connection.set_row_trace(_mapping_row)
        return cls(connection, metrics=metrics)

    def main_database_identity(self) -> dict[str, str]:
        """Return physical identity from this store's actual open SQLite handle."""
        return sqlite_main_file_identity(self.connection)

    @property
    def metrics_snapshot(self) -> dict[str, object]:
        return self._metrics.snapshot()

    def _commit_write(self) -> None:
        # APSW leaves transactions in SQLite autocommit mode unless an explicit
        # BEGIN is issued. Each store mutation is a single committed statement.
        self._metrics.record_sqlite_write_success()

    def _rollback_write_failure(self, exc: Exception) -> None:
        if not self.connection.get_autocommit():
            self.connection.execute("ROLLBACK")
        error_code = "IntegrityError" if isinstance(exc, apsw.ConstraintError) else type(exc).__name__
        self._metrics.record_sqlite_write_failure(error_code)

    def initialize_schema(self, schema_path: str | Path) -> None:
        try:
            script = Path(schema_path).read_text(encoding="utf-8")
        except OSError as exc:
            raise StorageError("failed to read SQLite schema") from exc

        try:
            statement = ""
            for line in script.splitlines(keepends=True):
                statement += line
                if sqlite3.complete_statement(statement):
                    self.connection.execute(statement)
                    statement = ""
            if statement.strip():
                raise StorageError("SQLite schema contains an incomplete statement")
            self._commit_write()
        except apsw.Error as exc:
            self._rollback_write_failure(exc)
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
            self._commit_write()
        except apsw.Error as exc:
            self._rollback_write_failure(exc)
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
                    bytes(capture.payload_raw),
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
            self._commit_write()
        except apsw.Error as exc:
            self._rollback_write_failure(exc)
            raise StorageError("failed to persist raw capture") from exc

    def fetch_raw_capture(self, capture_id: str) -> dict[str, object] | None:
        return self.connection.execute(
            "SELECT * FROM raw_capture WHERE capture_id = ?",
            (capture_id,),
        ).fetchone()

    def create_raw_segment(
        self,
        *,
        segment_id: str,
        session_id: str,
        source: str,
        source_channel: str,
        source_endpoint: str,
        symbol: str,
        file_path: str,
        first_store_sequence: int,
        first_received_at: datetime,
        market: str | None = None,
    ) -> None:
        try:
            self.connection.execute(
                """INSERT INTO raw_segment(
                    segment_id, session_id, source, source_channel,
                    source_endpoint, market, symbol, file_path, format,
                    first_store_sequence, first_received_at,
                    event_count, status, created_at
                ) VALUES (?, ?, ?, ?,
                    ?, ?, ?, ?, 'NDJSON',
                    ?, ?, 0, 'OPEN', ?
                )""",
                (
                    segment_id,
                    session_id,
                    source,
                    source_channel,
                    source_endpoint,
                    market,
                    symbol,
                    file_path,
                    first_store_sequence,
                    first_received_at.isoformat(),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            self._commit_write()
        except apsw.Error as exc:
            self._rollback_write_failure(exc)
            raise StorageError("failed to create raw segment catalog row") from exc

    def update_raw_segment_progress(
        self,
        *,
        segment_id: str,
        last_store_sequence: int,
        last_received_at: datetime,
        event_count: int,
        file_size_bytes: int,
    ) -> None:
        try:
            self.connection.execute(
                """UPDATE raw_segment
                SET last_store_sequence = ?,
                    last_received_at = ?,
                    event_count = ?,
                    file_size_bytes = ?
                WHERE segment_id = ? AND status = 'OPEN'""",
                (
                    last_store_sequence,
                    last_received_at.isoformat(),
                    event_count,
                    file_size_bytes,
                    segment_id,
                ),
            )
            self._commit_write()
        except apsw.Error as exc:
            self._rollback_write_failure(exc)
            raise StorageError("failed to update raw segment catalog") from exc

    def close_raw_segment(
        self,
        *,
        segment_id: str,
        last_store_sequence: int,
        last_received_at: datetime,
        event_count: int,
        file_size_bytes: int,
        segment_sha256: str,
        status: str = "CLOSED",
    ) -> None:
        if status not in {"CLOSED", "VERIFIED", "RECOVERED", "CORRUPT", "ARCHIVED"}:
            raise ValueError("unsupported raw segment close status")
        try:
            self.connection.execute(
                """UPDATE raw_segment
                SET last_store_sequence = ?,
                    last_received_at = ?,
                    event_count = ?,
                    file_size_bytes = ?,
                    segment_sha256 = ?,
                    status = ?,
                    closed_at = ?
                WHERE segment_id = ?""",
                (
                    last_store_sequence,
                    last_received_at.isoformat(),
                    event_count,
                    file_size_bytes,
                    segment_sha256,
                    status,
                    datetime.now(timezone.utc).isoformat(),
                    segment_id,
                ),
            )
            self._commit_write()
        except apsw.Error as exc:
            self._rollback_write_failure(exc)
            raise StorageError("failed to close raw segment catalog") from exc

    def fetch_raw_segment(self, segment_id: str) -> dict[str, object] | None:
        return self.connection.execute(
            "SELECT * FROM raw_segment WHERE segment_id = ?",
            (segment_id,),
        ).fetchone()

    def list_raw_segments(self, session_id: str) -> list[dict[str, object]]:
        return list(
            self.connection.execute(
                """SELECT * FROM raw_segment
                WHERE session_id = ?
                ORDER BY first_store_sequence""",
                (session_id,),
            ).fetchall()
        )

    def finish_session(
        self,
        *,
        session_id: str,
        status: str,
        notes: str | None = None,
        ended_at: datetime | None = None,
    ) -> None:
        if status not in {"CLOSED", "CRASHED"}:
            raise ValueError("session status must be CLOSED or CRASHED")
        ended = ended_at or datetime.now(timezone.utc)
        try:
            cursor = self.connection.execute(
                """UPDATE capture_session
                SET ended_at = ?, status = ?, notes = ?
                WHERE session_id = ? AND status = 'RUNNING'""",
                (ended.isoformat(), status, notes, session_id),
            )
            if self.connection.changes() != 1:
                raise StorageError("capture session is missing or already finalized")
            self._commit_write()
        except apsw.Error as exc:
            self._rollback_write_failure(exc)
            raise StorageError("failed to finalize capture session") from exc

    def close(self) -> None:
        self.connection.close()


def _mapping_row(cursor: apsw.Cursor, row: tuple[object, ...]) -> dict[str, object]:
    description = cursor.get_description()
    if description is None:
        raise ValueError("SQLite row has no column description")
    return {str(column[0]): value for column, value in zip(description, row)}
