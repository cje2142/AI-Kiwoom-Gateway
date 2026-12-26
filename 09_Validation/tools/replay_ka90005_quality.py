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


def _verify_production_series_manifest(path: Path, capture_id: str) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    audit = value.get("audit")
    captures = value.get("captures")
    if value.get("environment") != "PRODUCTION":
        raise ValueError("freshness manifest must be PRODUCTION")
    if value.get("execution_used") is not False:
        raise ValueError("freshness manifest must confirm execution_used=false")
    if value.get("audit_exit_code") != 0 or not isinstance(audit, dict):
        raise ValueError("freshness manifest audit did not pass")
    if audit.get("status") != "FRESHNESS_TIMESTAMP_AND_PROGRESSION_OBSERVED":
        raise ValueError("freshness/progression status is not eligible")
    if audit.get("progression_observed") is not True:
        raise ValueError("freshness manifest has no progression evidence")
    if audit.get("source_time_regression") is not False:
        raise ValueError("freshness manifest has source-time regression")
    if audit.get("payloads_all_identical") is not False:
        raise ValueError("freshness manifest lacks payload progression")
    if not isinstance(captures, list) or capture_id not in {
        str(item.get("capture_id")) for item in captures if isinstance(item, dict)
    }:
        raise ValueError("capture_id is not a member of the verified production series")
    return {
        "status": audit["status"],
        "capture_count": audit.get("capture_count"),
        "progression_observed": audit.get("progression_observed"),
        "source_time_regression": audit.get("source_time_regression"),
        "payloads_all_identical": audit.get("payloads_all_identical"),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    parser.add_argument("--capture-id", required=True)
    parser.add_argument(
        "--source-verification",
        choices=("PENDING_DIRECT_RUNTIME", "DIRECT_RUNTIME"),
        default="PENDING_DIRECT_RUNTIME",
    )
    parser.add_argument(
        "--freshness-manifest",
        default=None,
        help="Required for DIRECT_RUNTIME; must be a passing Production series manifest containing this capture.",
    )
    args = parser.parse_args()

    freshness_evidence = None
    if args.source_verification == "DIRECT_RUNTIME":
        if not args.freshness_manifest:
            raise SystemExit("DIRECT_RUNTIME replay requires --freshness-manifest")
        try:
            freshness_evidence = _verify_production_series_manifest(
                Path(args.freshness_manifest),
                args.capture_id,
            )
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            raise SystemExit(f"invalid Production freshness manifest: {exc}") from exc

    db = Path(args.db)
    conn = sqlite3.connect(f"{Path(str(db)).resolve().as_uri()}?mode=ro", uri=True)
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
                source_verification=args.source_verification,
                replay_demo_mode=args.source_verification != "DIRECT_RUNTIME",
                runtime_freshness_verified=freshness_evidence is not None,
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
        "source_verification": args.source_verification,
        "quality_counts": quality_counts,
        "gate_counts": gate_counts,
        "total_anomalies": total_anomalies,
        "anomaly_counts": anomaly_counts,
        "freshness_mode": (
            "PRODUCTION_SERIES_AUDIT_LINKED"
            if freshness_evidence is not None
            else "DEMO_REPLAY_EXCLUDED_FROM_WALL_CLOCK"
        ),
        "freshness_evidence": freshness_evidence,
        "unverified_unit_fields": sorted(unverified_unit_fields),
        "expected_output_freeze": (
            "READY_FOR_FREEZE_REVIEW"
            if freshness_evidence is not None
            else "NEXT"
        ),
        "direct_runtime": (
            "ELIGIBLE_FOR_EXPLICIT_REVIEW"
            if args.source_verification == "DIRECT_RUNTIME"
            and freshness_evidence is not None
            else "NOT_YET_PROMOTED"
        ),
        "direct_runtime_auto_promotion": False,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
