"""Offline deterministic replay for OpenAPI+ futures Normalizer + DQ."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ai_kiwoom_gateway.normalizer.openapi_futures_orderbook import (
    normalize_openapi_futures_orderbook,
)
from ai_kiwoom_gateway.normalizer.openapi_futures_trade import (
    normalize_openapi_futures_trade,
)
from ai_kiwoom_gateway.quality.openapi_futures_orderbook import (
    evaluate_openapi_futures_orderbook,
)
from ai_kiwoom_gateway.quality.openapi_futures_trade import (
    evaluate_openapi_futures_trade,
)
from ai_kiwoom_gateway.validation.realtime_audit import load_segment_records


def _normalize(record: dict[str, Any], clock: datetime) -> dict[str, Any]:
    endpoint = record.get("source_endpoint")
    if endpoint == "openapi_plus.futures.trades":
        return normalize_openapi_futures_trade(record, normalized_at=clock)
    if endpoint == "openapi_plus.futures.orderbook":
        return normalize_openapi_futures_orderbook(record, normalized_at=clock)
    raise ValueError(f"unsupported endpoint: {endpoint}")


def _evaluate(
    candidate: dict[str, Any],
    *,
    source_verification: str,
    continuity_status: str,
) -> dict[str, Any]:
    if candidate["source_endpoint"] == "openapi_plus.futures.trades":
        result = evaluate_openapi_futures_trade(
            candidate,
            source_verification=source_verification,
            continuity_status=continuity_status,
        )
    else:
        result = evaluate_openapi_futures_orderbook(
            candidate,
            source_verification=source_verification,
            continuity_status=continuity_status,
        )
    semantic = dict(candidate)
    semantic.pop("normalized_at", None)
    return {
        "candidate": semantic,
        "data_quality": result.data_quality,
        "quality_report": result.quality_report,
    }


def _hash(items: list[dict[str, Any]]) -> str:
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
    parser.add_argument(
        "--source-verification",
        choices=("PENDING_DIRECT_RUNTIME", "DIRECT_RUNTIME"),
        default="PENDING_DIRECT_RUNTIME",
    )
    parser.add_argument(
        "--continuity-status",
        choices=("UNKNOWN", "CONTIGUOUS", "RESET_REQUIRED", "GAP_DETECTED"),
        default="UNKNOWN",
    )
    args = parser.parse_args()

    records = load_segment_records([Path(x) for x in args.segments])
    a = [
        _evaluate(
            _normalize(x, datetime(2026, 9, 24, tzinfo=timezone.utc)),
            source_verification=args.source_verification,
            continuity_status=args.continuity_status,
        )
        for x in records
    ]
    b = [
        _evaluate(
            _normalize(x, datetime(2026, 9, 25, tzinfo=timezone.utc)),
            source_verification=args.source_verification,
            continuity_status=args.continuity_status,
        )
        for x in records
    ]
    hash_a = _hash(a)
    hash_b = _hash(b)
    if hash_a != hash_b:
        raise SystemExit("OpenAPI futures semantic determinism check failed")

    quality_counts: dict[str, int] = {}
    gate_counts: dict[str, int] = {}
    endpoint_counts: dict[str, int] = {}
    unverified: set[str] = set()
    for item in a:
        quality_counts[item["data_quality"]] = quality_counts.get(item["data_quality"], 0) + 1
        gate = item["quality_report"]["gate_action"]
        gate_counts[gate] = gate_counts.get(gate, 0) + 1
        unverified.update(item["quality_report"].get("unverified_fields", []))
        endpoint = item["candidate"]["source_endpoint"]
        endpoint_counts[endpoint] = endpoint_counts.get(endpoint, 0) + 1

    print(json.dumps({
        "status": "OPENAPI_FUTURES_NORMALIZER_DQ_REPLAY_PASS",
        "network_used": False,
        "execution_used": False,
        "record_count": len(records),
        "endpoint_counts": endpoint_counts,
        "quality_counts": quality_counts,
        "gate_counts": gate_counts,
        "unverified_fields": sorted(unverified),
        "semantic_hash": hash_a,
        "source_verification": args.source_verification,
        "continuity_status": args.continuity_status,
        "continuity_scope": "ADAPTER_SEQUENCE_NO_OVERFLOW",
        "direct_runtime": (
            "ELIGIBLE_FOR_EXPLICIT_REVIEW"
            if args.source_verification == "DIRECT_RUNTIME"
            and args.continuity_status == "CONTIGUOUS"
            else "NOT_YET_PROMOTED"
        ),
        "direct_runtime_auto_promotion": False,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
