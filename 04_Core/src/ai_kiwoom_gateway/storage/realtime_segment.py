"""Append-only NDJSON segment persistence for realtime Raw captures."""

from __future__ import annotations

import hashlib
import json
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

        filename = (
            f"{symbol}_{segment_id}.ndjson"
            if segment_id
            else f"{symbol}.ndjson"
        )
        self._path = (
            Path(root)
            / source_endpoint
            / trading_date
            / filename
        )
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._line_number = self._existing_line_count()
        self._failed = False

    @property
    def path(self) -> Path:
        return self._path

    @property
    def event_count(self) -> int:
        return self._line_number

    def append(
        self,
        capture: PendingRawCapture,
        *,
        store_sequence: int,
    ) -> SegmentAppendResult:
        if self._failed:
            raise StorageError("realtime segment writer is failed; append is disabled")
        if capture.source_endpoint not in REALTIME_SEGMENT_ENDPOINTS:
            raise StorageError("unsupported realtime segment endpoint")
        if capture.capture_type != "RAW_REALTIME_EVENT":
            raise StorageError("capture is not RAW_REALTIME_EVENT")
        if capture.symbol is None:
            raise StorageError("realtime capture symbol is required")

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
            record,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        line = encoded + b"\n"

        try:
            with self._path.open("ab") as handle:
                handle.write(line)
                handle.flush()
        except OSError as exc:
            self._failed = True
            raise StorageError("failed to append realtime NDJSON segment; writer quarantined") from exc

        self._line_number += 1
        return SegmentAppendResult(
            file_path=str(self._path),
            line_number=self._line_number,
            store_sequence=store_sequence,
            event_sha256=sha256_bytes(encoded),
            file_size_bytes=self._path.stat().st_size,
        )

    def close_summary(self) -> dict[str, Any]:
        payload = self._path.read_bytes() if self._path.exists() else b""
        return {
            "file_path": str(self._path),
            "event_count": self._line_number,
            "file_size_bytes": len(payload),
            "segment_sha256": hashlib.sha256(payload).hexdigest(),
        }

    def _existing_line_count(self) -> int:
        if not self._path.exists():
            return 0
        with self._path.open("rb") as handle:
            return sum(1 for _ in handle)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None
