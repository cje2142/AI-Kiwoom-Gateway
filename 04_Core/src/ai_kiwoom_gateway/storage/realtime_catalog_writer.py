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
