"""Bounded polling owner for the localhost OpenAPI+ Futures Collector.

This runner owns only the polling task and its stop signal. It never starts or
stops the Windows Adapter process. The Adapter Client remains owned by the
provider composition and is closed by the supplied StorageRunnerBinding close
callback after this task has stopped.
"""
from __future__ import annotations

import asyncio
import math
from collections.abc import Callable
from dataclasses import dataclass

from ai_kiwoom_gateway.errors import StorageError
from ai_kiwoom_gateway.collectors.openapi_futures import (
    OpenApiFuturesCollector,
    OpenApiPollResult,
)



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
        failure_reporter: Callable[[dict[str, object]], None] | None = None,
    ) -> None:
        self._collector = collector
        self._config = config
        self._stop = asyncio.Event()
        self._state = "NEW"
        self._last_result: OpenApiPollResult | None = None
        self._failure_reason: str | None = None
        self._failure_reporter = failure_reporter

    @property
    def state(self) -> str:
        return self._state

    async def wait_ready(self) -> None:
        """Wait until the runner has completed its synchronous startup checks."""
        while self._state in {"NEW", "STARTING"}:
            await asyncio.sleep(0)
        if self._state != "RUNNING":
            raise StorageError(
                f"OpenAPI Futures Polling Runner failed before readiness: {self._state}"
            )
        await asyncio.sleep(0)
        if self._state != "RUNNING":
            raise StorageError(
                f"OpenAPI Futures Polling Runner exited during readiness: {self._state}"
            )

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
            if not self._collector.source_identity:
                raise StorageError("OpenAPI Futures source identity was not injected by Storage Runtime")
            if self._collector.after_sequence != self._collector.last_persisted_sequence:
                raise StorageError("OpenAPI Futures resolved cursor is inconsistent before polling")

            self._state = "RUNNING"
            while not self._stop.is_set():
                poll_task = asyncio.create_task(
                    self._collector.poll_once(limit=self._config.batch_limit)
                )
                stop_task = asyncio.create_task(self._stop.wait())
                done, _ = await asyncio.wait(
                    (poll_task, stop_task),
                    return_when=asyncio.FIRST_COMPLETED,
                )
                if stop_task in done and self._stop.is_set():
                    poll_task.cancel()
                    await asyncio.gather(poll_task, return_exceptions=True)
                    self._state = "CLOSED"
                    return
                stop_task.cancel()
                await asyncio.gather(stop_task, return_exceptions=True)
                result = poll_task.result()
                self._last_result = result

                if result.continuity_status != "CONTIGUOUS" or result.overflow_detected:
                    raise StorageError("OpenAPI Futures Adapter buffer continuity is RESET_REQUIRED")
                if result.persisted_count != result.event_count and result.event_count > 0:
                    raise StorageError("OpenAPI Futures batch was not fully persisted")

                # Cursor advancement is part of each Writer Raw transaction.
                # Runner intentionally performs no post-ACK checkpoint write.

                # A full batch means the Adapter may still have retained events.
                # Poll again immediately; partial/empty batches keep the configured
                # pacing while preserving the stop event's interruptible wait.
                if result.event_count >= self._config.batch_limit:
                    continue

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
            if self._failure_reporter is not None:
                result = self._last_result
                try:
                    self._failure_reporter(
                        {
                            "runner_state": self._state,
                            "failure_type": self._failure_reason,
                            "failure_message": str(exc).replace("\r", " ").replace("\n", " ")[:1024],
                            "last_event_count": result.event_count if result else None,
                            "last_persisted_count": result.persisted_count if result else None,
                            "last_sequence": result.latest_sequence if result else None,
                            "last_continuity_status": result.continuity_status if result else None,
                            "last_overflow_detected": result.overflow_detected if result else None,
                        }
                    )
                except Exception:
                    pass
            raise

    async def close(self) -> None:
        self._stop.set()
        if self._state == "NEW":
            self._state = "CLOSED"
