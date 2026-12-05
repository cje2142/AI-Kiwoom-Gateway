"""Bounded polling owner for the localhost OpenAPI+ Futures Collector.

This runner owns only the polling task and its stop signal. It never starts or
stops the Windows Adapter process. The Adapter Client remains owned by the
provider composition and is closed by the supplied StorageRunnerBinding close
callback after this task has stopped.
"""
from __future__ import annotations

import asyncio
import math
from dataclasses import dataclass
from typing import Protocol

from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.collectors.openapi_futures import (
    OpenApiFuturesCollector,
    OpenApiPollResult,
)


class CursorCheckpointStore(Protocol):
    """Durable, provider-owned Adapter cursor checkpoint contract.

    Implementations must persist the checkpoint atomically and monotonically.
    The checkpoint is advanced only after the Collector reports persisted Raw
    records. The Storage v0.1 schema does not currently provide this store.
    """

    async def load(self, *, collector_id: str, session_id: str) -> int | None: ...

    async def save(
        self, *, collector_id: str, session_id: str, sequence: int
    ) -> None: ...


@dataclass(frozen=True)
class OpenApiFuturesPollingConfig:
    interval_sec: float
    batch_limit: int = 500

    def __post_init__(self) -> None:
        if not math.isfinite(self.interval_sec) or self.interval_sec <= 0:
            raise ValueError("interval_sec must be > 0")
        if not 1 <= self.batch_limit <= 1000:
            raise ValueError("batch_limit must be between 1 and 1000")


class OpenApiFuturesPollingRunner:
    """Run bounded Adapter polling under StorageIngestionHost ownership.

    'Bounded' refers to each Adapter request (batch_limit) and finite per-cycle
    execution. The runner repeats until close() or a fail-closed continuity/
    persistence error. No hidden cursor reset or skip is performed.
    """

    def __init__(
        self,
        collector: OpenApiFuturesCollector,
        *,
        config: OpenApiFuturesPollingConfig,
        checkpoint_store: CursorCheckpointStore,
    ) -> None:
        self._collector = collector
        self._config = config
        self._checkpoint_store = checkpoint_store
        self._stop = asyncio.Event()
        self._state = "NEW"
        self._last_result: OpenApiPollResult | None = None
        self._failure_reason: str | None = None

    @property
    def state(self) -> str:
        return self._state

    @property
    def failure_reason(self) -> str | None:
        return self._failure_reason

    @property
    def last_result(self) -> OpenApiPollResult | None:
        return self._last_result

    async def run(self) -> None:
        if self._state != "NEW":
            raise StorageError(f"OpenAPI Futures Polling Runner cannot run from {self._state}")
        self._state = "STARTING"
        try:
            checkpoint = await self._checkpoint_store.load(
                collector_id=self._collector.collector_id,
                session_id=self._collector.session_id,
            )
            if checkpoint is None:
                raise StorageError("OpenAPI Futures durable cursor checkpoint is missing")
            if checkpoint != self._collector.after_sequence:
                raise StorageError("OpenAPI Futures cursor checkpoint does not match collector start sequence")

            self._state = "RUNNING"
            while not self._stop.is_set():
                result = await self._collector.poll_once(limit=self._config.batch_limit)
                self._last_result = result

                if result.continuity_status != "CONTIGUOUS" or result.overflow_detected:
                    raise StorageError("OpenAPI Futures Adapter buffer continuity is RESET_REQUIRED")
                if result.persisted_count != result.event_count and result.event_count > 0:
                    raise StorageError("OpenAPI Futures batch was not fully persisted")

                persisted_sequence = self._collector.last_persisted_sequence
                if persisted_sequence < checkpoint:
                    raise StorageError("OpenAPI Futures persisted cursor moved backwards")
                if persisted_sequence > checkpoint:
                    await self._checkpoint_store.save(
                        collector_id=self._collector.collector_id,
                        session_id=self._collector.session_id,
                        sequence=persisted_sequence,
                    )
                    checkpoint = persisted_sequence

                try:
                    await asyncio.wait_for(
                        self._stop.wait(),
                        timeout=self._config.interval_sec,
                    )
                except TimeoutError:
                    continue
            self._state = "CLOSED"
        except asyncio.CancelledError:
            self._state = "CANCELLED"
            raise
        except BaseException as exc:
            self._failure_reason = type(exc).__name__
            self._state = "FAILED"
            raise

    async def close(self) -> None:
        self._stop.set()
        if self._state == "NEW":
            self._state = "CLOSED"
