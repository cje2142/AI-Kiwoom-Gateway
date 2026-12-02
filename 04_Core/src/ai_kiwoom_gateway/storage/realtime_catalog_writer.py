"""Realtime NDJSON + SQLite raw_segment catalog writer with retry reconciliation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.storage.models import StorageAck
from ai_kiwoom_gateway.storage.realtime_segment import (
    REALTIME_SEGMENT_ENDPOINTS,
    RealtimeNdjsonSegmentWriter,
)
from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator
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
        allocator: StoreSequenceAllocator,
        root: str | Path,
        max_events: int | None = None,
    ) -> None:
        if max_events is not None and max_events <= 0:
            raise ValueError("max_events must be > 0 when set")
        self._store = store
        self._allocator = allocator
        self._root = Path(root)
        self._max_events = max_events
        self._open: dict[tuple[str, str, str], _OpenSegment] = {}

    async def submit(self, capture: PendingRawCapture) -> StorageAck:
        if capture.source_endpoint not in REALTIME_SEGMENT_ENDPOINTS:
            return StorageAck(
                status="COLLECTED_NOT_PERSISTED",
                capture_id=capture.capture_id,
                store_sequence=None,
                storage_location=None,
                error_code="UNSUPPORTED_REALTIME_ENDPOINT",
            )
        if capture.symbol is None:
            return StorageAck(
                status="COLLECTED_NOT_PERSISTED",
                capture_id=capture.capture_id,
                store_sequence=None,
                storage_location=None,
                error_code="MISSING_SYMBOL",
            )

        trading_date = capture.received_at.astimezone(ZoneInfo("Asia/Seoul")).strftime("%Y%m%d")
        key = (capture.source_endpoint, trading_date, capture.symbol)
        segment = self._open.get(key)
        if segment is None:
            segment = self._recover_open_segment(
                capture=capture,
                trading_date=trading_date,
            )
            if segment is not None:
                self._open[key] = segment

        if segment is None:
            store_sequence = await self._allocator.next_sequence()
            segment = self._open_segment(
                capture=capture,
                store_sequence=store_sequence,
                trading_date=trading_date,
            )
            self._open[key] = segment
        else:
            store_sequence = await self._existing_or_next_sequence(segment, capture)

        try:
            result = segment.writer.append(capture, store_sequence=store_sequence)
            summary = segment.writer.reconcile_summary()
            # A previously appended capture can be retried after the prior
            # Catalog progress update failed. Reconcile the catalog to the
            # actual append-only file state; append() will not duplicate it.
            self._store.update_raw_segment_progress(
                segment_id=segment.segment_id,
                last_store_sequence=int(summary["last_store_sequence"] or store_sequence),
                last_received_at=(
                    datetime.fromisoformat(summary["last_received_at"])
                    if summary["last_received_at"] else capture.received_at
                ),
                event_count=int(summary["event_count"]),
                file_size_bytes=int(summary["file_size_bytes"]),
            )
        except Exception:
            # Keep this writer/segment open so a retry can locate capture_id in
            # the file and reconcile rather than appending a second line.
            raise

        segment.last_store_sequence = int(summary["last_store_sequence"] or store_sequence)
        segment.last_received_at = (
            datetime.fromisoformat(summary["last_received_at"])
            if summary["last_received_at"] else capture.received_at
        )

        if self._max_events is not None and segment.writer.event_count >= self._max_events:
            self._close_key(key)

        return StorageAck(
            status="PERSISTED",
            capture_id=capture.capture_id,
            store_sequence=result.store_sequence,
            storage_location=f"NDJSON:{result.file_path}",
        )

    def _recover_open_segment(
        self,
        *,
        capture: PendingRawCapture,
        trading_date: str,
    ) -> _OpenSegment | None:
        assert capture.symbol is not None
        row = self._store.find_open_raw_segment(
            source_endpoint=capture.source_endpoint,
            trading_date=trading_date,
            symbol=capture.symbol,
        )
        if row is None:
            return None
        filename = Path(str(row["file_path"])).stem
        prefix = f"{capture.symbol}_"
        if not filename.startswith(prefix):
            raise ValueError("OPEN_SEGMENT_PATH_IDENTITY_MISMATCH")
        segment_id = filename[len(prefix):]
        writer = RealtimeNdjsonSegmentWriter(
            root=self._root,
            source_endpoint=capture.source_endpoint,
            trading_date=trading_date,
            symbol=capture.symbol,
            segment_id=segment_id,
        )
        summary = writer.reconcile_summary()
        first_received = datetime.fromisoformat(str(row["first_received_at"]))
        last_received = (
            datetime.fromisoformat(str(summary["last_received_at"]))
            if summary["last_received_at"] else first_received
        )
        first_sequence = int(row["first_store_sequence"])
        last_sequence = int(summary["last_store_sequence"] or first_sequence)
        self._store.update_raw_segment_progress(
            segment_id=str(row["segment_id"]),
            last_store_sequence=last_sequence,
            last_received_at=last_received,
            event_count=int(summary["event_count"]),
            file_size_bytes=int(summary["file_size_bytes"]),
        )
        return _OpenSegment(
            segment_id=str(row["segment_id"]),
            writer=writer,
            first_store_sequence=first_sequence,
            last_store_sequence=last_sequence,
            first_received_at=first_received,
            last_received_at=last_received,
        )

    async def _existing_or_next_sequence(
        self,
        segment: _OpenSegment,
        capture: PendingRawCapture,
    ) -> int:
        existing = segment.writer.find_capture(capture.capture_id)
        if existing is not None:
            record = existing["record"]
            if record.get("payload_sha256") != capture.payload_sha256:
                raise ValueError("CAPTURE_ID_PAYLOAD_CONFLICT")
            sequence = record.get("store_sequence")
            if isinstance(sequence, bool) or not isinstance(sequence, int):
                raise ValueError("EXISTING_CAPTURE_STORE_SEQUENCE_INVALID")
            return sequence
        return await self._allocator.next_sequence()

    def close_all(self) -> None:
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
            last_store_sequence=int(summary["last_store_sequence"] or segment.last_store_sequence),
            last_received_at=(
                datetime.fromisoformat(summary["last_received_at"])
                if summary["last_received_at"] else segment.last_received_at
            ),
            event_count=int(summary["event_count"]),
            file_size_bytes=int(summary["file_size_bytes"]),
            segment_sha256=str(summary["segment_sha256"]),
            status="CLOSED",
        )
        # Retain the handle unless Catalog close completed successfully.
        self._open.pop(key, None)
