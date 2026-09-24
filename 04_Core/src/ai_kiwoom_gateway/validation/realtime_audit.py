"""Audit bounded 0B/0D realtime captures without promoting runtime state."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Mapping
from zoneinfo import ZoneInfo


SEOUL = ZoneInfo("Asia/Seoul")
SUPPORTED_ENDPOINTS = {"0B", "0D"}


def validate_runtime_plan(
    *,
    real_frames: int,
    timeout_sec: float,
    max_runtime_sec: float,
) -> None:
    if not 1 <= real_frames <= 500:
        raise ValueError("real_frames must be between 1 and 500")
    if not 2 <= timeout_sec <= 60:
        raise ValueError("timeout_sec must be between 2 and 60")
    if not 5 <= max_runtime_sec <= 600:
        raise ValueError("max_runtime_sec must be between 5 and 600")


def load_segment_records(paths: Iterable[str | Path]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for raw_path in paths:
        path = Path(raw_path)
        with path.open("r", encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                stripped = line.strip()
                if not stripped:
                    continue
                value = json.loads(stripped)
                if not isinstance(value, dict):
                    raise ValueError(f"{path}:{line_number}: NDJSON row must be object")
                records.append(value)
    return records


def audit_realtime_records(
    records: Iterable[Mapping[str, Any]],
    *,
    expected_endpoints: Iterable[str],
    future_tolerance_sec: float = 5.0,
    max_age_sec: float = 15.0,
) -> dict[str, Any]:
    expected = tuple(dict.fromkeys(str(x) for x in expected_endpoints))
    unsupported = sorted(set(expected) - SUPPORTED_ENDPOINTS)
    if unsupported:
        raise ValueError(f"unsupported expected endpoints: {unsupported}")
    if future_tolerance_sec < 0 or max_age_sec <= 0:
        raise ValueError("invalid freshness thresholds")

    per_endpoint: dict[str, list[dict[str, Any]]] = defaultdict(list)
    invalid_rows = 0
    future_violations = 0
    stale_violations = 0

    for record in records:
        endpoint = str(record.get("source_endpoint", ""))
        if endpoint not in SUPPORTED_ENDPOINTS:
            continue
        source_raw = str(record.get("source_time_raw") or "")
        received_raw = str(record.get("received_at") or "")
        payload_hash = str(record.get("payload_sha256") or "")
        if len(source_raw) != 6 or not source_raw.isdigit() or not received_raw:
            invalid_rows += 1
            continue

        received = datetime.fromisoformat(received_raw)
        if received.tzinfo is None:
            invalid_rows += 1
            continue
        received_seoul = received.astimezone(SEOUL)
        source_time = datetime.strptime(
            received_seoul.strftime("%Y%m%d") + source_raw,
            "%Y%m%d%H%M%S",
        ).replace(tzinfo=SEOUL)
        age_sec = (received_seoul - source_time).total_seconds()
        if age_sec < -future_tolerance_sec:
            future_violations += 1
        if age_sec > max_age_sec:
            stale_violations += 1

        per_endpoint[endpoint].append(
            {
                "received_at": received_seoul,
                "source_time": source_time,
                "age_sec": age_sec,
                "payload_sha256": payload_hash,
            }
        )

    summaries: dict[str, Any] = {}
    missing_endpoints: list[str] = []
    no_progression: list[str] = []
    time_regressions: list[str] = []

    for endpoint in expected:
        rows = sorted(per_endpoint.get(endpoint, []), key=lambda x: x["received_at"])
        if not rows:
            missing_endpoints.append(endpoint)
            summaries[endpoint] = {"event_count": 0}
            continue

        source_times = [row["source_time"] for row in rows]
        hashes = {row["payload_sha256"] for row in rows if row["payload_sha256"]}
        regression = any(
            current < previous
            for previous, current in zip(source_times, source_times[1:])
        )
        progression = (
            len(rows) >= 2
            and (max(source_times) > min(source_times) or len(hashes) > 1)
        )
        if regression:
            time_regressions.append(endpoint)
        if not progression:
            no_progression.append(endpoint)

        ages = [row["age_sec"] for row in rows]
        summaries[endpoint] = {
            "event_count": len(rows),
            "source_time_min": min(source_times).isoformat(),
            "source_time_max": max(source_times).isoformat(),
            "received_at_min": rows[0]["received_at"].isoformat(),
            "received_at_max": rows[-1]["received_at"].isoformat(),
            "min_age_sec": round(min(ages), 3),
            "max_age_sec": round(max(ages), 3),
            "unique_payload_hashes": len(hashes),
            "progression_observed": progression,
            "source_time_regression": regression,
        }

    if invalid_rows or future_violations or stale_violations or time_regressions:
        status = "REALTIME_RUNTIME_AUDIT_FAIL"
    elif missing_endpoints:
        status = "REALTIME_RUNTIME_AUDIT_INCONCLUSIVE_MISSING_ENDPOINT"
    elif no_progression:
        status = "REALTIME_RUNTIME_AUDIT_INCONCLUSIVE_NO_PROGRESSION"
    else:
        status = "REALTIME_RUNTIME_AUDIT_PASS_CANDIDATE"

    return {
        "status": status,
        "expected_endpoints": list(expected),
        "invalid_rows": invalid_rows,
        "future_violations": future_violations,
        "stale_violations": stale_violations,
        "missing_endpoints": missing_endpoints,
        "no_progression_endpoints": no_progression,
        "source_time_regression_endpoints": time_regressions,
        "thresholds": {
            "future_tolerance_sec": future_tolerance_sec,
            "max_age_sec": max_age_sec,
        },
        "per_endpoint": summaries,
        "direct_runtime_candidate": status == "REALTIME_RUNTIME_AUDIT_PASS_CANDIDATE",
        "direct_runtime_auto_promotion": False,
        "gap_claim": "TRANSPORT_CONTINUITY_ONLY_NO_PROVIDER_SEQUENCE",
    }
