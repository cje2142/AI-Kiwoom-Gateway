"""Reserved-range allocator for gateway-global store_sequence."""

from __future__ import annotations

import asyncio
import sqlite3
from dataclasses import dataclass
from typing import Any

from ai_kiwoom_gateway.storage.db_protocol import StorageConnectionProtocol

from ai_kiwoom_gateway.errors import DatabaseOperationError, StorageError
from ai_kiwoom_gateway.observability.runtime_metrics import (
    RuntimeMetricsRecorder,
    get_process_runtime_metrics,
)


@dataclass(frozen=True)
class SequenceRange:
    start: int
    end: int


class StoreSequenceAllocator:
    def __init__(
        self,
        connection: sqlite3.Connection | StorageConnectionProtocol,
        *,
        range_size: int = 10_000,
        name: str = "store_sequence",
        metrics: RuntimeMetricsRecorder | None = None,
    ) -> None:
        if range_size <= 0:
            raise ValueError("range_size must be > 0")
        self._connection = connection
        self._range_size = range_size
        self._name = name
        self._next: int | None = None
        self._end: int | None = None
        self._lock = asyncio.Lock()
        self._metrics = metrics or get_process_runtime_metrics()

    async def next_sequence(self) -> int:
        async with self._lock:
            if self._next is None or self._end is None or self._next > self._end:
                reserved = self._reserve_range()
                self._next = reserved.start
                self._end = reserved.end

            value = self._next
            self._next += 1
            return value

    def _reserve_range(self) -> SequenceRange:
        try:
            cursor = self._connection.cursor()
            cursor.execute("BEGIN IMMEDIATE")
            row = cursor.execute(
                "SELECT next_value FROM sequence_allocator WHERE name = ?",
                (self._name,),
            ).fetchone()

            if row is None:
                start = 1
                cursor.execute(
                    "INSERT INTO sequence_allocator(name, next_value) VALUES (?, ?)",
                    (self._name, start + self._range_size),
                )
            else:
                start = int(row[0])
                cursor.execute(
                    "UPDATE sequence_allocator SET next_value = ? WHERE name = ?",
                    (start + self._range_size, self._name),
                )

            self._connection.commit()
            self._metrics.record_sqlite_write_success()
            return SequenceRange(
                start=start,
                end=start + self._range_size - 1,
            )
        except (sqlite3.Error, DatabaseOperationError) as exc:
            self._connection.rollback()
            self._metrics.record_sqlite_write_failure(type(exc).__name__)
            raise StorageError("failed to reserve store_sequence range") from exc
