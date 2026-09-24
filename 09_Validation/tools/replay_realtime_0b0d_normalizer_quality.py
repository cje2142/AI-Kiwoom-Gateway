"""Deterministic offline Normalizer + DQ replay for 0B/0D NDJSON segments."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ai_kiwoom_gateway.normalizer.realtime_0b import normalize_0b_record
from ai_kiwoom_gateway.normalizer.realtime_0d import normalize_0d_record
from ai_kiwoom_gateway.quality.realtime_0b import evaluate_0b_candidate
from ai_kiwoom_gateway.quality.realtime_0d import evaluate_0d_candidate
from ai_kiwoom_gateway.validation.realtime_audit import load_segment_records


def _stable_candidate(candidate: dict[str, Any]) -> dict[str, Any]:
    value = dict(candidate)
    value.pop("normalized_at", None)
    return value


def _normalize(record: dict[str, Any], normalized_at: datetime) -> dict[str, Any]:
    endpoint = str(record.get("source_endpoint", ""))
    if endpoint == "0B":
        return normalize_0b_record(record, normalized_at=normalized_at)
    if endpoint == "0D":
        return normalize_0d_record(record, normalized_at=normalized_at)
    raise ValueError(f"unsupported source_endpoint: {endpoint}")


def _evaluate(candidate: dict[str, Any]) -> dict[str, Any]:
    endpoint = candidate["source_endpoint"]
    if endpoint == "0B":
        result = evaluate_0b_candidate(candidate)
    else:
        result = evaluate_0d_candidate(candidate)
    return {
        "candidate": _stable_candidate(candidate),
        "data_quality": result.data_quality,
        "quality_report": result.quality_report,
    }


def _semantic_hash(items: list[dict[str, Any]]) -> str:
    raw = json.dumps(
        items,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("segments", nargs="+")
    args = parser.parse_args()

    records = load_segment_records([Path(x) for x in args.segments])
    clock_a = datetime(2026, 9, 24, 0, 0, tzinfo=timezone.utc)
    clock_b = datetime(2026, 9, 24, 1, 0, tzinfo=timezone.utc)
    first = [_evaluate(_normalize(record, clock_a)) for record in records]
    second = [_evaluate(_normalize(record, clock_b)) for record in records]

    hash_a = _semantic_hash(first)
    hash_b = _semantic_hash(second)
    if hash_a != hash_b:
        raise SystemExit("realtime semantic determinism check failed")

    counts: dict[str, int] = {}
    endpoints: dict[str, int] = {}
    for item in first:
        quality = item["data_quality"]
        counts[quality] = counts.get(quality, 0) + 1
        endpoint = item["candidate"]["source_endpoint"]
        endpoints[endpoint] = endpoints.get(endpoint, 0) + 1

    print(json.dumps({
        "status": "REALTIME_NORMALIZER_DQ_REPLAY_PASS",
        "network_used": False,
        "execution_used": False,
        "record_count": len(records),
        "endpoint_counts": endpoints,
        "quality_counts": counts,
        "semantic_hash": hash_a,
        "source_verification": "PENDING_DIRECT_RUNTIME",
        "continuity_status": "UNKNOWN",
        "direct_runtime_auto_promotion": False,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
