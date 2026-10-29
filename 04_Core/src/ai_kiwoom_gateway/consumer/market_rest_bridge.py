"""Read-only ingestion adapter for existing REST market captures.

The poller never issues provider REST requests. It reads immutable persisted
Raw captures only. A bootstrap sequence is required on first start; when a
sidecar checkpoint store is configured, later starts resume from its durable
cursor without silently resetting to an arbitrary historical sequence.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import math
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping

from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime
from ai_kiwoom_gateway.consumer.market_freshness import MAX_MARKET_DATA_AGE_SECONDS
from ai_kiwoom_gateway.consumer.market_feed_state import MarketFeedStateStore
from ai_kiwoom_gateway.normalizer.ka10051 import normalize_ka10051_capture
from ai_kiwoom_gateway.normalizer.ka20001 import normalize_ka20001_capture
from ai_kiwoom_gateway.normalizer.ka90005 import normalize_ka90005_capture
from ai_kiwoom_gateway.quality.ka90005 import evaluate_ka90005_candidate
from ai_kiwoom_gateway.quality.market_rest import (
    evaluate_ka10051_market_candidate,
    evaluate_ka20001_candidate,
)
from ai_kiwoom_gateway.replay.raw_integrity import verify_raw_payload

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
MAX_MARKET_CAPTURE_AGE_SECONDS = MAX_MARKET_DATA_AGE_SECONDS
FreshnessGate = Callable[[Mapping[str, Any], list[dict[str, Any]]], bool]


class MarketCaptureIngestionError(ValueError):
    """Raised when a persisted capture cannot safely become a market event."""


def _increment_reason(counters: dict[str, int], reason: str) -> None:
    counters[reason] = counters.get(reason, 0) + 1


def _ingestion_failure_reason(exc: MarketCaptureIngestionError) -> str:
    """Return a stable, payload-free reason code for diagnostics."""
    message = str(exc).lower()
    if "unsupported market capture endpoint" in message:
        return "UNSUPPORTED_ENDPOINT"
    if "missing required lineage" in message:
        return "MISSING_REQUIRED_LINEAGE"
    if "received_at" in message:
        return "INVALID_RECEIVED_AT"
    if "request_context_json" in message:
        return "INVALID_REQUEST_CONTEXT"
    if "payload_raw" in message or "payload is not utf-8 json" in message:
        return "INVALID_PAYLOAD"
    if "candidate market is not explicit" in message:
        return "INVALID_MARKET"
    if "freshness gate is not configured" in message:
        return "FRESHNESS_GATE_NOT_CONFIGURED"
    if "freshness gate rejected" in message:
        return "FRESHNESS_GATE_REJECTED"
    if "capture normalization failed" in message:
        return "NORMALIZATION_FAILED"
    return "INGESTION_REJECTED"


def _integrity_failure_reason(exc: Exception) -> str:
    """Classify malformed persisted rows without exposing raw payload content."""
    message = str(exc).lower()
    if "payload size mismatch" in message:
        return "PAYLOAD_SIZE_MISMATCH"
    if "payload sha256 mismatch" in message:
        return "PAYLOAD_SHA256_MISMATCH"
    if "stored payload is not valid utf-8 json" in message:
        return "INVALID_PAYLOAD_JSON"
    if "payload_raw is not stored as bytes" in message:
        return "INVALID_PAYLOAD_STORAGE_TYPE"
    if "request_context_json is not text json" in message:
        return "INVALID_REQUEST_CONTEXT_STORAGE_TYPE"
    if "request_context_json" in message and "json" in message:
        return "INVALID_REQUEST_CONTEXT_JSON"
    if "must be json object" in message:
        return "INVALID_REQUEST_CONTEXT_SHAPE"
    if "canonical json semantic hash" in message:
        return "NONDETERMINISTIC_CANONICAL_JSON"
    return type(exc).__name__.upper()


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
        self.event_rejection_reasons: dict[str, int] = {}
        self.capture_failure_reasons: dict[str, int] = {}
        self.last_error: str | None = None

    def diagnostics(self) -> dict[str, Any]:
        return {
            "component": "persisted-market-capture-ingestor",
            "captures_seen": self.captures_seen,
            "events_ingested": self.events_ingested,
            "events_rejected": self.events_rejected,
            "event_rejection_reasons": dict(sorted(self.event_rejection_reasons.items())),
            "captures_failed": self.captures_failed,
            "capture_failure_reasons": dict(sorted(self.capture_failure_reasons.items())),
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
                _increment_reason(
                    self.event_rejection_reasons,
                    "NO_MARKET_AGGREGATE_EVENT",
                )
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
                    _increment_reason(
                        self.event_rejection_reasons,
                        "RUNTIME_REJECTED_EVENT",
                    )
            self.last_error = None
            return accepted
        except MarketCaptureIngestionError as exc:
            self.captures_failed += 1
            _increment_reason(
                self.capture_failure_reasons,
                _ingestion_failure_reason(exc),
            )
            self.last_error = str(exc)
            raise


class SQLiteMarketCapturePoller:
    """Poll a Raw DB read-only, optionally persisting the consumer cursor.

    The sidecar checkpoint is separate from the source DB. A checkpoint is
    advanced after each row was ingested or rejected, so processing is
    at-least-once: a crash after ingestion but before checkpoint commit may
    replay one row. This is not an exactly-once guarantee.
    """

    def __init__(
        self,
        ingestor: MarketCaptureConsumerIngestor,
        *,
        database_path: str | Path,
        max_age_seconds: float,
        start_after_sequence: int | None = None,
        poll_interval_seconds: float = 1.0,
        batch_size: int = 100,
        checkpoint_store: MarketFeedStateStore | None = None,
        checkpoint_consumer_id: str | None = None,
    ) -> None:
        if not math.isfinite(max_age_seconds) or max_age_seconds <= 0:
            raise ValueError("max_age_seconds must be finite and positive")
        if max_age_seconds > MAX_MARKET_CAPTURE_AGE_SECONDS:
            raise ValueError("max_age_seconds must not exceed the 300-second policy ceiling")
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
        if (checkpoint_store is None) != (checkpoint_consumer_id is None):
            raise ValueError(
                "checkpoint_store and checkpoint_consumer_id must be supplied together"
            )
        if (
            checkpoint_store is not None
            and checkpoint_store.database_path == self.database_path
        ):
            raise ValueError(
                "consumer checkpoint database must be separate from the read-only source DB"
            )
        self.ingestor = ingestor
        self.max_age_seconds = max_age_seconds
        self.poll_interval_seconds = poll_interval_seconds
        self.batch_size = batch_size
        self._checkpoint_store = checkpoint_store
        self._checkpoint_consumer_id = checkpoint_consumer_id
        source_stat = self.database_path.stat()
        source_identity = (
            f"{self.database_path}|{source_stat.st_dev}|{source_stat.st_ino}"
        )
        self._source_id = hashlib.sha256(source_identity.encode("utf-8")).hexdigest()
        self.running = False
        self.rows_seen = 0
        self.rows_rejected_stale = 0
        self.duplicate_captures = 0
        self.integrity_failures = 0
        self.integrity_failure_reasons: dict[str, int] = {}
        self.ingestion_failure_reasons: dict[str, int] = {}
        self.read_errors = 0
        self.checkpoint_write_failures = 0
        self.last_error: str | None = None
        self._database_uri = self.database_path.as_uri() + "?mode=ro"
        self._verify_readable_schema()
        if checkpoint_store is None:
            self.cursor = start_after_sequence
        else:
            # A supplied start cursor seeds only a brand-new checkpoint. On
            # restart, the persisted checkpoint is authoritative. The source
            # identity includes the file identity so replacing the DB at the
            # same path does not silently reuse an old cursor.
            self.cursor = checkpoint_store.load_or_initialize_cursor(
                consumer_id=str(checkpoint_consumer_id),
                source_id=self._source_id,
                start_after_sequence=start_after_sequence,
            )
        if self.ingestor.freshness_gate is None:
            self.ingestor.freshness_gate = self._freshness_gate

    def _verify_readable_schema(self) -> None:
        required = {
            "capture_id", "store_sequence", "collector_id", "collector_sequence",
            "request_id", "source_endpoint", "received_at",
            "request_context_json", "payload_raw", "payload_sha256",
            "payload_size_bytes", "session_id", "payload_encoding",
            "capture_fidelity", "transport_status",
        }
        conn = sqlite3.connect(self._database_uri, uri=True, timeout=1.0)
        try:
            conn.execute("PRAGMA query_only = ON")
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
        except sqlite3.Error as exc:
            raise ValueError("market capture DB is not a readable SQLite store") from exc
        finally:
            conn.close()

    def _freshness_gate(
        self,
        record: Mapping[str, Any],
        events: list[dict[str, Any]],
    ) -> bool:
        del events
        try:
            received = _require_aware_timestamp(
                str(record.get("received_at")), field="received_at"
            ).astimezone(timezone.utc)
        except MarketCaptureIngestionError:
            return False
        age = (datetime.now(timezone.utc) - received).total_seconds()
        return 0 <= age <= self.max_age_seconds

    def diagnostics(self) -> dict[str, Any]:
        return {
            "component": "sqlite-market-capture-poller",
            "enabled": True,
            "cursor": self.cursor,
            "cursor_policy": (
                "DURABLE_CHECKPOINT_AT_LEAST_ONCE"
                if self._checkpoint_store is not None
                else "EXPLICIT_START_AFTER_SEQUENCE_NO_DURABLE_CHECKPOINT"
            ),
            "durable_checkpoint": self._checkpoint_store is not None,
            "checkpoint_semantics": (
                "AT_LEAST_ONCE_PROCESSING"
                if self._checkpoint_store is not None
                else "IN_MEMORY_ONLY"
            ),
            "checkpoint_write_failures": self.checkpoint_write_failures,
            "rows_seen": self.rows_seen,
            "rows_rejected_stale": self.rows_rejected_stale,
            "duplicate_captures": self.duplicate_captures,
            "integrity_failures": self.integrity_failures,
            "integrity_failure_reasons": dict(sorted(self.integrity_failure_reasons.items())),
            "ingestion_failure_reasons": dict(sorted(self.ingestion_failure_reasons.items())),
            "read_errors": self.read_errors,
            "last_error": self.last_error,
            "max_age_seconds": self.max_age_seconds,
            "freshness_basis": "RECEIVED_AT_AGE_ONLY",
            "read_only_database": True,
            "production_requests_enabled": False,
            "read_only": True,
            "execution_enabled": False,
        }

    def _read_batch(self) -> list[dict[str, Any]]:
        conn = sqlite3.connect(self._database_uri, uri=True, timeout=1.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA query_only = ON")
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
                reason = _ingestion_failure_reason(exc)
                _increment_reason(self.ingestion_failure_reasons, reason)
                if reason == "FRESHNESS_GATE_REJECTED":
                    self.rows_rejected_stale += 1
                self.last_error = type(exc).__name__
            except (ValueError, TypeError, KeyError) as exc:
                self.integrity_failures += 1
                _increment_reason(
                    self.integrity_failure_reasons,
                    _integrity_failure_reason(exc),
                )
                self.last_error = type(exc).__name__
            finally:
                # Persist only after this row was either ingested or explicitly
                # rejected. A crash between runtime ingestion and checkpoint
                # commit can replay one row; this is at-least-once, not exactly-once.
                try:
                    if self._checkpoint_store is not None:
                        self._checkpoint_store.advance_cursor(
                            consumer_id=str(self._checkpoint_consumer_id),
                            source_id=self._source_id,
                            store_sequence=sequence,
                        )
                    self.cursor = max(self.cursor, sequence)
                    self.rows_seen += 1
                except Exception as exc:
                    self.checkpoint_write_failures += 1
                    self.last_error = "CHECKPOINT_WRITE_FAILED"
                    self.running = False
                    raise RuntimeError(
                        "durable consumer checkpoint write failed; poller stopped"
                    ) from exc
        return ingested

    async def run(self) -> None:
        self.running = True
        try:
            while self.running:
                try:
                    await self.poll_once()
                except Exception as exc:
                    self.read_errors += 1
                    # A checkpoint write failure stops this poller and keeps
                    # its specific fail-closed reason visible in diagnostics.
                    if self.running:
                        self.last_error = type(exc).__name__
                await asyncio.sleep(self.poll_interval_seconds)
        finally:
            self.running = False

    def stop(self) -> None:
        self.running = False
