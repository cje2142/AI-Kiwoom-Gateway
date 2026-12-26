"""Regression-check frozen ka90005 demo output against local stored Raw."""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ai_kiwoom_gateway.capture.hashing import sha256_bytes
from ai_kiwoom_gateway.normalizer.ka90005 import normalize_ka90005_capture
from ai_kiwoom_gateway.quality.ka90005 import evaluate_ka90005_candidate
from ai_kiwoom_gateway.replay.raw_integrity import canonical_json_sha256


def _stable_candidate(candidate: dict[str, Any]) -> dict[str, Any]:
    value = dict(candidate)
    value.pop("normalized_at", None)
    return value


def _normalizer_hash(candidates: list[dict[str, Any]]) -> str:
    raw = json.dumps(
        [_stable_candidate(c) for c in candidates],
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _quality_hash(candidates: list[dict[str, Any]]) -> str:
    items = []
    for candidate in candidates:
        quality = evaluate_ka90005_candidate(
            candidate,
            source_verification="PENDING_DIRECT_RUNTIME",
            replay_demo_mode=True,
        )
        items.append(
            {
                "candidate": _stable_candidate(candidate),
                "data_quality": quality.data_quality,
                "quality_report": quality.quality_report,
            }
        )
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
        "--freeze",
        default="09_Validation/frozen/ka90005_demo_2026-09-24_v0.2.1.json",
    )
    args = parser.parse_args()

    freeze = json.loads(Path(args.freeze).read_text(encoding="utf-8"))

    conn = sqlite3.connect(f"{Path(args.db).resolve().as_uri()}?mode=ro", uri=True)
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

    payload_raw = bytes(record["payload_raw"])
    payload = json.loads(payload_raw.decode("utf-8"))
    checks = {
        "capture_id": args.capture_id == freeze["capture_id"],
        "payload_sha256": sha256_bytes(payload_raw) == freeze["raw"]["payload_sha256"],
        "payload_size_bytes": len(payload_raw) == freeze["raw"]["payload_size_bytes"],
        "raw_semantic_sha256": canonical_json_sha256(payload) == freeze["raw"]["semantic_sha256"],
        "row_count": len(payload.get("prm_trde_trnsn", [])) == freeze["raw"]["row_count"],
    }

    fixed = datetime(2026, 9, 24, 0, 0, tzinfo=timezone.utc)
    candidates = normalize_ka90005_capture(record, normalized_at=fixed)
    checks["normalizer_semantic_hash"] = (
        _normalizer_hash(candidates) == freeze["normalizer"]["semantic_hash"]
    )
    checks["candidate_count"] = len(candidates) == freeze["normalizer"]["candidate_count"]
    checks["candidate_ids_unique"] = (
        len({c["candidate_id"] for c in candidates}) == len(candidates)
    )
    checks["quality_semantic_hash"] = (
        _quality_hash(candidates) == freeze["data_quality"]["semantic_hash"]
    )

    failed = sorted(key for key, passed in checks.items() if not passed)
    summary = {
        "status": "EXPECTED_OUTPUT_REGRESSION_PASS" if not failed else "EXPECTED_OUTPUT_REGRESSION_FAIL",
        "network_used": False,
        "execution_used": False,
        "freeze_version": freeze["freeze_version"],
        "capture_id": args.capture_id,
        "checks": checks,
        "failed_checks": failed,
        "unit_runtime_crosscheck": "OFFICIAL_FIELD_UNITS_VERIFIED_PRODUCTION_SELECTOR_INSENSITIVE_CONFIRMED",
        "direct_runtime": "NOT_YET_PROMOTED",
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if not failed else 2


if __name__ == "__main__":
    raise SystemExit(main())
