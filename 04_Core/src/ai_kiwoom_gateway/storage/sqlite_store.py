"""SQLite persistence for low-frequency Raw captures and metadata."""

from __future__ import annotations

import json
import sqlite3
from typing import Any
from datetime import datetime, timezone
from pathlib import Path

from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.errors import DatabaseOperationError, StorageError
from ai_kiwoom_gateway.storage.apsw_adapter import APSWConnectionAdapter
from ai_kiwoom_gateway.storage.db_protocol import StorageConnectionProtocol
from ai_kiwoom_gateway.observability.runtime_metrics import (
    RuntimeMetricsRecorder,
    get_process_runtime_metrics,
)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


class SQLiteStore:
    def __init__(
        self,
        connection: sqlite3.Connection | StorageConnectionProtocol,
        *,
        metrics: RuntimeMetricsRecorder | None = None,
        admission_lease: Any | None = None,
    ) -> None:
        self.connection = connection
        self._is_apsw = isinstance(connection, APSWConnectionAdapter)
        self._metrics = metrics or get_process_runtime_metrics()
        self._admission_lease = admission_lease

    @classmethod
    def open(
        cls,
        db_path: str | Path,
        *,
        metrics: RuntimeMetricsRecorder | None = None,
    ) -> "SQLiteStore":
        connection = sqlite3.connect(str(db_path))
        connection.row_factory = sqlite3.Row
        return cls(connection, metrics=metrics)

    @property
    def metrics_snapshot(self) -> dict[str, object]:
        return self._metrics.snapshot()

    def _commit_write(self) -> None:
        self.connection.commit()
        self._metrics.record_sqlite_write_success()

    def _rollback_write_failure(self, exc: Exception) -> None:
        self.connection.rollback()
        self._metrics.record_sqlite_write_failure(type(exc).__name__)

    def _blob_binding(self, payload: bytes) -> bytes | memoryview:
        if isinstance(self.connection, APSWConnectionAdapter):
            return self.connection.blob(payload)
        return sqlite3.Binary(payload)

    def initialize_schema(self, schema_path: str | Path, *, expected_version: str = "0.1") -> None:
        """Initialize a fresh DB or verify an exact existing schema version.

        Existing databases are never silently upgraded. A different recorded
        version fails closed and requires an explicit migration workflow.
        """
        path = Path(schema_path)
        try:
            script = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise StorageError("failed to read SQLite schema") from exc

        if expected_version not in {"0.1", "0.2"}:
            raise ValueError("unsupported expected storage schema version")
        if f"VALUES ('storage_schema_version', '{expected_version}')" not in script:
            raise StorageError("schema file does not declare the expected version")

        existing_tables = {
            str(row[0]) for row in self.connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        has_schema_meta = "schema_meta" in existing_tables
        recorded_version = None
        if has_schema_meta:
            row = self.connection.execute(
                "SELECT value FROM schema_meta WHERE key='storage_schema_version'"
            ).fetchone()
            recorded_version = None if row is None else str(row[0])

        if has_schema_meta and recorded_version is None:
            raise StorageError("existing database has no recorded storage schema version")
        if recorded_version is not None and recorded_version != expected_version:
            raise StorageError(
                f"storage schema version mismatch: expected {expected_version}, found {recorded_version}; explicit migration required"
            )
        if recorded_version is None and existing_tables:
            raise StorageError("unversioned non-empty database is not initialized automatically")

        try:
            self.connection.executescript(script)
            self._commit_write()
        except (sqlite3.Error, DatabaseOperationError) as exc:
            self._rollback_write_failure(exc)
            raise StorageError("failed to initialize SQLite schema") from exc

        version_row = self.connection.execute(
            "SELECT value FROM schema_meta WHERE key='storage_schema_version'"
        ).fetchone()
        if version_row is None or str(version_row[0]) != expected_version:
            raise StorageError("initialized storage schema version does not match expectation")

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
        except (sqlite3.Error, DatabaseOperationError) as exc:
            self._rollback_write_failure(exc)
            raise StorageError("failed to create capture session") from exc

    def _insert_raw_capture_row(self, capture: PendingRawCapture, *, store_sequence: int) -> None:
        self.connection.execute(
            """INSERT INTO raw_capture(
                capture_id, store_sequence, session_id, collector_id, collector_sequence,
                source, source_channel, source_endpoint, transport, capture_type,
                asset_class, market, symbol, request_id, subscription_id,
                source_time_raw, source_time, source_time_quality, received_at,
                capture_completed_at, capture_fidelity, request_context_json,
                payload_encoding, payload_raw, payload_sha256, payload_size_bytes,
                transport_status, validation_json, metadata_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                      ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                capture.capture_id, store_sequence, capture.session_id,
                capture.collector_id, capture.collector_sequence, capture.source,
                capture.source_channel, capture.source_endpoint, capture.transport,
                capture.capture_type, capture.asset_class, capture.market, capture.symbol,
                capture.request_id, capture.subscription_id, capture.source_time_raw,
                _iso(capture.source_time), capture.source_time_quality,
                _iso(capture.received_at), _iso(capture.capture_completed_at),
                capture.capture_fidelity,
                json.dumps(dict(capture.request_context), ensure_ascii=False, sort_keys=True),
                capture.payload_encoding, self._blob_binding(capture.payload_raw),
                capture.payload_sha256, capture.payload_size_bytes, capture.transport_status,
                json.dumps(dict(capture.validation), ensure_ascii=False, sort_keys=True),
                json.dumps(dict(capture.metadata), ensure_ascii=False, sort_keys=True),
                datetime.now(timezone.utc).isoformat(),
            ),
        )

    def insert_raw_capture(self, capture: PendingRawCapture, *, store_sequence: int) -> None:
        try:
            self._insert_raw_capture_row(capture, store_sequence=store_sequence)
            self._commit_write()
        except (sqlite3.Error, DatabaseOperationError) as exc:
            self._rollback_write_failure(exc)
            raise StorageError("failed to persist raw capture") from exc

    def persist_raw_capture_with_source_cursor(
        self, capture: PendingRawCapture, *, store_sequence: int,
        source_identity: str, expected_previous_sequence: int, adapter_sequence: int,
    ) -> None:
        """Atomically insert OpenAPI Raw and CAS its Adapter cursor."""
        if not source_identity or not source_identity.strip():
            raise ValueError("source_identity must not be empty")
        if capture.capture_type != "RAW_REALTIME_EVENT" or capture.source_channel != "KIWOOM_OPENAPI_PLUS":
            raise ValueError("source cursor transaction accepts only OpenAPI+ Raw events")
        if capture.collector_sequence != adapter_sequence:
            raise ValueError("capture sequence does not match Adapter sequence")
        if expected_previous_sequence < 0 or adapter_sequence != expected_previous_sequence + 1:
            raise ValueError("Adapter sequence must advance by exactly one")
        try:
            self.connection.execute("BEGIN IMMEDIATE")
            row = self.connection.execute(
                """SELECT last_adapter_sequence FROM source_cursor_checkpoint
                   WHERE source_identity=? AND collector_id=?""",
                (source_identity, capture.collector_id),
            ).fetchone()
            if row is None:
                raise StorageError("source cursor checkpoint is missing")
            if int(row["last_adapter_sequence"]) != expected_previous_sequence:
                raise StorageError("source cursor compare-and-set conflict")
            self._insert_raw_capture_row(capture, store_sequence=store_sequence)
            result = self.connection.execute(
                """UPDATE source_cursor_checkpoint SET last_adapter_sequence=?, updated_at=?
                   WHERE source_identity=? AND collector_id=? AND last_adapter_sequence=?""",
                (adapter_sequence, datetime.now(timezone.utc).isoformat(),
                 source_identity, capture.collector_id, expected_previous_sequence),
            )
            if result.rowcount != 1:
                raise StorageError("source cursor compare-and-set conflict")
            self._commit_write()
        except Exception as exc:
            self.connection.rollback()
            self._metrics.record_sqlite_write_failure(type(exc).__name__)
            if isinstance(exc, StorageError) and not isinstance(exc, DatabaseOperationError):
                raise
            raise StorageError("failed to atomically persist Raw and source cursor") from exc

    def load_source_cursor_checkpoint(self, *, source_identity: str, collector_id: str) -> int | None:
        row = self.connection.execute(
            """SELECT last_adapter_sequence FROM source_cursor_checkpoint
               WHERE source_identity=? AND collector_id=?""",
            (source_identity, collector_id),
        ).fetchone()
        return None if row is None else int(row["last_adapter_sequence"])

    def initialize_source_cursor_checkpoint(
        self, *, source_identity: str, collector_id: str, initial_sequence: int = 0
    ) -> None:
        """Explicit bootstrap helper; never called automatically."""
        if not source_identity or not source_identity.strip() or initial_sequence < 0:
            raise ValueError("valid source identity and non-negative sequence are required")
        if not collector_id or not collector_id.strip():
            raise ValueError("collector_id must not be empty")
        try:
            self.connection.execute(
                """INSERT INTO source_cursor_checkpoint
                   (source_identity, collector_id, last_adapter_sequence, updated_at)
                   VALUES (?, ?, ?, ?) ON CONFLICT(source_identity, collector_id) DO NOTHING""",
                (source_identity, collector_id, initial_sequence, datetime.now(timezone.utc).isoformat()),
            )
            row = self.connection.execute(
                """SELECT last_adapter_sequence FROM source_cursor_checkpoint
                   WHERE source_identity=? AND collector_id=?""",
                (source_identity, collector_id),
            ).fetchone()
            if row is None or int(row["last_adapter_sequence"]) != initial_sequence:
                self.connection.rollback()
                raise StorageError(
                    "source cursor bootstrap conflict: existing checkpoint differs from requested initial sequence"
                )
            self._commit_write()
        except DatabaseOperationError as exc:
            self._rollback_write_failure(exc)
            raise StorageError("failed to initialize source cursor checkpoint") from exc
        except StorageError:
            raise
        except sqlite3.Error as exc:
            self._rollback_write_failure(exc)
            raise StorageError("failed to initialize source cursor checkpoint") from exc

    def fetch_raw_capture(self, capture_id: str) -> Any | None:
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
        except (sqlite3.Error, DatabaseOperationError) as exc:
            self._rollback_write_failure(exc)
            raise StorageError("failed to create raw segment catalog row") from exc

    def _insert_storage_audit(
        self,
        *,
        action: str,
        session_id: str | None,
        segment_id: str | None,
        capture_id: str | None,
        severity: str,
        details: dict[str, object] | None,
        occurred_at: datetime | None = None,
    ) -> None:
        self.connection.execute(
            """INSERT INTO storage_audit(
                occurred_at, action, session_id, segment_id,
                capture_id, severity, details_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                (occurred_at or datetime.now(timezone.utc)).isoformat(),
                action,
                session_id,
                segment_id,
                capture_id,
                severity,
                json.dumps(details or {}, ensure_ascii=False, sort_keys=True),
            ),
        )

    def record_storage_audit(
        self,
        *,
        action: str,
        session_id: str | None = None,
        segment_id: str | None = None,
        capture_id: str | None = None,
        severity: str = "INFO",
        details: dict[str, object] | None = None,
        occurred_at: datetime | None = None,
    ) -> None:
        """Persist a standalone audit record using the store's write boundary."""
        try:
            self._insert_storage_audit(
                action=action,
                session_id=session_id,
                segment_id=segment_id,
                capture_id=capture_id,
                severity=severity,
                details=details,
                occurred_at=occurred_at,
            )
            self._commit_write()
        except (sqlite3.Error, DatabaseOperationError) as exc:
            self._rollback_write_failure(exc)
            raise StorageError("failed to record storage audit") from exc

    def update_raw_segment_progress(
        self,
        *,
        segment_id: str,
        last_store_sequence: int,
        last_received_at: datetime,
        event_count: int,
        file_size_bytes: int,
        audit_details: dict[str, object] | None = None,
    ) -> None:
        try:
            cursor = self.connection.execute(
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
            if cursor.rowcount != 1:
                self.connection.rollback()
                self._metrics.record_sqlite_write_failure(
                    "RawSegmentStateConflict"
                )
                raise StorageError(
                    "raw segment is missing or not OPEN"
                )
            if audit_details is not None:
                segment = self.fetch_raw_segment(segment_id)
                self._insert_storage_audit(
                    action="RAW_SEGMENT_PROGRESS",
                    session_id=segment["session_id"],
                    segment_id=segment_id,
                    capture_id=audit_details.get("capture_id"),
                    severity=str(audit_details.get("severity", "INFO")),
                    details=audit_details,
                )
            self._commit_write()
        except (sqlite3.Error, DatabaseOperationError) as exc:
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
        audit_details: dict[str, object] | None = None,
    ) -> None:
        if status not in {"CLOSED", "VERIFIED", "RECOVERED", "CORRUPT", "ARCHIVED"}:
            raise ValueError("unsupported raw segment close status")
        try:
            cursor = self.connection.execute(
                """UPDATE raw_segment
                SET last_store_sequence = ?,
                    last_received_at = ?,
                    event_count = ?,
                    file_size_bytes = ?,
                    segment_sha256 = ?,
                    status = ?,
                    closed_at = ?
                WHERE segment_id = ? AND status = 'OPEN'""",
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
            if cursor.rowcount != 1:
                self.connection.rollback()
                self._metrics.record_sqlite_write_failure(
                    "RawSegmentStateConflict"
                )
                raise StorageError(
                    "raw segment is missing or not OPEN"
                )
            if audit_details is not None:
                segment = self.fetch_raw_segment(segment_id)
                self._insert_storage_audit(
                    action="RAW_SEGMENT_CLOSED",
                    session_id=segment["session_id"],
                    segment_id=segment_id,
                    capture_id=audit_details.get("capture_id"),
                    severity=str(audit_details.get("severity", "INFO")),
                    details=audit_details,
                )
            self._commit_write()
        except (sqlite3.Error, DatabaseOperationError) as exc:
            self._rollback_write_failure(exc)
            raise StorageError("failed to close raw segment catalog") from exc

    def fetch_raw_segment(self, segment_id: str) -> sqlite3.Row | None:
        return self.connection.execute(
            "SELECT * FROM raw_segment WHERE segment_id = ?",
            (segment_id,),
        ).fetchone()

    def list_raw_segments(self, session_id: str) -> list[Any]:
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
            if cursor.rowcount != 1:
                raise StorageError("capture session is missing or already finalized")
            self._commit_write()
        except (sqlite3.Error, DatabaseOperationError) as exc:
            self._rollback_write_failure(exc)
            raise StorageError("failed to finalize capture session") from exc

    def close(self) -> None:
        # Keep Writer admission closed if SQLite connection close fails.
        self.connection.close()
        lease = self._admission_lease
        if lease is not None:
            lease.release()
            self._admission_lease = None
