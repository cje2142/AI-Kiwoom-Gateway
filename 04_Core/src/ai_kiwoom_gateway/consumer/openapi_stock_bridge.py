"""Read-only stock realtime bridge from the shared Windows Adapter into ConsumerRuntime."""

from __future__ import annotations

import asyncio
import json
import uuid
from collections import deque
from datetime import datetime, timezone
from typing import Any, Callable, Mapping
from urllib.parse import urlencode
from urllib.request import urlopen

from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime
from ai_kiwoom_gateway.normalizer.realtime_0b import normalize_0b_record
from ai_kiwoom_gateway.normalizer.realtime_0d import normalize_0d_record
from ai_kiwoom_gateway.quality.realtime_0b import evaluate_0b_candidate
from ai_kiwoom_gateway.quality.realtime_0d import evaluate_0d_candidate


def normalize_stock_adapter_event(
    event: Mapping[str, Any],
    *,
    continuity_status: str = "CONTIGUOUS",
    normalized_at: datetime | None = None,
) -> dict[str, Any]:
    """Convert one raw Adapter stock event into a quality-enriched canonical event."""
    real_type = str(event.get("RealType", ""))
    event_type = str(event.get("EventType", ""))
    source_endpoint = {
        "STOCK_TRADE_RAW": "0B",
        "STOCK_ORDERBOOK_RAW": "0D",
    }.get(event_type)
    expected_real_type = {
        "0B": "주식체결",
        "0D": "주식호가잔량",
    }
    if source_endpoint is None or real_type != expected_real_type[source_endpoint]:
        raise ValueError("unsupported stock Adapter event type")

    symbol = str(event.get("Symbol", "")).strip()
    sequence = int(event["AdapterSequence"])
    received_at = str(event["ReceivedAt"])
    fields = event.get("Fields")
    if not symbol or not isinstance(fields, Mapping):
        raise ValueError("stock Adapter event is missing symbol or FID fields")

    native_entry = {
        "type": source_endpoint,
        "name": real_type,
        "item": symbol,
        "values": {str(key): str(value) for key, value in fields.items()},
    }
    record = {
        "raw_schema_version": "0.1",
        "capture_id": f"adapter-stock-{source_endpoint}-{sequence}",
        "collector_id": "consumer-openapi-stock-bridge",
        "collector_sequence": sequence,
        "store_sequence": sequence,
        "source_endpoint": source_endpoint,
        "received_at": received_at,
        "payload_raw_utf8": json.dumps(
            native_entry,
            ensure_ascii=False,
            separators=(",", ":"),
        ),
    }

    # Candidate lineage keeps the raw source endpoint but reflects the actual
    # path this bridge knows: Kiwoom OCX callback -> local Adapter HTTP queue.
    # Do not silently rewrite frozen canonical v0.1 source identifiers.
    clock = normalized_at or datetime.now(timezone.utc)
    if source_endpoint == "0B":
        candidate = normalize_0b_record(record, normalized_at=clock)
        quality = evaluate_0b_candidate(
            candidate,
            source_verification="PENDING_DIRECT_RUNTIME",
            continuity_status=continuity_status,
        )
    else:
        candidate = normalize_0d_record(record, normalized_at=clock)
        quality = evaluate_0d_candidate(
            candidate,
            source_verification="PENDING_DIRECT_RUNTIME",
            continuity_status=continuity_status,
        )

    final_event = dict(candidate)
    final_event["data_quality"] = quality.data_quality
    final_event["quality_report"] = quality.quality_report
    return final_event


def _fetch_json(url: str, timeout_sec: float) -> dict[str, Any]:
    with urlopen(url, timeout=timeout_sec) as response:
        return json.loads(response.read().decode("utf-8"))


class OpenApiStockConsumerBridge:
    """Poll the Adapter's independent stock cursor; never opens a Kiwoom session."""

    _TRANSITION_HISTORY_LIMIT = 64

    def __init__(
        self,
        runtime: ConsumerRuntime,
        *,
        adapter_base_url: str = "http://127.0.0.1:18765",
        poll_interval_sec: float = 0.20,
        fetch_timeout_sec: float = 2.0,
        fetch_json: Callable[[str, float], dict[str, Any]] = _fetch_json,
        replay_retained_events: bool = False,
    ) -> None:
        self.runtime = runtime
        self.adapter_base_url = adapter_base_url.rstrip("/")
        self.poll_interval_sec = poll_interval_sec
        self.fetch_timeout_sec = fetch_timeout_sec
        self.fetch_json = fetch_json
        self.replay_retained_events = replay_retained_events
        self.cursor = 0
        self.running = False
        self.ingested = 0
        self.rejected = 0
        self.errors = 0
        self.malformed = 0
        self.last_error: str | None = None
        self.continuity_status = "UNKNOWN"
        self.last_overflow_detected = False
        self.sequence_gap_detected = False
        self.blocked_event = False
        self.blocked_sequence: int | None = None
        self.last_oldest_sequence: int | None = None
        self.last_latest_sequence: int | None = None
        self.last_poll_at: str | None = None

        # Process-local provenance only. This UUID identifies this Bridge
        # instance, not the OS process, and is never a PID or source attestation.
        self.process_instance_id = str(uuid.uuid4())
        self._transition_index = 0
        self._transition_history: deque[dict[str, Any]] = deque(
            maxlen=self._TRANSITION_HISTORY_LIMIT
        )
        self._transition_history_dropped = 0
        self._first_reset_required: dict[str, Any] | None = None
        self._blocked_incidents: deque[dict[str, Any]] = deque(maxlen=16)

    def _record_transition(
        self,
        new_status: str,
        reason: str,
        *,
        observed_sequence: int | None = None,
        cursor_before: int | None = None,
    ) -> None:
        previous = self.continuity_status
        if previous == new_status:
            return
        self._transition_index += 1
        record = {
            "transition_index": self._transition_index,
            "observed_at_utc": datetime.now(timezone.utc).isoformat(),
            "previous_status": previous,
            "new_status": new_status,
            "reason": reason,
            "cursor_before": self.cursor if cursor_before is None else cursor_before,
            "observed_adapter_sequence": observed_sequence,
            "oldest_sequence": self.last_oldest_sequence,
            "latest_sequence": self.last_latest_sequence,
            "overflow_detected": self.last_overflow_detected,
        }
        if len(self._transition_history) == self._TRANSITION_HISTORY_LIMIT:
            self._transition_history_dropped += 1
        self._transition_history.append(record)
        self.continuity_status = new_status
        if (
            new_status == "RESET_REQUIRED"
            and self._first_reset_required is None
        ):
            self._first_reset_required = dict(record)

    def _record_blocked_incident(
        self,
        reason: str,
        *,
        observed_sequence: int | None,
        error_class: str,
    ) -> None:
        self._blocked_incidents.append(
            {
                "observed_at_utc": datetime.now(timezone.utc).isoformat(),
                "reason": reason,
                "cursor": self.cursor,
                "observed_adapter_sequence": observed_sequence,
                "error_class": error_class,
            }
        )

    def initialize_cursor(self) -> Any:
        """Initialize the cursor from Adapter metadata (active lifecycle method)."""
        return self._initialize_cursor_impl()

    async def _initialize_cursor_impl(self) -> None:
        # Preserve the cursor that existed before Adapter metadata updates it.
        cursor_before = self.cursor
        try:
            payload = await asyncio.to_thread(
                self.fetch_json,
                f"{self.adapter_base_url}/stocks/realtime/events?after_sequence=0&limit=1",
                self.fetch_timeout_sec,
            )
        except Exception as exc:
            self.errors += 1
            self.last_error = f"cursor_initialization:{type(exc).__name__}"
            raise
        oldest = payload.get("oldest_sequence")
        latest = payload.get("latest_sequence")
        self.last_oldest_sequence = int(oldest) if oldest is not None else None
        self.last_latest_sequence = int(latest) if latest is not None else None
        self.last_overflow_detected = bool(payload.get("overflow_detected", False))
        if self.replay_retained_events:
            self.cursor = max(0, (self.last_oldest_sequence or 1) - 1)
        else:
            self.cursor = self.last_latest_sequence or 0
        # RESET_REQUIRED is sticky for this Bridge instance. Refreshing Adapter
        # metadata may advance the operational cursor, but a non-overflow
        # initialization is not evidence that the earlier sequence loss was
        # repaired. Recovery requires a separate explicit reset policy.
        if self.continuity_status != "RESET_REQUIRED":
            self._record_transition(
                "RESET_REQUIRED" if self.last_overflow_detected else "CONTIGUOUS",
                "INITIALIZATION_OVERFLOW" if self.last_overflow_detected else "INITIALIZED_CONTIGUOUS",
                cursor_before=cursor_before,
            )
        self.last_error = None

    def diagnostics(self) -> dict[str, Any]:
        history = [dict(item) for item in self._transition_history]
        incidents = [dict(item) for item in self._blocked_incidents]
        first_reset = (
            dict(self._first_reset_required)
            if self._first_reset_required is not None
            else None
        )
        oldest_index = history[0]["transition_index"] if history else None
        newest_index = history[-1]["transition_index"] if history else None
        return {
            "ingress": "WINDOWS_ADAPTER_LOCAL_HTTP",
            "upstream": "KIWOOM_OPENAPI_PLUS_OCX",
            "cursor": self.cursor,
            "ingested": self.ingested,
            "rejected": self.rejected,
            "errors": self.errors,
            "malformed": self.malformed,
            "continuity_status": self.continuity_status,
            "overflow_detected": self.last_overflow_detected,
            "sequence_gap_detected": self.sequence_gap_detected,
            "blocked_event": self.blocked_event,
            "blocked_sequence": self.blocked_sequence,
            "oldest_sequence": self.last_oldest_sequence,
            "latest_sequence": self.last_latest_sequence,
            "last_error": self.last_error,
            "last_poll_at": self.last_poll_at,
            "replay_retained_events": self.replay_retained_events,
            "source_verification": "PENDING_DIRECT_RUNTIME",
            "read_only": True,
            "execution_enabled": False,
            "provenance": {
                "scope": "IN_MEMORY_BRIDGE_INSTANCE",
                "process_instance_id": self.process_instance_id,
                "transition_count": self._transition_index,
                "transition_history_limit": self._TRANSITION_HISTORY_LIMIT,
                "transition_history_dropped": self._transition_history_dropped,
                "transition_history_truncated": self._transition_history_dropped > 0,
                "oldest_transition_index": oldest_index,
                "newest_transition_index": newest_index,
                "first_reset_required": first_reset,
                "transitions": history,
                "blocked_incident_limit": 16,
                "blocked_incidents": incidents,
                "durable": False,
                "read_only": True,
            },
        }

    def retry_blocked_event(self) -> int | None:
        """Explicitly release a failed event for operator-directed retry."""
        sequence = self.blocked_sequence
        self.blocked_event = False
        self.blocked_sequence = None
        return sequence

    async def poll_once(self) -> int:
        try:
            return await self._poll_once()
        except Exception as exc:
            self.errors += 1
            self.last_error = f"poll:{type(exc).__name__}"
            raise

    async def _poll_once(self) -> int:
        params = urlencode({"after_sequence": self.cursor, "limit": 1000})
        payload = await asyncio.to_thread(
            self.fetch_json,
            f"{self.adapter_base_url}/stocks/realtime/events?{params}",
            self.fetch_timeout_sec,
        )
        self.last_poll_at = datetime.now(timezone.utc).isoformat()
        oldest = payload.get("oldest_sequence")
        latest = payload.get("latest_sequence")
        self.last_oldest_sequence = int(oldest) if oldest is not None else None
        self.last_latest_sequence = int(latest) if latest is not None else None

        overflow = bool(payload.get("overflow_detected", False))
        self.last_overflow_detected = overflow
        if overflow:
            self._record_transition("RESET_REQUIRED", "POLL_OVERFLOW")
        elif self.continuity_status == "UNKNOWN":
            self._record_transition("CONTIGUOUS", "INITIALIZED_CONTIGUOUS")

        events = payload.get("events", [])
        if not isinstance(events, list):
            self._record_blocked_incident(
                "BLOCKED_EVENT_SHAPE",
                observed_sequence=None,
                error_class="ValueError",
            )
            raise ValueError("Adapter stock events payload is invalid")

        if overflow and not events:
            self._record_transition("RESET_REQUIRED", "POLL_OVERFLOW")
            if not self.blocked_event:
                self.last_error = None
            return 0

        if self.blocked_event:
            return 0
        self.last_error = None

        accepted = 0
        for event in events:
            if not isinstance(event, Mapping):
                self.malformed += 1
                self.errors += 1
                self.last_error = "event_shape:non_mapping"
                self.blocked_event = True
                self.blocked_sequence = None
                self._record_blocked_incident(
                    "BLOCKED_EVENT_SHAPE",
                    observed_sequence=None,
                    error_class="TypeError",
                )
                break
            sequence: int | None = None
            try:
                sequence = int(event["AdapterSequence"])
                if sequence <= self.cursor:
                    self.rejected += 1
                    continue
                if sequence > self.cursor + 1:
                    self.sequence_gap_detected = True
                    self._record_transition(
                        "RESET_REQUIRED",
                        "SEQUENCE_GAP",
                        observed_sequence=sequence,
                    )
                final_event = normalize_stock_adapter_event(
                    event,
                    continuity_status=self.continuity_status,
                )
            except Exception as exc:
                self.malformed += 1
                self.errors += 1
                self.last_error = f"event_normalization:{type(exc).__name__}"
                self.blocked_event = True
                self.blocked_sequence = sequence
                self._record_blocked_incident(
                    "BLOCKED_NORMALIZATION",
                    observed_sequence=sequence,
                    error_class=type(exc).__name__,
                )
                break

            try:
                ok = await self.runtime.ingest_event(final_event)
            except Exception as exc:
                self.errors += 1
                self.last_error = f"runtime_ingest:{type(exc).__name__}"
                self.blocked_event = True
                self.blocked_sequence = sequence
                self._record_blocked_incident(
                    "BLOCKED_RUNTIME_INGEST",
                    observed_sequence=sequence,
                    error_class=type(exc).__name__,
                )
                break

            if ok:
                accepted += 1
                self.ingested += 1
            else:
                self.rejected += 1
            self.cursor = sequence
        if events and self.continuity_status == "RESET_REQUIRED":
            self._record_transition("RESET_REQUIRED", "POLL_OVERFLOW")
        return accepted

    async def run(self) -> None:
        self.running = True
        initialized = False
        try:
            while self.running:
                if not initialized:
                    try:
                        await self._initialize_cursor_impl()
                        initialized = True
                    except Exception:
                        await asyncio.sleep(max(self.poll_interval_sec, 1.0))
                        continue
                try:
                    await self.poll_once()
                except Exception:
                    pass
                await asyncio.sleep(self.poll_interval_sec)
        finally:
            self.running = False

    def stop(self) -> None:
        self.running = False
