"""Shared fail-closed timestamp policy for market snapshots and capture limits."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
import math
from typing import Any

MAX_MARKET_DATA_AGE_SECONDS = 300.0


@dataclass(frozen=True)
class TimestampAssessment:
    fresh: bool
    reason_code: str
    age_seconds: float | None


def validate_max_age_seconds(value: object) -> float:
    """Validate a finite, positive market-data age bound capped at 300 seconds."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("market capture max age must be finite, positive, and <= 300 seconds")
    age = float(value)
    if not math.isfinite(age) or age <= 0 or age > MAX_MARKET_DATA_AGE_SECONDS:
        raise ValueError("market capture max age must be finite, positive, and <= 300 seconds")
    return age


def assess_timestamp(
    value: object,
    *,
    now: datetime | None = None,
    max_age_seconds: float = MAX_MARKET_DATA_AGE_SECONDS,
) -> TimestampAssessment:
    """Assess one ISO timestamp; exactly 300 seconds old is still fresh."""
    limit = validate_max_age_seconds(max_age_seconds)
    if not isinstance(value, str) or not value.strip():
        return TimestampAssessment(False, "TIMESTAMP_MISSING", None)
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return TimestampAssessment(False, "TIMESTAMP_INVALID", None)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return TimestampAssessment(False, "TIMESTAMP_NAIVE", None)

    reference = now or datetime.now(timezone.utc)
    if reference.tzinfo is None or reference.utcoffset() is None:
        raise ValueError("freshness reference clock must be timezone-aware")
    age = (reference.astimezone(timezone.utc) - parsed.astimezone(timezone.utc)).total_seconds()
    if age < 0:
        return TimestampAssessment(False, "TIMESTAMP_FUTURE", age)
    if age > limit:
        return TimestampAssessment(False, "SNAPSHOT_STALE", age)
    return TimestampAssessment(True, "FRESH", age)


def assess_market_snapshot(
    snapshot: Mapping[str, Any] | None,
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Assess aggregate and per-component freshness without mutating the snapshot."""
    if not isinstance(snapshot, Mapping):
        return {
            "status": "MISSING",
            "reason_code": "SNAPSHOT_MISSING",
            "age_seconds": None,
            "decision_eligible": False,
        }

    reference = now or datetime.now(timezone.utc)
    aggregate = assess_timestamp(snapshot.get("snapshot_time"), now=reference)
    if not aggregate.fresh:
        reason = {
            "TIMESTAMP_MISSING": "SNAPSHOT_TIMESTAMP_MISSING",
            "TIMESTAMP_INVALID": "SNAPSHOT_TIMESTAMP_INVALID",
            "TIMESTAMP_NAIVE": "SNAPSHOT_TIMESTAMP_NAIVE",
            "TIMESTAMP_FUTURE": "SNAPSHOT_TIMESTAMP_FUTURE",
            "SNAPSHOT_STALE": "SNAPSHOT_STALE",
        }[aggregate.reason_code]
        return {
            "status": "STALE",
            "reason_code": reason,
            "age_seconds": aggregate.age_seconds,
            "decision_eligible": False,
        }

    components = snapshot.get("component_status")
    if not isinstance(components, Mapping) or not components:
        return {
            "status": "UNVERIFIED",
            "reason_code": "COMPONENT_TIMESTAMPS_UNAVAILABLE",
            "age_seconds": aggregate.age_seconds,
            "decision_eligible": False,
        }

    source_timestamp_missing = False
    for component in components.values():
        if not isinstance(component, Mapping) or component.get("status") == "MISSING":
            continue

        received = assess_timestamp(component.get("received_at"), now=reference)
        if not received.fresh:
            component_reason = {
                "TIMESTAMP_MISSING": "COMPONENT_RECEIVED_AT_MISSING",
                "TIMESTAMP_INVALID": "COMPONENT_TIMESTAMP_INVALID",
                "TIMESTAMP_NAIVE": "COMPONENT_TIMESTAMP_NAIVE",
                "TIMESTAMP_FUTURE": "COMPONENT_TIMESTAMP_FUTURE",
                "SNAPSHOT_STALE": "COMPONENT_TIMESTAMP_STALE",
            }[received.reason_code]
            return {
                "status": "STALE",
                "reason_code": component_reason,
                "age_seconds": received.age_seconds,
                "decision_eligible": False,
            }

        source_value = component.get("source_time")
        if source_value is None or (isinstance(source_value, str) and not source_value.strip()):
            source_timestamp_missing = True
            continue
        source = assess_timestamp(source_value, now=reference)
        if not source.fresh:
            component_reason = {
                "TIMESTAMP_MISSING": "COMPONENT_SOURCE_TIME_MISSING",
                "TIMESTAMP_INVALID": "COMPONENT_TIMESTAMP_INVALID",
                "TIMESTAMP_NAIVE": "COMPONENT_TIMESTAMP_NAIVE",
                "TIMESTAMP_FUTURE": "COMPONENT_TIMESTAMP_FUTURE",
                "SNAPSHOT_STALE": "COMPONENT_TIMESTAMP_STALE",
            }[source.reason_code]
            return {
                "status": "STALE",
                "reason_code": component_reason,
                "age_seconds": source.age_seconds,
                "decision_eligible": False,
            }

    if source_timestamp_missing:
        return {
            "status": "UNVERIFIED",
            "reason_code": "SOURCE_TIMESTAMP_UNAVAILABLE",
            "age_seconds": aggregate.age_seconds,
            "decision_eligible": False,
        }

    quality = snapshot.get("data_quality")
    completeness = (
        quality.get("market_snapshot_completeness")
        if isinstance(quality, Mapping)
        else None
    )
    if completeness != "COMPLETE":
        return {
            "status": "PARTIAL" if completeness == "PARTIAL" else "UNVERIFIED",
            "reason_code": (
                "SNAPSHOT_PARTIAL"
                if completeness == "PARTIAL"
                else "SNAPSHOT_COMPLETENESS_UNKNOWN"
            ),
            "age_seconds": aggregate.age_seconds,
            "decision_eligible": False,
        }

    if any(
        isinstance(component, Mapping)
        and component.get("status") not in {"VERIFIED", "VALID", "COMPLETE"}
        for component in components.values()
        if not isinstance(component, Mapping) or component.get("status") != "MISSING"
    ):
        return {
            "status": "UNVERIFIED",
            "reason_code": "COMPONENT_QUALITY_NOT_VERIFIED",
            "age_seconds": aggregate.age_seconds,
            "decision_eligible": False,
        }
    return {
        "status": "FRESH",
        "reason_code": "FRESH",
        "age_seconds": aggregate.age_seconds,
        "decision_eligible": True,
    }
