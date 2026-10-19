"""Read-only ingestion adapter for existing REST market captures.

This module does not issue REST requests or enable endpoints. Callers must
provide persisted Raw capture rows from an explicitly approved capture pipeline
and a freshness policy. Provider data is normalized and quality-gated before
it reaches ConsumerRuntime.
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
FreshnessGate = Callable[[Mapping[str, Any], list[dict[str, Any]]], bool]


class MarketCaptureIngestionError(ValueError):
    """Raised when a persisted capture cannot safely become a market event."""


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
    """Pure transform: no network, token, database or runtime operations."""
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

    try:
        candidates = normalizer(
            record,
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
    """Adapter from persisted capture rows to the existing Consumer runtime.

    A freshness policy is mandatory; without it, no event is ingested. This
    class never owns a collector, credentials, HTTP client or scheduler.
    """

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
            "read_only": True,
            "execution_enabled": False,
            "production_requests_enabled": False,
            "source_verification": "PENDING_DIRECT_RUNTIME",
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
    """Poll a caller-selected existing Raw capture DB in SQLite read-only mode."""

    def __init__(
        self,
        ingestor: MarketCaptureConsumerIngestor,
        *,
        database_path: str | Path,
        max_age_seconds: float,
        poll_interval_seconds: float = 1.0,
        batch_size: int = 100,
    ) -> None:
        if not math.isfinite(max_age_seconds) or max_age_seconds <= 0:
            raise ValueError("max_age_seconds must be finite and positive")
        if not math.isfinite(poll_interval_seconds) or poll_interval_seconds < 0.2:
            raise ValueError("poll_interval_seconds must be at least 0.2")
        if not 1 <= batch_size <= 1000:
            raise ValueError("batch_size must be between 1 and 1000")
        self.database_path = Path(database_path).expanduser().resolve()
        if not self.database_path.is_file():
            raise FileNotFoundError("market capture database does not exist")
        self.ingestor = ingestor
        self.max_age_seconds = max_age_seconds
        self.poll_interval_seconds = poll_interval_seconds
        self.batch_size = batch_size
        self.cursor = 0
        self.running = False
        self.rows_seen = 0
        self.rows_rejected_stale = 0
        self.duplicate_captures = 0
        self.integrity_failures = 0
        self._seen_capture_fingerprints: set[str] = set()
        self.read_errors = 0
        self.last_error: str | None = None
        self._database_uri = self.database_path.as_uri() + "?mode=ro"
        self._verify_readable_schema()
        if self.ingestor.freshness_gate is None:
            self.ingestor.freshness_gate = self._freshness_gate

    def _verify_readable_schema(self) -> None:
        required = {
            "capture_id", "store_sequence", "collector_id", "collector_sequence",
            "request_id", "source_endpoint", "received_at",
            "request_context_json", "payload_raw", "payload_sha256",
            "payload_size_bytes",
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
            "rows_seen": self.rows_seen,
            "rows_rejected_stale": self.rows_rejected_stale,
            "duplicate_captures": self.duplicate_captures,
            "integrity_failures": self.integrity_failures,
            "read_errors": self.read_errors,
            "last_error": self.last_error,
            "max_age_seconds": self.max_age_seconds,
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
                       payload_sha256, payload_size_bytes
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

    @staticmethod
    def _capture_fingerprint(record: Mapping[str, Any]) -> str:
        request_context = record.get("request_context_json")
        if isinstance(request_context, str):
            try:
                parsed_context = json.loads(request_context)
                context_text = json.dumps(
                    parsed_context, sort_keys=True, separators=(",", ":")
                )
            except json.JSONDecodeError:
                context_text = request_context
        else:
            context_text = json.dumps(
                request_context, sort_keys=True, separators=(",", ":")
            )
        material = "\\x1f".join(
            (
                str(record.get("source_endpoint", "")),
                str(record.get("request_id") or ""),
                context_text,
                str(record.get("payload_sha256", "")),
                str(record.get("payload_size_bytes", "")),
            )
        )
        return hashlib.sha256(material.encode("utf-8")).hexdigest()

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
                verify_raw_payload(
                    payload_raw=payload_raw,
                    expected_sha256=str(row.get("payload_sha256", "")),
                    expected_size_bytes=int(row.get("payload_size_bytes", -1)),
                )
                fingerprint = self._capture_fingerprint(row)
                if fingerprint in self._seen_capture_fingerprints:
                    self.duplicate_captures += 1
                    continue
                self._seen_capture_fingerprints.add(fingerprint)
                count = await self.ingestor.ingest_capture(row)
                ingested += count
                self.last_error = None
            except MarketCaptureIngestionError as exc:
                if "freshness gate rejected" in str(exc):
                    self.rows_rejected_stale += 1
                self.last_error = type(exc).__name__
            except (ValueError, TypeError) as exc:
                # Integrity or decode failures never reach the normalizer.
                self.integrity_failures += 1
                self.last_error = type(exc).__name__
            finally:
                # Skip poison/stale rows after recording a bounded diagnostic;
                # Raw capture remains immutable for offline inspection.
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
