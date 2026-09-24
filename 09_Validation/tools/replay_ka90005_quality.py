"""Replay ka90005 Normalizer + Data Quality offline from stored Raw."""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ai_kiwoom_gateway.normalizer.ka90005 import normalize_ka90005_capture
from ai_kiwoom_gateway.quality.ka90005 import evaluate_ka90005_candidate


def _stable(candidate: dict[str, Any], evaluation: dict[str, Any]) -> dict[str, Any]:
    value = dict(candidate)
    value.pop("normalized_at", None)
    return {
        "candidate": value,
        "data_quality": evaluation["data_quality"],
        "quality_report": evaluation["quality_report"],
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
    args = parser.parse_args()

    db = Path(args.db)
    conn = sqlite3.connect(str(db))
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
    fixed_a = datetime(2026, 9, 24, 0, 0, tzinfo=timezone.utc)
    fixed_b = datetime(2026, 9, 24, 1, 0, tzinfo=timezone.utc)

    first_candidates = normalize_ka90005_capture(record, normalized_at=fixed_a)
    second_candidates = normalize_ka90005_capture(record, normalized_at=fixed_b)

    def evaluate(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for candidate in candidates:
            quality = evaluate_ka90005_candidate(
                candidate,
                source_verification="PENDING_DIRECT_RUNTIME",
                replay_demo_mode=True,
            )
            results.append(
                _stable(
                    candidate,
                    {
                        "data_quality": quality.data_quality,
                        "quality_report": quality.quality_report,
                    },
                )
            )
        return results

    first = evaluate(first_candidates)
    second = evaluate(second_candidates)
    hash_a = _hash(first)
    hash_b = _hash(second)
    if hash_a != hash_b:
        raise SystemExit("Data Quality semantic determinism check failed")

    quality_counts: dict[str, int] = {}
    gate_counts: dict[str, int] = {}
    anomaly_counts: dict[str, int] = {}
    total_anomalies = 0
    unverified_unit_fields: set[str] = set()

    for item in first:
        quality = item["data_quality"]
        gate = item["quality_report"]["gate_action"]
        quality_counts[quality] = quality_counts.get(quality, 0) + 1
        gate_counts[gate] = gate_counts.get(gate, 0) + 1
        unverified_unit_fields.update(item["quality_report"].get("unverified_fields", []))
        for anomaly in item["quality_report"]["anomalies"]:
            code = anomaly["code"]
            anomaly_counts[code] = anomaly_counts.get(code, 0) + 1
            total_anomalies += 1

    summary = {
        "status": "DATA_QUALITY_REPLAY_PASS",
        "network_used": False,
        "execution_used": False,
        "capture_id": args.capture_id,
        "candidate_count": len(first),
        "semantic_hash": hash_a,
        "source_verification": "PENDING_DIRECT_RUNTIME",
        "quality_counts": quality_counts,
        "gate_counts": gate_counts,
        "total_anomalies": total_anomalies,
        "anomaly_counts": anomaly_counts,
        "freshness_mode": "DEMO_REPLAY_EXCLUDED_FROM_WALL_CLOCK",
        "unverified_unit_fields": sorted(unverified_unit_fields),
        "expected_output_freeze": "NEXT",
        "direct_runtime": "NOT_YET_PROMOTED",
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
