from __future__ import annotations

import asyncio
import json
from dataclasses import asdict
from datetime import datetime, timezone
from typing import Any, Callable, Mapping
from urllib.parse import urlencode
from urllib.request import urlopen

from ai_kiwoom_gateway.capture.openapi_futures_raw_builder import OpenApiFuturesRawBuilder
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime
from ai_kiwoom_gateway.normalizer.openapi_futures_orderbook import normalize_openapi_futures_orderbook
from ai_kiwoom_gateway.normalizer.openapi_futures_trade import normalize_openapi_futures_trade
from ai_kiwoom_gateway.quality.openapi_futures_orderbook import evaluate_openapi_futures_orderbook
from ai_kiwoom_gateway.quality.openapi_futures_trade import evaluate_openapi_futures_trade


def _capture_record(capture, *, store_sequence: int) -> dict[str, Any]:
    return {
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
        "source_time": capture.source_time.isoformat() if capture.source_time else None,
        "source_time_quality": capture.source_time_quality,
        "received_at": capture.received_at.isoformat(),
        "capture_completed_at": capture.capture_completed_at.isoformat(),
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


def normalize_adapter_event(
    event: Mapping[str, Any],
    *,
    session_id: str = "consumer-live-bridge",
    collector_id: str = "consumer-openapi-futures-bridge",
    continuity_status: str = "CONTIGUOUS",
) -> dict[str, Any]:
    builder = OpenApiFuturesRawBuilder()
    capture = builder.build(
        event,
        session_id=session_id,
        collector_id=collector_id,
    )
    sequence = int(event["AdapterSequence"])
    record = _capture_record(capture, store_sequence=sequence)

    if capture.source_endpoint == "openapi_plus.futures.trades":
        candidate = normalize_openapi_futures_trade(record, normalized_at=datetime.now(timezone.utc))
        quality = evaluate_openapi_futures_trade(
            candidate,
            source_verification="DIRECT_RUNTIME",
            continuity_status=continuity_status,
        )
    elif capture.source_endpoint == "openapi_plus.futures.orderbook":
        candidate = normalize_openapi_futures_orderbook(record, normalized_at=datetime.now(timezone.utc))
        quality = evaluate_openapi_futures_orderbook(
            candidate,
            source_verification="DIRECT_RUNTIME",
            continuity_status=continuity_status,
        )
    else:
        raise ValueError(f"unsupported endpoint: {capture.source_endpoint}")

    final_event = dict(candidate)
    final_event["data_quality"] = quality.data_quality
    final_event["quality_report"] = quality.quality_report
    return final_event


def _fetch_json(url: str, timeout_sec: float) -> dict[str, Any]:
    with urlopen(url, timeout=timeout_sec) as response:
        return json.loads(response.read().decode("utf-8"))


class OpenApiFuturesConsumerBridge:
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
            f"{self.adapter_base_url}/futures/realtime/events?after_sequence=0&limit=1",
            self.fetch_timeout_sec,
        )
        latest = payload.get("latest_sequence")
        self.cursor = int(latest or 0)

    async def poll_once(self) -> int:
        params = urlencode({"after_sequence": self.cursor, "limit": 1000})
        payload = await asyncio.to_thread(
            self.fetch_json,
            f"{self.adapter_base_url}/futures/realtime/events?{params}",
            self.fetch_timeout_sec,
        )
        overflow = bool(payload.get("overflow_detected", False))
        continuity = "RESET_REQUIRED" if overflow else "CONTIGUOUS"
        events = payload.get("events", [])
        if not isinstance(events, list):
            raise ValueError("adapter events payload is invalid")

        accepted = 0
        for event in events:
            if not isinstance(event, Mapping):
                continue
            sequence = int(event["AdapterSequence"])
            final_event = normalize_adapter_event(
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
        try:
            await self.initialize_cursor()
            while self.running:
                try:
                    await self.poll_once()
                except Exception:
                    self.errors += 1
                await asyncio.sleep(self.poll_interval_sec)
        finally:
            self.running = False

    def stop(self) -> None:
        self.running = False
