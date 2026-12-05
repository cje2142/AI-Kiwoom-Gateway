"""Storage result models."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SourceCursorMetadata:
    source_identity: str
    expected_previous_sequence: int
    adapter_sequence: int


@dataclass(frozen=True)
class StorageAck:
    status: str
    capture_id: str
    store_sequence: int | None
    storage_location: str | None
    error_code: str | None = None
