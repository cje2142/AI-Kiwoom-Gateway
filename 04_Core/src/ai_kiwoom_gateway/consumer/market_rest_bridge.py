"""Read-only ingestion adapter for existing REST market captures.

This module deliberately does not issue REST requests or enable endpoints.
Callers must provide already-persisted Raw capture rows from an explicitly
approved capture pipeline and a freshness gate. Provider data is normalized
and quality-gated before it reaches ConsumerRuntime.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable, Mapping

from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime
from ai_kiwoom_gateway.normalizer.ka10051 import normalize_ka10051_capture
from ai_kiwoom_gateway.normalizer.ka20001 import normalize_ka20001_capture
from ai_kiwoom_gateway.normalizer.ka90005 import normalize_ka90005_capture
from ai_kiwoom_gateway.quality.ka90005 import evaluate_ka90005_candidate
from ai_kiwoom_gateway.quality.market_rest import (
    evaluate_ka10051_market_candidate,
    evaluate_ka20001_candidate,
)

_NORMALIZERS = {
    "ka90005": normalize_ka90005_capture,
    "ka20001": normalize_ka20001_capture,
    "ka10051": normalize_ka10051_capture,
}
_MARKET_EVENT_TYPES = {
    "ka90005": "PROGRAM_FLOW",
    "ka20001": "MARKET_INDEX_BREADTH",
    "ka10051": "MARKET_INVESTOR_FLOW",
}
_ALLOWED_MARKETS = {"KOSPI", "KOSDAQ"}
FreshnessGate = Callable[[Mapping[str, Any], list[dict[str, Any]]], bool]


class MarketCaptureIngestionError(ValueError):
    """Raised when a persisted capture cannot safely become a market event."""


def _require_aware_timestamp(value: Any, *, field: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise MarketCaptureIngestionError(f"{field} is missing")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise MarketCaptureIngestionError(f"{field} is invalid") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise MarketCaptureIngestionError(f"{field} must be timezone-aware")


def normalize_market_capture(
    record: Mapping[str, Any],
    *,
    normalized_at: datetime | None = None,
) -> list[dict[str, Any]]:
    """Normalize an existing persisted capture and apply conservative DQ.

    This is a pure transform: it performs no network, token, database or runtime
    operations. Sector-level rows are excluded from the market snapshot path.
    """
    endpoint = str(record.get("source_endpoint", ""))
    normalizer = _NORMALIZERS.get(endpoint)
    if normalizer is None:
        raise MarketCaptureIngestionError("unsupported market capture endpoint")

    required_lineage = (
        "capture_id",
        "collector_id",
        "collector_sequence",
        "store_sequence",
        "received_at",
        "request_context_json",
        "payload_raw",
    )
    missing = [key for key in required_lineage if record.get(key) is None]
    if missing:
        raise MarketCaptureIngestionError(
            f"capture missing required lineage: {','.join(missing)}"
        )
    _require_aware_timestamp(str(record.get("received_at")), field="received_at")

    try:
        candidates = normalizer(
            record,
            normalized_at=normalized_at or datetime.now(timezone.utc),
        )
    except Exception as exc:
        raise MarketCaptureIngestionError(
            f"capture normalization failed: {type(exc).__name__}"
        ) from exc

    output: list[dict[str, Any]] = []
    expected_type = _MARKET_EVENT_TYPES[endpoint]
    for candidate in candidates:
        # Normalizers for ka20001 / ka10051 may also return sector rows.
        if candidate.get("event_type") != expected_type:
            continue
        market = candidate.get("market")
        if market not in _ALLOWED_MARKETS:
            raise MarketCaptureIngestionError(
                "candidate market is not explicit KOSPI/KOSDAQ"
            )
        _require_aware_timestamp(str(candidate.get("received_at")), field="received_at")

        if endpoint == "ka90005":
            quality = evaluate_ka90005_candidate(
                candidate,
                source_verification="PENDING_DIRECT_RUNTIME",
                runtime_freshness_verified=False,
            )
        elif endpoint == "ka20001":
            quality = evaluate_ka20001_candidate(
                candidate,
                source_verification="SPEC_VERIFIED",
            )
        else:
            quality = evaluate_ka10051_market_candidate(
                candidate,
                source_verification="SPEC_VERIFIED",
            )

        event = dict(candidate)
        event["data_quality"] = quality.data_quality
        event["quality_report"] = quality.quality_report
        # Do not upgrade SPEC/PENDING sources, infer a source timestamp, or
        # erase lineage. Existing runtime gate policy owns acceptance.
        output.append(event)

    return output


class MarketCaptureConsumerIngestor:
    """Adapter from persisted capture rows to the existing Consumer runtime.

    No collector, credentials, HTTP client, endpoint activation or scheduler is
    owned here. An operator-approved freshness policy is mandatory; without
    it, no event is ingested. Production scheduling and endpoint enablement
    require a separately reviewed opt-in path.
    """

    def __init__(
        self,
        runtime: ConsumerRuntime,
        *,
        freshness_gate: FreshnessGate | None = None,
    ) -> None:
        self.runtime = runtime
        self.freshness_gate = freshness_gate
        self.captures_seen = 0
        self.events_ingested = 0
        self.events_rejected = 0
        self.captures_failed = 0
        self.last_error: str | None = None

    def diagnostics(self) -> dict[str, Any]:
        return {
            "component": "persisted-market-capture-ingestor",
            "captures_seen": self.captures_seen,
            "events_ingested": self.events_ingested,
            "events_rejected": self.events_rejected,
            "captures_failed": self.captures_failed,
            "last_error": self.last_error,
            "freshness_gate_configured": self.freshness_gate is not None,
            "read_only": True,
            "execution_enabled": False,
            "production_requests_enabled": False,
            "source_verification": "PENDING_DIRECT_RUNTIME",
        }

    async def ingest_capture(self, record: Mapping[str, Any]) -> int:
        self.captures_seen += 1
        try:
            events = normalize_market_capture(record)
            if not events:
                self.events_rejected += 1
                self.last_error = "capture produced no market aggregate event"
                return 0
            if self.freshness_gate is None:
                raise MarketCaptureIngestionError(
                    "operator-approved freshness gate is not configured"
                )
            if not self.freshness_gate(record, events):
                raise MarketCaptureIngestionError("freshness gate rejected capture")

            accepted = 0
            for event in events:
                if await self.runtime.ingest_event(event):
                    accepted += 1
                    self.events_ingested += 1
                else:
                    self.events_rejected += 1
            self.last_error = None
            return accepted
        except MarketCaptureIngestionError as exc:
            self.captures_failed += 1
            self.last_error = str(exc)
            raise
