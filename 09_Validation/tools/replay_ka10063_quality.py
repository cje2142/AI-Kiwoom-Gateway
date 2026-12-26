"""Replay ka10063 Normalizer + Data Quality offline from stored Raw."""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ai_kiwoom_gateway.normalizer.ka10063 import normalize_ka10063_capture
from ai_kiwoom_gateway.quality.ka10063 import evaluate_ka10063_candidate


def _stable(candidate: dict[str, Any], quality: Any) -> dict[str, Any]:
    value = dict(candidate)
    value.pop("normalized_at", None)
    return {
        "candidate": value,
        "data_quality": quality.data_quality,
        "quality_report": quality.quality_report,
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
    parser.add_argument("--db", required=True)
    parser.add_argument("--capture-id", required=True)
    parser.add_argument(
        "--source-verification",
        choices=("PENDING_DIRECT_RUNTIME", "DIRECT_RUNTIME"),
        default="PENDING_DIRECT_RUNTIME",
    )
    args = parser.parse_args()

    conn = sqlite3.connect(f"{Path(str(Path(args.db))).resolve().as_uri()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute(
            "SELECT * FROM raw_capture WHERE capture_id = ?",
            (args.capture_id,),
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        raise SystemExit("capture not found")

    record = dict(row)
    first_candidates = normalize_ka10063_capture(
        record,
        normalized_at=datetime(2026, 9, 24, 0, 0, tzinfo=timezone.utc),
    )
    second_candidates = normalize_ka10063_capture(
        record,
        normalized_at=datetime(2026, 9, 24, 1, 0, tzinfo=timezone.utc),
    )

    def evaluate(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [
            _stable(
                candidate,
                evaluate_ka10063_candidate(
                    candidate,
                    source_verification=args.source_verification,
                ),
            )
            for candidate in candidates
        ]

    first = evaluate(first_candidates)
    second = evaluate(second_candidates)
    hash_a = _hash(first)
    hash_b = _hash(second)
    if hash_a != hash_b:
        raise SystemExit("Data Quality semantic determinism check failed")

    quality_counts: dict[str, int] = {}
    gate_counts: dict[str, int] = {}
    unverified: set[str] = set()
    for item in first:
        quality_counts[item["data_quality"]] = quality_counts.get(item["data_quality"], 0) + 1
        gate = item["quality_report"]["gate_action"]
        gate_counts[gate] = gate_counts.get(gate, 0) + 1
        unverified.update(item["quality_report"].get("unverified_fields", []))

    summary = {
        "status": "DATA_QUALITY_REPLAY_PASS",
        "network_used": False,
        "execution_used": False,
        "capture_id": args.capture_id,
        "candidate_count": len(first),
        "semantic_hash": hash_a,
        "source_verification": args.source_verification,
        "quality_counts": quality_counts,
        "gate_counts": gate_counts,
        "freshness_basis": "RECEIVED_AT_ONLY_NO_SOURCE_TIMESTAMP",
        "unverified_fields": sorted(unverified),
        "expected_output_freeze": (
            "READY_FOR_FREEZE_REVIEW"
            if args.source_verification == "DIRECT_RUNTIME"
            else "NEXT_AFTER_RUNTIME_SAMPLE"
        ),
        "direct_runtime": (
            "ELIGIBLE_FOR_EXPLICIT_REVIEW"
            if args.source_verification == "DIRECT_RUNTIME"
            else "NOT_YET_PROMOTED"
        ),
        "direct_runtime_auto_promotion": False,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
