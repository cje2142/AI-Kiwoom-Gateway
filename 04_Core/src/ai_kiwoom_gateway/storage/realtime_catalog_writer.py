"""Realtime NDJSON + SQLite raw_segment catalog writer with rotation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.errors import AmbiguousStorageCommitError, StorageError
from ai_kiwoom_gateway.storage.realtime_segment import (
    REALTIME_SEGMENT_ENDPOINTS,
    RealtimeNdjsonSegmentWriter,
)
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore


@dataclass
class _OpenSegment:
    segment_id: str
    writer: RealtimeNdjsonSegmentWriter
    first_store_sequence: int
    last_store_sequence: int
    first_received_at: datetime
    last_received_at: datetime


class RealtimeSegmentStorageWriter:
    def __init__(
        self,
        *,
        store: SQLiteStore,
        root: str | Path,
        max_events: int | None = None,
    ) -> None:
        if max_events is not None and max_events <= 0:
            raise ValueError("max_events must be > 0 when set")
        self._store = store
        self._root = Path(root)
        self._max_events = max_events
        self._open: dict[tuple[str, str, str], _OpenSegment] = {}
        self._ambiguous: set[tuple[str, str, str]] = set()

    def append(
        self,
        capture: PendingRawCapture,
        *,
        store_sequence: int,
    ) -> str:
        if capture.source_endpoint not in REALTIME_SEGMENT_ENDPOINTS:
            raise StorageError("UNSUPPORTED_REALTIME_ENDPOINT")
        if capture.capture_type != "RAW_REALTIME_EVENT":
            raise StorageError("INVALID_REALTIME_CAPTURE_TYPE")
        if capture.symbol is None:
            raise StorageError("MISSING_SYMBOL")

        if store_sequence <= 0:
            raise ValueError("store_sequence must be > 0")
        trading_date = capture.received_at.astimezone(ZoneInfo("Asia/Seoul")).strftime("%Y%m%d")
        key = (capture.source_endpoint, trading_date, capture.symbol)
        if key in self._ambiguous:
            raise AmbiguousStorageCommitError(
                "Realtime segment is quarantined after an ambiguous storage failure"
            )

        segment = self._open.get(key)
        if segment is None:
            segment = self._open_segment(
                capture=capture,
                store_sequence=store_sequence,
                trading_date=trading_date,
            )
            self._open[key] = segment

        try:
            result = segment.writer.append(
                capture,
                store_sequence=store_sequence,
            )
        except Exception:
            # Do not continue writing into a segment whose append outcome is unknown.
            self._ambiguous.add(key)
            raise
        try:
            self._store.update_raw_segment_progress(
                segment_id=segment.segment_id,
                last_store_sequence=store_sequence,
                last_received_at=capture.received_at,
                event_count=segment.writer.event_count,
                file_size_bytes=result.file_size_bytes,
                audit_details={
                    "capture_id": capture.capture_id,
                    "store_sequence": store_sequence,
                    "event_sha256": result.event_sha256,
                    "file_size_bytes": result.file_size_bytes,
                },
            )
        except Exception as exc:
            # The line has been appended; automatic reappend is forbidden.
            self._ambiguous.add(key)
            raise AmbiguousStorageCommitError(
                "NDJSON append succeeded but raw_segment progress commit failed; "
                "segment quarantined pending read-only reconciliation"
            ) from exc

        segment.last_store_sequence = store_sequence
        segment.last_received_at = capture.received_at

        if (
            self._max_events is not None
            and segment.writer.event_count >= self._max_events
        ):
            self._close_key(key)

        return f"NDJSON:{result.file_path}"

    def reconcile_session(self, session_id: str) -> list[dict[str, object]]:
        """Read-only comparison of NDJSON segment files and catalog metadata."""
        import hashlib
        import json

        results: list[dict[str, object]] = []
        for row in self._store.list_raw_segments(session_id):
            path = Path(row["file_path"])
            issues: list[str] = []
            record_count = 0
            first_sequence: int | None = None
            last_sequence: int | None = None
            event_hashes: list[str] = []
            payload = b""
            if not path.exists():
                issues.append("FILE_MISSING")
            else:
                try:
                    payload = path.read_bytes()
                    lines = payload.splitlines(keepends=True)
                    if payload and not payload.endswith(b"\n"):
                        issues.append("TRAILING_PARTIAL_LINE")
                    for index, line in enumerate(lines, start=1):
                        complete_line = line.endswith(b"\n")
                        # Parse a trailing fragment for diagnostics when it is valid JSON,
                        # but keep the partial-line issue so it can never be considered CLEAN.
                        raw_line = line[:-1] if complete_line else line
                        try:
                            record = json.loads(raw_line.decode("utf-8"))
                        except (UnicodeDecodeError, json.JSONDecodeError):
                            issues.append(f"INVALID_JSON_LINE:{index}")
                            continue
                        if not isinstance(record, dict):
                            issues.append(f"INVALID_RECORD_SHAPE:{index}")
                            continue
                        if not isinstance(record.get("capture_id"), str) or not record["capture_id"]:
                            issues.append(f"MISSING_CAPTURE_ID:{index}")
                        sequence = record.get("store_sequence")
                        if not isinstance(sequence, int) or isinstance(sequence, bool) or sequence <= 0:
                            issues.append(f"INVALID_STORE_SEQUENCE:{index}")
                            continue
                        if first_sequence is None:
                            first_sequence = sequence
                        if last_sequence is not None and sequence <= last_sequence:
                            issues.append(f"NON_MONOTONIC_SEQUENCE:{index}")
                        last_sequence = sequence
                        record_count += 1
                        event_hashes.append(hashlib.sha256(raw_line).hexdigest())
                except OSError:
                    issues.append("FILE_READ_ERROR")

            actual_size = len(payload)
            actual_sha = hashlib.sha256(payload).hexdigest() if path.exists() and not issues else None
            if record_count != row["event_count"]:
                issues.append("EVENT_COUNT_MISMATCH")
            if row["file_size_bytes"] is not None and actual_size != row["file_size_bytes"]:
                issues.append("FILE_SIZE_MISMATCH")
            if row["first_store_sequence"] != first_sequence:
                issues.append("FIRST_SEQUENCE_MISMATCH")
            if row["last_store_sequence"] != last_sequence:
                issues.append("LAST_SEQUENCE_MISMATCH")
            if row["segment_sha256"] is not None and actual_sha is not None and actual_sha != row["segment_sha256"]:
                issues.append("SEGMENT_SHA256_MISMATCH")
            results.append({
                "segment_id": row["segment_id"],
                "file_path": str(path),
                "catalog_status": row["status"],
                "record_count": record_count,
                "first_store_sequence": first_sequence,
                "last_store_sequence": last_sequence,
                "file_size_bytes": actual_size,
                "segment_sha256": actual_sha,
                "event_sha256": event_hashes,
                "issues": sorted(set(issues)),
                "status": "CLEAN" if not issues else "MISMATCH",
            })
        return results

    def close_all(self) -> None:
        if self._ambiguous.intersection(self._open):
            raise AmbiguousStorageCommitError(
                "Cannot close quarantined realtime segments before read-only reconciliation"
            )
        for key in list(self._open):
            self._close_key(key)

    def _open_segment(
        self,
        *,
        capture: PendingRawCapture,
        store_sequence: int,
        trading_date: str,
    ) -> _OpenSegment:
        assert capture.symbol is not None
        segment_id = str(uuid4())
        writer = RealtimeNdjsonSegmentWriter(
            root=self._root,
            source_endpoint=capture.source_endpoint,
            trading_date=trading_date,
            symbol=capture.symbol,
            segment_id=segment_id,
        )
        self._store.create_raw_segment(
            segment_id=segment_id,
            session_id=capture.session_id,
            source=capture.source,
            source_channel=capture.source_channel,
            source_endpoint=capture.source_endpoint,
            market=capture.market,
            symbol=capture.symbol,
            file_path=str(writer.path),
            first_store_sequence=store_sequence,
            first_received_at=capture.received_at,
        )
        return _OpenSegment(
            segment_id=segment_id,
            writer=writer,
            first_store_sequence=store_sequence,
            last_store_sequence=store_sequence,
            first_received_at=capture.received_at,
            last_received_at=capture.received_at,
        )

    def _close_key(self, key: tuple[str, str, str]) -> None:
        segment = self._open[key]
        summary = segment.writer.close_summary()
        self._store.close_raw_segment(
            segment_id=segment.segment_id,
            last_store_sequence=segment.last_store_sequence,
            last_received_at=segment.last_received_at,
            event_count=summary["event_count"],
            file_size_bytes=summary["file_size_bytes"],
            segment_sha256=summary["segment_sha256"],
            status="CLOSED",
            audit_details={
                "store_sequence": segment.last_store_sequence,
                "event_count": summary["event_count"],
                "file_size_bytes": summary["file_size_bytes"],
                "segment_sha256": summary["segment_sha256"],
            },
        )
        # Retain the active entry until both the file summary and catalog close
        # have succeeded. A close failure must remain visible to shutdown/recovery.
        self._open.pop(key, None)
