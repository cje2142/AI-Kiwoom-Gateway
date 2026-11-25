"""Read-only ingestion adapter for existing REST market captures.

The poller never issues provider REST requests. It reads immutable persisted
Raw captures only; an explicit store-sequence start is required so startup
never silently replays historical market state.
"""
from __future__ import annotations

import asyncio
import json
import math
import apsw
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping

from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime
from ai_kiwoom_gateway.normalizer.ka10051 import normalize_ka10051_capture
from ai_kiwoom_gateway.normalizer.ka20001 import normalize_ka20001_capture
from ai_kiwoom_gateway.normalizer.ka90005 import normalize_ka90005_capture
from ai_kiwoom_gateway.quality.ka90005 import evaluate_ka90005_candidate
from ai_kiwoom_gateway.quality.market_rest import (
    evaluate_ka10051_market_candidate,
    evaluate_ka20001_candidate,
)
from ai_kiwoom_gateway.replay.raw_integrity import verify_raw_payload
from ai_kiwoom_gateway.storage.sqlite_identity import (
    VerifiedDatabaseIdentity,
    same_sqlite_file_identity,
    sqlite_main_file_identity,
)

_NORMALIZERS = {
    "ka90005": normalize_ka90005_capture,
    "ka20001": normalize_ka20001_capture,
    "ka10051": normalize_ka10051_capture,
}
_MARKET_EVENT_TYPES = {
    "ka90005": "PROGRAM_FLOW",
    "ka20001": "MARKET_INDEX_BREADTH",
    "ka10051": "MARKET_INVESTOR_FLOW",
}
_ALLOWED_MARKETS = {"KOSPI", "KOSDAQ"}
SOURCE_TIME_MAX_AGE_SECONDS = 300.0
FreshnessGate = Callable[[Mapping[str, Any], list[dict[str, Any]]], bool]


class MarketCaptureIngestionError(ValueError):
    """Raised when a persisted capture cannot safely become a market event."""


def _mapping_row(cursor: apsw.Cursor, row: tuple[object, ...]) -> dict[str, object]:
    description = cursor.get_description()
    if description is None:
        raise ValueError("SQLite row has no column description")
    return {str(column[0]): value for column, value in zip(description, row)}


def _require_aware_timestamp(value: Any, *, field: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise MarketCaptureIngestionError(f"{field} is missing")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise MarketCaptureIngestionError(f"{field} is invalid") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise MarketCaptureIngestionError(f"{field} must be timezone-aware")
    return parsed


def normalize_market_capture(
    record: Mapping[str, Any],
    *,
    normalized_at: datetime | None = None,
) -> list[dict[str, Any]]:
    """Normalize one stored Raw row; no network, token, or runtime operations."""
    endpoint = str(record.get("source_endpoint", ""))
    normalizer = _NORMALIZERS.get(endpoint)
    if normalizer is None:
        raise MarketCaptureIngestionError("unsupported market capture endpoint")

    required_lineage = (
        "capture_id", "collector_id", "collector_sequence", "store_sequence",
        "received_at", "request_context_json", "payload_raw",
    )
    missing = [key for key in required_lineage if record.get(key) is None]
    if missing:
        raise MarketCaptureIngestionError(
            f"capture missing required lineage: {','.join(missing)}"
        )
    _require_aware_timestamp(str(record.get("received_at")), field="received_at")

    # Stored Raw JSON is bytes; keep the verified bytes for the existing
    # normalizers, while request_context_json is parsed from its stored JSON.
    normalizer_record = dict(record)
    raw_context = normalizer_record["request_context_json"]
    if isinstance(raw_context, bytes):
        raw_context = raw_context.decode("utf-8")
    if isinstance(raw_context, memoryview):
        raw_context = raw_context.tobytes().decode("utf-8")
    if isinstance(raw_context, str):
        try:
            normalizer_record["request_context_json"] = json.loads(raw_context)
        except json.JSONDecodeError as exc:
            raise MarketCaptureIngestionError("request_context_json is invalid JSON") from exc

    raw_payload = normalizer_record["payload_raw"]
    if isinstance(raw_payload, memoryview):
        raw_payload = raw_payload.tobytes()
    if isinstance(raw_payload, bytearray):
        raw_payload = bytes(raw_payload)
    if isinstance(raw_payload, bytes):
        try:
            normalizer_record["payload_raw"] = json.loads(raw_payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise MarketCaptureIngestionError("payload_raw is not UTF-8 JSON") from exc
    elif isinstance(raw_payload, str):
        try:
            normalizer_record["payload_raw"] = json.loads(raw_payload)
        except json.JSONDecodeError as exc:
            raise MarketCaptureIngestionError("payload_raw is invalid JSON") from exc

    try:
        candidates = normalizer(
            normalizer_record,
            normalized_at=normalized_at or datetime.now(timezone.utc),
        )
    except Exception as exc:
        raise MarketCaptureIngestionError(
            f"capture normalization failed: {type(exc).__name__}"
        ) from exc

    output: list[dict[str, Any]] = []
    expected_type = _MARKET_EVENT_TYPES[endpoint]
    for candidate in candidates:
        if candidate.get("event_type") != expected_type:
            # Do not silently mix sector rows into the market-only route.
            continue
        if candidate.get("market") not in _ALLOWED_MARKETS:
            raise MarketCaptureIngestionError(
                "candidate market is not explicit KOSPI/KOSDAQ"
            )
        _require_aware_timestamp(str(candidate.get("received_at")), field="received_at")

        if endpoint == "ka90005":
            quality = evaluate_ka90005_candidate(
                candidate,
                source_verification="PENDING_DIRECT_RUNTIME",
                runtime_freshness_verified=False,
            )
        elif endpoint == "ka20001":
            quality = evaluate_ka20001_candidate(
                candidate,
                source_verification="SPEC_VERIFIED",
            )
        else:
            quality = evaluate_ka10051_market_candidate(
                candidate,
                source_verification="SPEC_VERIFIED",
            )
        event = dict(candidate)
        event["data_quality"] = quality.data_quality
        event["quality_report"] = quality.quality_report
        output.append(event)
    return output


class MarketCaptureConsumerIngestor:
    """Adapter from persisted capture rows to the existing Consumer runtime."""

    def __init__(
        self,
        runtime: ConsumerRuntime,
        *,
        freshness_gate: FreshnessGate | None = None,
    ) -> None:
        self.runtime = runtime
        self.freshness_gate = freshness_gate
        self.captures_seen = 0
        self.events_ingested = 0
        self.events_rejected = 0
        self.captures_failed = 0
        self.last_error: str | None = None

    def diagnostics(self) -> dict[str, Any]:
        return {
            "component": "persisted-market-capture-ingestor",
            "captures_seen": self.captures_seen,
            "events_ingested": self.events_ingested,
            "events_rejected": self.events_rejected,
            "captures_failed": self.captures_failed,
            "last_error": self.last_error,
            "freshness_gate_configured": self.freshness_gate is not None,
            "freshness_basis": "RECEIVED_AT_AGE_ONLY",
            "source_verification": "PENDING_DIRECT_RUNTIME",
            "read_only": True,
            "execution_enabled": False,
            "production_requests_enabled": False,
        }

    async def ingest_capture(self, record: Mapping[str, Any]) -> int:
        self.captures_seen += 1
        try:
            events = normalize_market_capture(record)
            if not events:
                self.events_rejected += 1
                self.last_error = "capture produced no market aggregate event"
                return 0
            if self.freshness_gate is None:
                raise MarketCaptureIngestionError(
                    "operator-approved freshness gate is not configured"
                )
            if not self.freshness_gate(record, events):
                raise MarketCaptureIngestionError("freshness gate rejected capture")
            accepted = 0
            for event in events:
                if await self.runtime.ingest_event(event):
                    accepted += 1
                    self.events_ingested += 1
                else:
                    self.events_rejected += 1
            self.last_error = None
            return accepted
        except MarketCaptureIngestionError as exc:
            self.captures_failed += 1
            self.last_error = str(exc)
            raise


class SQLiteMarketCapturePoller:
    """Poll an existing Raw DB in read-only mode from an explicit sequence.

    No default cursor is allowed: silently beginning at sequence zero would
    replay historical records into an empty ConsumerRuntime on process restart.
    A durable restart checkpoint is intentionally out of scope for this patch.
    """

    def __init__(
        self,
        ingestor: MarketCaptureConsumerIngestor,
        *,
        database_path: str | Path,
        max_age_seconds: float,
        start_after_sequence: int | None = None,
        poll_interval_seconds: float = 1.0,
        expected_database_identity: VerifiedDatabaseIdentity,
        batch_size: int = 100,
    ) -> None:
        if not math.isfinite(max_age_seconds) or max_age_seconds <= 0:
            raise ValueError("max_age_seconds must be finite and positive")
        if not math.isfinite(poll_interval_seconds) or poll_interval_seconds < 0.2:
            raise ValueError("poll_interval_seconds must be at least 0.2")
        if not 1 <= batch_size <= 1000:
            raise ValueError("batch_size must be between 1 and 1000")
        if (
            isinstance(start_after_sequence, bool)
            or not isinstance(start_after_sequence, int)
            or start_after_sequence < 0
        ):
            raise ValueError("start_after_sequence must be an explicit non-negative integer")
        self.database_path = Path(database_path).expanduser().resolve()
        if not self.database_path.is_file():
            raise FileNotFoundError("market capture database does not exist")
        self.ingestor = ingestor
        self.max_age_seconds = max_age_seconds
        self.poll_interval_seconds = poll_interval_seconds
        self.batch_size = batch_size
        self.cursor = start_after_sequence
        self.running = False
        self.rows_seen = 0
        self.rows_rejected_stale = 0
        self.source_time_checked_rows = 0
        self.source_time_unverified_rows = 0
        self.rows_rejected_unverified_source_time = 0
        self.rows_rejected_stale_source_time = 0
        self.source_time_invalid_rows = 0
        self.duplicate_captures = 0
        self.integrity_failures = 0
        self.read_errors = 0
        self.last_error: str | None = None
        self._database_uri = self.database_path.as_uri() + "?mode=ro"
        identity_fields = (
            "database_name", "database_path", "identity_method", "volume_serial",
            "file_index", "identity_key",
        )
        if not isinstance(expected_database_identity, VerifiedDatabaseIdentity):
            raise ValueError("signature-verified Writer database identity is required")
        if any(not expected_database_identity.get(key, "").strip() for key in identity_fields):
            raise ValueError("complete verified Writer database identity is required")
        if (
            expected_database_identity["database_name"] != "main"
            or expected_database_identity["identity_method"]
            != "WINDOWS_SQLITE_OPEN_HANDLE_VOLUME_SERIAL_FILE_INDEX"
            or expected_database_identity["identity_key"]
            != f"{expected_database_identity['volume_serial']}:{expected_database_identity['file_index']}"
        ):
            raise ValueError("expected Writer database identity is invalid or unsupported")
        self.expected_database_identity = dict(expected_database_identity)
        self.database_identity_handshake_status = "PENDING"
        self.database_identity: dict[str, str] | None = None
        self.database_identity_observations = 0
        self._verify_readable_schema()
        if self.ingestor.freshness_gate is None:
            self.ingestor.freshness_gate = self._freshness_gate

    def _observe_database_identity(self, connection: apsw.Connection) -> None:
        identity = sqlite_main_file_identity(connection)
        if not same_sqlite_file_identity(self.expected_database_identity, identity):
            self.database_identity_handshake_status = "MISMATCH"
            raise ValueError("Consumer SQLite main database does not match expected Writer physical identity")
        self.database_identity_handshake_status = "MATCH"
        if self.database_identity is not None and not same_sqlite_file_identity(self.database_identity, identity):
            self.database_identity_handshake_status = "MISMATCH"
            raise ValueError("SQLite main database physical identity changed between poll connections")
        self.database_identity = identity
        self.database_identity_observations += 1

    def _verify_readable_schema(self) -> None:
        required = {
            "capture_id", "store_sequence", "collector_id", "collector_sequence",
            "request_id", "source_endpoint", "received_at",
            "request_context_json", "payload_raw", "payload_sha256",
            "payload_size_bytes", "session_id", "payload_encoding",
            "capture_fidelity", "transport_status",
        }
        conn = apsw.Connection(
            self._database_uri,
            flags=apsw.SQLITE_OPEN_READONLY | apsw.SQLITE_OPEN_URI,
        )
        conn.set_busy_timeout(1000)
        try:
            conn.execute("PRAGMA query_only = ON")
            self._observe_database_identity(conn)
            columns = {
                str(row[1])
                for row in conn.execute("PRAGMA table_info(raw_capture)").fetchall()
            }
            if not columns:
                raise ValueError("market capture DB has no raw_capture table")
            missing = sorted(required - columns)
            if missing:
                raise ValueError(
                    "market capture DB schema missing required columns: "
                    + ", ".join(missing)
                )
        except apsw.Error as exc:
            raise ValueError("market capture DB is not a readable SQLite store") from exc
        finally:
            conn.close()

    def _freshness_gate(
        self,
        record: Mapping[str, Any],
        events: list[dict[str, Any]],
    ) -> bool:
        # Only an authoritative exact Provider Source-Time may pass this gate.
        # DERIVED_DATE is not accepted: ka90005 request-date / cntr_tm row
        # binding and event-vs-aggregate semantics remain unverified.
        # MISSING/RECEIVE_TIME_FALLBACK never pass by using received_at.
        source_time_qualities = {
            str(event.get("source_time_quality") or "MISSING").upper()
            for event in events
        }
        if source_time_qualities and source_time_qualities.issubset({"EXACT"}):
            source_times: list[datetime] = []
            try:
                for event in events:
                    source_times.append(
                        _require_aware_timestamp(
                            str(event.get("source_time")), field="source_time"
                        ).astimezone(timezone.utc)
                    )
            except MarketCaptureIngestionError:
                self.rows_rejected_stale_source_time += 1
                return False
            self.source_time_checked_rows += 1
            latest_source_time = max(source_times)
            source_age = (datetime.now(timezone.utc) - latest_source_time).total_seconds()
            if not 0 <= source_age <= SOURCE_TIME_MAX_AGE_SECONDS:
                self.rows_rejected_stale_source_time += 1
                return False
        elif source_time_qualities and source_time_qualities.issubset(
            {"MISSING", "RECEIVE_TIME_FALLBACK", "DERIVED_DATE"}
        ):
            # No approved receive-time substitute exists for this Source-Time
            # gate. Preserve partial Raw evidence but do not deliver it.
            self.source_time_unverified_rows += 1
            self.rows_rejected_unverified_source_time += 1
            return False
        else:
            self.source_time_invalid_rows += 1
            return False

        # Delivery recency remains independent from Provider Source-Time.
        try:
            received = _require_aware_timestamp(
                str(record.get("received_at")), field="received_at"
            ).astimezone(timezone.utc)
        except MarketCaptureIngestionError:
            return False
        received_age = (datetime.now(timezone.utc) - received).total_seconds()
        return 0 <= received_age <= self.max_age_seconds

    def diagnostics(self) -> dict[str, Any]:
        return {
            "component": "sqlite-market-capture-poller",
            "enabled": True,
            "cursor": self.cursor,
            "cursor_policy": "EXPLICIT_START_AFTER_SEQUENCE_NO_DURABLE_CHECKPOINT",
            "rows_seen": self.rows_seen,
            "rows_rejected_stale": self.rows_rejected_stale,
            "duplicate_captures": self.duplicate_captures,
            "integrity_failures": self.integrity_failures,
            "read_errors": self.read_errors,
            "last_error": self.last_error,
            "max_age_seconds": self.max_age_seconds,
            "freshness_basis": "PROVIDER_SOURCE_TIME_EXACT_ONLY_300S_PLUS_SEPARATE_RECEIVED_AT_DELIVERY_BOUND",
            "source_time_max_age_seconds": SOURCE_TIME_MAX_AGE_SECONDS,
            "source_time_policy": "EXACT_ONLY_MAX_AGE_300S; DERIVED_DATE_MISSING_AND_RECEIVE_TIME_FALLBACK_FAIL_CLOSED; NO_RECEIVED_AT_SUBSTITUTE",
            "source_time_checked_rows": self.source_time_checked_rows,
            "source_time_unverified_rows": self.source_time_unverified_rows,
            "rows_rejected_unverified_source_time": self.rows_rejected_unverified_source_time,
            "rows_rejected_stale_source_time": self.rows_rejected_stale_source_time,
            "source_time_invalid_rows": self.source_time_invalid_rows,
            "database_identity": self.database_identity,
            "database_identity_observations": self.database_identity_observations,
            "database_identity_handshake_status": self.database_identity_handshake_status,
            "expected_writer_database_identity_key": (
                self.expected_database_identity["identity_key"]
            ),
            "read_only_database": True,
            "production_requests_enabled": False,
            "read_only": True,
            "execution_enabled": False,
        }

    def _read_batch(self) -> list[dict[str, Any]]:
        conn = apsw.Connection(
            self._database_uri,
            flags=apsw.SQLITE_OPEN_READONLY | apsw.SQLITE_OPEN_URI,
        )
        conn.set_busy_timeout(1000)
        conn.set_row_trace(_mapping_row)
        try:
            conn.execute("PRAGMA query_only = ON")
            self._observe_database_identity(conn)
            rows = conn.execute(
                """
                SELECT capture_id, store_sequence, collector_id,
                       collector_sequence, request_id, source_endpoint,
                       received_at, request_context_json, payload_raw,
                       payload_sha256, payload_size_bytes, session_id,
                       payload_encoding, capture_fidelity, transport_status
                FROM raw_capture
                WHERE source_endpoint IN ('ka90005', 'ka20001', 'ka10051')
                  AND store_sequence > ?
                ORDER BY store_sequence ASC
                LIMIT ?
                """,
                (self.cursor, self.batch_size),
            ).fetchall()
            return [dict(row) for row in rows]
        finally:
            conn.close()

    async def poll_once(self) -> int:
        rows = await asyncio.to_thread(self._read_batch)
        ingested = 0
        for row in rows:
            sequence = int(row["store_sequence"])
            try:
                payload_raw = row.get("payload_raw")
                if isinstance(payload_raw, memoryview):
                    payload_raw = payload_raw.tobytes()
                if isinstance(payload_raw, bytearray):
                    payload_raw = bytes(payload_raw)
                if not isinstance(payload_raw, bytes):
                    raise ValueError("raw payload is not stored as bytes")
                verified = verify_raw_payload(
                    payload_raw=payload_raw,
                    expected_sha256=str(row.get("payload_sha256", "")),
                    expected_size_bytes=int(row.get("payload_size_bytes", -1)),
                )
                row["payload_raw"] = verified.parsed_payload
                raw_context = row.get("request_context_json")
                if not isinstance(raw_context, str):
                    raise ValueError("stored request_context_json is not text JSON")
                context = json.loads(raw_context)
                if not isinstance(context, dict):
                    raise ValueError("stored request_context_json must be JSON object")
                row["request_context_json"] = context
                count = await self.ingestor.ingest_capture(row)
                ingested += count
                self.last_error = None
            except MarketCaptureIngestionError as exc:
                if "freshness gate rejected" in str(exc):
                    self.rows_rejected_stale += 1
                self.last_error = type(exc).__name__
            except (ValueError, TypeError, KeyError) as exc:
                self.integrity_failures += 1
                self.last_error = type(exc).__name__
            finally:
                # Advance past poison/stale rows, but never cross a sequence gap:
                # selected endpoint rows are ordered and non-target rows do not
                # participate in the market stream cursor.
                self.cursor = max(self.cursor, sequence)
                self.rows_seen += 1
        return ingested

    async def run(self) -> None:
        self.running = True
        try:
            while self.running:
                try:
                    await self.poll_once()
                except Exception as exc:
                    self.read_errors += 1
                    self.last_error = type(exc).__name__
                await asyncio.sleep(self.poll_interval_seconds)
        finally:
            self.running = False

    def stop(self) -> None:
        self.running = False
