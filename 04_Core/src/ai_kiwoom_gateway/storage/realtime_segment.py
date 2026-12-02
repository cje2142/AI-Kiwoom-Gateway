"""Append-only NDJSON segment persistence with capture-idempotent append."""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from ai_kiwoom_gateway.capture.hashing import sha256_bytes
from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.errors import StorageError


REALTIME_SEGMENT_ENDPOINTS = {
    "0B",
    "0D",
    "openapi_plus.futures.trades",
    "openapi_plus.futures.orderbook",
}


@dataclass(frozen=True)
class SegmentAppendResult:
    file_path: str
    line_number: int
    store_sequence: int
    event_sha256: str
    file_size_bytes: int
    already_present: bool = False


class RealtimeNdjsonSegmentWriter:
    def __init__(
        self,
        *,
        root: str | Path,
        source_endpoint: str,
        trading_date: str,
        symbol: str,
        segment_id: str | None = None,
    ) -> None:
        if source_endpoint not in REALTIME_SEGMENT_ENDPOINTS:
            raise ValueError("unsupported realtime source_endpoint")
        if len(trading_date) != 8 or not trading_date.isdigit():
            raise ValueError("trading_date must be YYYYMMDD")
        if not symbol:
            raise ValueError("symbol is required")

        filename = f"{symbol}_{segment_id}.ndjson" if segment_id else f"{symbol}.ndjson"
        self._path = Path(root) / source_endpoint / trading_date / filename
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._line_number = self._existing_line_count()

    @property
    def path(self) -> Path:
        return self._path

    @property
    def event_count(self) -> int:
        return self._line_number

    def find_capture(self, capture_id: str) -> dict[str, Any] | None:
        """Find one capture in this segment and reject malformed existing lines."""
        if not self._path.exists():
            return None
        try:
            with self._path.open("rb") as handle:
                for line_number, raw_line in enumerate(handle, start=1):
                    if not raw_line.strip():
                        continue
                    record = json.loads(raw_line.decode("utf-8"))
                    if not isinstance(record, dict):
                        raise StorageError("realtime segment contains a non-object record")
                    if record.get("capture_id") == capture_id:
                        return {"record": record, "line_number": line_number}
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise StorageError("failed to inspect realtime NDJSON segment") from exc
        return None

    def append(
        self,
        capture: PendingRawCapture,
        *,
        store_sequence: int,
    ) -> SegmentAppendResult:
        if capture.source_endpoint not in REALTIME_SEGMENT_ENDPOINTS:
            raise StorageError("unsupported realtime segment endpoint")
        if capture.capture_type != "RAW_REALTIME_EVENT":
            raise StorageError("capture is not RAW_REALTIME_EVENT")
        if capture.symbol is None:
            raise StorageError("realtime capture symbol is required")

        existing = self.find_capture(capture.capture_id)
        if existing is not None:
            record = existing["record"]
            if record.get("payload_sha256") != capture.payload_sha256:
                raise StorageError("CAPTURE_ID_PAYLOAD_CONFLICT")
            existing_sequence = record.get("store_sequence")
            if not isinstance(existing_sequence, int) or isinstance(existing_sequence, bool):
                raise StorageError("EXISTING_CAPTURE_STORE_SEQUENCE_INVALID")
            if existing_sequence != store_sequence:
                raise StorageError("CAPTURE_ID_STORE_SEQUENCE_CONFLICT")
            # A prior append may have written bytes before fsync failed.
            # Re-sync the existing file before acknowledging a retry as durable.
            try:
                with self._path.open("ab") as handle:
                    handle.flush()
                    os.fsync(handle.fileno())
            except OSError as exc:
                raise StorageError(
                    "failed to durably confirm existing realtime NDJSON capture"
                ) from exc
            file_size = self._path.stat().st_size
            self._line_number = self._existing_line_count()
            return SegmentAppendResult(
                file_path=str(self._path),
                line_number=int(existing["line_number"]),
                store_sequence=existing_sequence,
                event_sha256="",
                file_size_bytes=file_size,
                already_present=True,
            )

        record = {
            "raw_schema_version": "0.1",
            "capture_id": capture.capture_id,
            "store_sequence": store_sequence,
            "session_id": capture.session_id,
            "collector_id": capture.collector_id,
            "collector_sequence": capture.collector_sequence,
            "source": capture.source,
            "source_channel": capture.source_channel,
            "source_endpoint": capture.source_endpoint,
            "transport": capture.transport,
            "capture_type": capture.capture_type,
            "asset_class": capture.asset_class,
            "market": capture.market,
            "symbol": capture.symbol,
            "request_id": capture.request_id,
            "subscription_id": capture.subscription_id,
            "source_time_raw": capture.source_time_raw,
            "source_time": _iso(capture.source_time),
            "source_time_quality": capture.source_time_quality,
            "received_at": _iso(capture.received_at),
            "capture_completed_at": _iso(capture.capture_completed_at),
            "capture_fidelity": capture.capture_fidelity,
            "request_context": dict(capture.request_context),
            "payload_encoding": capture.payload_encoding,
            "payload_raw_utf8": capture.payload_raw.decode("utf-8"),
            "payload_sha256": capture.payload_sha256,
            "payload_size_bytes": capture.payload_size_bytes,
            "transport_status": capture.transport_status,
            "validation": dict(capture.validation),
            "metadata": dict(capture.metadata),
        }
        encoded = json.dumps(
            record, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        line = encoded + b"\n"

        try:
            with self._path.open("ab") as handle:
                handle.write(line)
                handle.flush()
                # flush() transfers Python-buffered bytes to the OS; fsync()
                # requests that the OS commit file data/metadata to storage.
                os.fsync(handle.fileno())
        except OSError as exc:
            raise StorageError("failed to durably append realtime NDJSON segment") from exc

        self._line_number += 1
        return SegmentAppendResult(
            file_path=str(self._path),
            line_number=self._line_number,
            store_sequence=store_sequence,
            event_sha256=sha256_bytes(encoded),
            file_size_bytes=self._path.stat().st_size,
        )

    def reconcile_summary(self) -> dict[str, Any]:
        """Recompute file facts from the append-only segment contents."""
        digest = hashlib.sha256()
        event_count = 0
        last_store_sequence: int | None = None
        last_received_at: str | None = None
        previous_sequence: int | None = None
        seen_capture_ids: set[str] = set()
        file_size = 0
        if self._path.exists():
            with self._path.open("rb") as handle:
                for raw_line in handle:
                    if not raw_line.endswith(b"\n"):
                        raise StorageError("REALTIME_SEGMENT_TRAILING_PARTIAL_LINE")
                    decoded = raw_line[:-1]
                    record = json.loads(decoded.decode("utf-8"))
                    if not isinstance(record, dict):
                        raise StorageError("REALTIME_SEGMENT_INVALID_RECORD")
                    sequence = record.get("store_sequence")
                    if isinstance(sequence, bool) or not isinstance(sequence, int):
                        raise StorageError("REALTIME_SEGMENT_INVALID_SEQUENCE")
                    if previous_sequence is not None and sequence <= previous_sequence:
                        raise StorageError("REALTIME_SEGMENT_SEQUENCE_NOT_INCREASING")
                    capture_id = record.get("capture_id")
                    if not isinstance(capture_id, str) or not capture_id:
                        raise StorageError("REALTIME_SEGMENT_INVALID_CAPTURE_ID")
                    if capture_id in seen_capture_ids:
                        raise StorageError("REALTIME_SEGMENT_DUPLICATE_CAPTURE_ID")
                    payload_text = record.get("payload_raw_utf8")
                    payload_hash = record.get("payload_sha256")
                    if not isinstance(payload_text, str) or not isinstance(payload_hash, str):
                        raise StorageError("REALTIME_SEGMENT_INVALID_PAYLOAD")
                    if hashlib.sha256(payload_text.encode("utf-8")).hexdigest() != payload_hash:
                        raise StorageError("REALTIME_SEGMENT_PAYLOAD_HASH_MISMATCH")
                    event_count += 1
                    previous_sequence = sequence
                    seen_capture_ids.add(capture_id)
                    last_store_sequence = sequence
                    last_received_at = record.get("received_at")
                    digest.update(raw_line)
                    file_size += len(raw_line)
        self._line_number = event_count
        return {
            "file_path": str(self._path),
            "event_count": event_count,
            "last_store_sequence": last_store_sequence,
            "last_received_at": last_received_at,
            "file_size_bytes": file_size,
            "segment_sha256": digest.hexdigest(),
        }

    def close_summary(self) -> dict[str, Any]:
        return self.reconcile_summary()

    def _existing_line_count(self) -> int:
        if not self._path.exists():
            return 0
        with self._path.open("rb") as handle:
            return sum(1 for _ in handle)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None
