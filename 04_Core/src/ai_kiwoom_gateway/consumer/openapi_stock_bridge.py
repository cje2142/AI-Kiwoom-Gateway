"""Read-only stock realtime bridge from the shared Windows Adapter into ConsumerRuntime."""

from __future__ import annotations

import asyncio
import json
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

    clock = normalized_at or datetime.now(timezone.utc)
    if source_endpoint == "0B":
        candidate = normalize_0b_record(record, normalized_at=clock)
        quality = evaluate_0b_candidate(
            candidate,
            # Keep new Adapter wiring below VERIFIED until locally built and validated.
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

    def __init__(
        self,
        runtime: ConsumerRuntime,
        *,
        adapter_base_url: str = "http://127.0.0.1:18765",
        poll_interval_sec: float = 0.20,
        fetch_timeout_sec: float = 2.0,
        fetch_json: Callable[[str, float], dict[str, Any]] = _fetch_json,
    ) -> None:
        self.runtime = runtime
        self.adapter_base_url = adapter_base_url.rstrip("/")
        self.poll_interval_sec = poll_interval_sec
        self.fetch_timeout_sec = fetch_timeout_sec
        self.fetch_json = fetch_json
        self.cursor = 0
        self.running = False
        self.ingested = 0
        self.rejected = 0
        self.errors = 0

    async def initialize_cursor(self) -> None:
        payload = await asyncio.to_thread(
            self.fetch_json,
            f"{self.adapter_base_url}/stocks/realtime/events?after_sequence=0&limit=1",
            self.fetch_timeout_sec,
        )
        latest = payload.get("latest_sequence")
        self.cursor = int(latest or 0)

    async def poll_once(self) -> int:
        params = urlencode({"after_sequence": self.cursor, "limit": 1000})
        payload = await asyncio.to_thread(
            self.fetch_json,
            f"{self.adapter_base_url}/stocks/realtime/events?{params}",
            self.fetch_timeout_sec,
        )
        continuity = (
            "RESET_REQUIRED"
            if bool(payload.get("overflow_detected", False))
            else "CONTIGUOUS"
        )
        events = payload.get("events", [])
        if not isinstance(events, list):
            raise ValueError("Adapter stock events payload is invalid")

        accepted = 0
        for event in events:
            if not isinstance(event, Mapping):
                continue
            sequence = int(event["AdapterSequence"])
            final_event = normalize_stock_adapter_event(
                event,
                continuity_status=continuity,
            )
            ok = await self.runtime.ingest_event(final_event)
            if ok:
                accepted += 1
                self.ingested += 1
            else:
                self.rejected += 1
            self.cursor = max(self.cursor, sequence)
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
                        # Older Adapter builds may not expose stock routes yet.
                        # Keep the optional stock bridge alive without affecting futures.
                        self.errors += 1
                        await asyncio.sleep(max(self.poll_interval_sec, 1.0))
                        continue
                try:
                    await self.poll_once()
                except Exception:
                    self.errors += 1
                await asyncio.sleep(self.poll_interval_sec)
        finally:
            self.running = False

    def stop(self) -> None:
        self.running = False
