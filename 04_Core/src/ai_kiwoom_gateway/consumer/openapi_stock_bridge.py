"""Read-only stock realtime bridge with optional fail-closed Raw persistence."""

from __future__ import annotations

import asyncio
import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Callable, Mapping
from urllib.parse import urlencode
from urllib.request import urlopen

from ai_kiwoom_gateway.capture.adapter_realtime_raw_builder import (
    AdapterRealtimeRawCaptureBuilder,
)
from ai_kiwoom_gateway.capture.models import PendingRawCapture
from ai_kiwoom_gateway.collectors.realtime.endpoint_registry import get_realtime_endpoint
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime
from ai_kiwoom_gateway.ingress.realtime_source_contract_v02 import (
    IngressContractError,
    build_realtime_ingress_identity,
    verify_legacy_candidate_projection,
)
from ai_kiwoom_gateway.normalizer.realtime_0b import normalize_0b_record
from ai_kiwoom_gateway.normalizer.realtime_0d import normalize_0d_record
from ai_kiwoom_gateway.quality.realtime_0b import evaluate_0b_candidate
from ai_kiwoom_gateway.quality.realtime_0d import evaluate_0d_candidate
from ai_kiwoom_gateway.storage.models import StorageAck


def normalize_stock_adapter_event(
    event: Mapping[str, Any],
    *,
    continuity_status: str = "CONTIGUOUS",
    normalized_at: datetime | None = None,
) -> dict[str, Any]:
    """Convert one raw Adapter event using frozen v0.1 semantics plus v0.2 provenance."""
    identity = build_realtime_ingress_identity(event)
    source_endpoint = identity.source_endpoint
    symbol = identity.symbol
    sequence = identity.adapter_sequence
    received_at = identity.received_at
    fields = event["Fields"]

    native_entry = {
        "type": source_endpoint,
        "name": identity.real_type,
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
        "payload_raw_utf8": json.dumps(native_entry, ensure_ascii=False, separators=(",", ":")),
    }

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
    return verify_legacy_candidate_projection(identity, final_event)


def _fetch_json(url: str, timeout_sec: float) -> dict[str, Any]:
    with urlopen(url, timeout=timeout_sec) as response:
        return json.loads(response.read().decode("utf-8"))


class OpenApiStockConsumerBridge:
    """Poll Adapter events; never owns Kiwoom login or subscription lifecycle."""

    def __init__(
        self,
        runtime: ConsumerRuntime,
        *,
        adapter_base_url: str = "http://127.0.0.1:18765",
        poll_interval_sec: float = 0.20,
        fetch_timeout_sec: float = 2.0,
        fetch_json: Callable[[str, float], dict[str, Any]] = _fetch_json,
        replay_retained_events: bool = False,
        raw_submitter: Callable[[PendingRawCapture], Any] | None = None,
        raw_capture_builder: AdapterRealtimeRawCaptureBuilder | None = None,
        raw_session_id: str | None = None,
        raw_collector_id: str = "consumer-openapi-stock-bridge",
        require_raw_persistence: bool = False,
    ) -> None:
        if require_raw_persistence and raw_submitter is None:
            raise ValueError("Raw persistence is required but no Raw submitter was configured")
        self.runtime = runtime
        self.adapter_base_url = adapter_base_url.rstrip("/")
        self.poll_interval_sec = poll_interval_sec
        self.fetch_timeout_sec = fetch_timeout_sec
        self.fetch_json = fetch_json
        self.replay_retained_events = replay_retained_events
        self.raw_submitter = raw_submitter
        self.raw_capture_builder = raw_capture_builder or AdapterRealtimeRawCaptureBuilder()
        self.raw_session_id = raw_session_id
        self.raw_collector_id = raw_collector_id
        self.require_raw_persistence = require_raw_persistence
        self._collector_sequence = 0
        # Same-process retry cache only; deliberately not restart-durable.
        self._pending_raw: dict[int, tuple[str, PendingRawCapture]] = {}
        self._max_pending_raw = 4096
        self.cursor = 0
        self.running = False
        self.ingested = 0
        self.rejected = 0
        self.errors = 0
        self.malformed = 0
        self.raw_persisted = 0
        self.raw_failed = 0
        self.last_raw_ack: dict[str, Any] | None = None
        self.last_error: str | None = None
        self.continuity_status = "UNKNOWN"
        self.last_overflow_detected = False
        self.sequence_gap_detected = False
        self.blocked_event = False
        self.blocked_sequence: int | None = None
        self.last_oldest_sequence: int | None = None
        self.last_latest_sequence: int | None = None
        self.last_poll_at: str | None = None

    async def initialize_cursor(self) -> None:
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
        self.continuity_status = "RESET_REQUIRED" if self.last_overflow_detected else "CONTIGUOUS"
        self.last_error = None

    def diagnostics(self) -> dict[str, Any]:
        return {
            "ingress": "WINDOWS_ADAPTER_LOCAL_HTTP",
            "upstream": "KIWOOM_OPENAPI_PLUS_OCX",
            "cursor": self.cursor,
            "ingested": self.ingested,
            "rejected": self.rejected,
            "errors": self.errors,
            "malformed": self.malformed,
            "raw_persistence_configured": self.raw_submitter is not None,
            "raw_persisted": self.raw_persisted,
            "raw_failed": self.raw_failed,
            "pending_raw_count": len(self._pending_raw),
            "pending_raw_scope": "IN_PROCESS_ONLY",
            "last_raw_ack": self.last_raw_ack,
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
        }

    def retry_blocked_event(self) -> int | None:
        sequence = self.blocked_sequence
        self.blocked_event = False
        self.blocked_sequence = None
        return sequence

    async def _persist_raw(self, event: Mapping[str, Any], identity: Any) -> StorageAck | None:
        if self.raw_submitter is None:
            if self.require_raw_persistence:
                raise RuntimeError("RAW_STORAGE_NOT_CONFIGURED")
            return None
        if not self.raw_session_id:
            raise RuntimeError("RAW_SESSION_ID_NOT_CONFIGURED")
        sequence = identity.adapter_sequence
        canonical_event = {
            "event_type": identity.event_type,
            "source_endpoint": identity.source_endpoint,
            "symbol": identity.symbol,
            "received_at": identity.received_at,
            "fields": {str(key): str(value) for key, value in event["Fields"].items()},
        }
        event_fingerprint = hashlib.sha256(
            json.dumps(
                canonical_event,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        pending = self._pending_raw.get(sequence)
        if pending is not None:
            previous_fingerprint, capture = pending
            if previous_fingerprint != event_fingerprint:
                raise RuntimeError("PENDING_ADAPTER_SEQUENCE_EVENT_CONFLICT")
        else:
            if len(self._pending_raw) >= self._max_pending_raw:
                raise RuntimeError("PENDING_RAW_CAPTURE_CAPACITY_EXCEEDED")
            self._collector_sequence += 1
            capture = self.raw_capture_builder.build_capture(
                event,
                identity=identity,
                session_id=self.raw_session_id,
                collector_id=self.raw_collector_id,
                collector_sequence=self._collector_sequence,
            )
            self._pending_raw[sequence] = (event_fingerprint, capture)
        ack = await self.raw_submitter(capture)
        if not isinstance(ack, StorageAck):
            raise RuntimeError("RAW_STORAGE_ACK_INVALID")
        self.last_raw_ack = {
            "status": ack.status,
            "capture_id": ack.capture_id,
            "store_sequence": ack.store_sequence,
            "storage_location": ack.storage_location,
            "error_code": ack.error_code,
        }
        if ack.status != "PERSISTED" or not ack.storage_location or ack.store_sequence is None:
            self.raw_failed += 1
            raise RuntimeError(ack.error_code or "RAW_PERSISTENCE_NOT_CONFIRMED")
        self.raw_persisted += 1
        self._pending_raw.pop(sequence, None)
        return ack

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
            self.continuity_status = "RESET_REQUIRED"
        elif self.continuity_status == "UNKNOWN":
            self.continuity_status = "CONTIGUOUS"

        events = payload.get("events", [])
        if not isinstance(events, list):
            raise ValueError("Adapter stock events payload is invalid")
        if overflow and not events:
            self.continuity_status = "RESET_REQUIRED"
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
                break
            # Preserve the offending Adapter sequence for diagnostics even when
            # the rest of the ingress envelope is malformed. Do not trust bool,
            # strings, zero, or negative values as an event sequence.
            raw_sequence = event.get("AdapterSequence")
            sequence: int | None = (
                raw_sequence
                if isinstance(raw_sequence, int)
                and not isinstance(raw_sequence, bool)
                and raw_sequence > 0
                else None
            )
            identity = None
            try:
                identity = build_realtime_ingress_identity(event)
                sequence = identity.adapter_sequence
                if sequence <= self.cursor:
                    self.rejected += 1
                    continue
                if sequence > self.cursor + 1:
                    self.sequence_gap_detected = True
                    self.continuity_status = "RESET_REQUIRED"
            except IngressContractError as exc:
                # FID-content defects belong to the source normalizer's error
                # classification. The provenance envelope still must be valid.
                message = str(exc)
                if message == "required source clock FID is missing":
                    # The ingress contract rejects a missing source clock before
                    # normalizer execution. Run the legacy endpoint normalizer
                    # directly so source-payload defects retain their established
                    # RealtimeNormalizationError classification.
                    try:
                        endpoint = "0B" if event.get("EventType") == "STOCK_TRADE_RAW" else "0D"
                        real_type = "TRADE_PRINT" if endpoint == "0B" else "ORDERBOOK_SNAPSHOT"
                        native_entry = {
                            "type": endpoint,
                            "name": event.get("RealType"),
                            "item": event.get("Symbol"),
                            "values": {
                                str(key): str(value)
                                for key, value in event.get("Fields", {}).items()
                            },
                        }
                        legacy_record = {
                            "source_endpoint": endpoint,
                            "received_at": event.get("ReceivedAt"),
                            "payload_raw_utf8": json.dumps(
                                native_entry, ensure_ascii=False, separators=(",", ":")
                            ),
                            "capture_id": f"validation-{endpoint}-{sequence}",
                            "collector_id": "consumer-openapi-stock-bridge",
                            "collector_sequence": sequence or 1,
                            "store_sequence": sequence or 1,
                        }
                        if endpoint == "0B":
                            normalize_0b_record(legacy_record)
                        else:
                            normalize_0d_record(legacy_record)
                    except Exception as normalization_exc:
                        self.malformed += 1
                        self.errors += 1
                        self.last_error = f"event_normalization:{type(normalization_exc).__name__}"
                        self.blocked_event = True
                        self.blocked_sequence = sequence
                        break
                    else:
                        self.malformed += 1
                        self.errors += 1
                        self.last_error = f"event_ingress_identity:{type(exc).__name__}"
                        self.blocked_event = True
                        self.blocked_sequence = sequence
                        break
                self.malformed += 1
                self.errors += 1
                self.last_error = f"event_ingress_identity:{type(exc).__name__}"
                self.blocked_event = True
                self.blocked_sequence = sequence
                break
            except Exception as exc:
                self.malformed += 1
                self.errors += 1
                self.last_error = f"event_ingress_identity:{type(exc).__name__}"
                self.blocked_event = True
                self.blocked_sequence = sequence
                break

            # Normalize successfully before optional Raw persistence so malformed
            # source payloads never reach the Raw writer.
            try:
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
                break

            try:
                raw_ack = await self._persist_raw(event, identity)
            except Exception as exc:
                self.errors += 1
                self.last_error = f"raw_persist:{type(exc).__name__}"
                self.blocked_event = True
                self.blocked_sequence = sequence
                # Do not advance cursor or send the event to ConsumerRuntime.
                break

            try:
                ok = await self.runtime.ingest_event(final_event)
            except Exception as exc:
                self.errors += 1
                self.last_error = f"runtime_ingest:{type(exc).__name__}"
                self.blocked_event = True
                self.blocked_sequence = sequence
                break

            if ok:
                accepted += 1
                self.ingested += 1
            else:
                self.rejected += 1
            self.cursor = sequence
        if events and self.continuity_status == "RESET_REQUIRED":
            self.continuity_status = "RESET_REQUIRED"
        return accepted

    async def run(self) -> None:
        self.running = True
        initialized = False
        try:
            while self.running:
                if not initialized:
                    try:
                        await self.initialize_cursor()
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
