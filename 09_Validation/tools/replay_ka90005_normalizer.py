"""Normalize one stored ka90005 Raw capture offline and compare determinism."""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ai_kiwoom_gateway.normalizer.ka90005 import normalize_ka90005_capture


def _stable_semantics(candidate: dict[str, Any]) -> dict[str, Any]:
    value = dict(candidate)
    value.pop("normalized_at", None)
    return value


def _semantic_hash(candidates: list[dict[str, Any]]) -> str:
    stable = [_stable_semantics(item) for item in candidates]
    raw = json.dumps(
        stable,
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

    first = normalize_ka90005_capture(record, normalized_at=fixed_a)
    second = normalize_ka90005_capture(record, normalized_at=fixed_b)

    hash_a = _semantic_hash(first)
    hash_b = _semantic_hash(second)
    if hash_a != hash_b:
        raise SystemExit("normalizer semantic determinism check failed")

    transformed_rows = sum(
        1
        for item in first
        if item["normalization"]["transformations"]
    )

    summary = {
        "status": "NORMALIZER_REPLAY_PASS",
        "network_used": False,
        "execution_used": False,
        "capture_id": args.capture_id,
        "candidate_count": len(first),
        "semantic_hash": hash_a,
        "candidate_ids_unique": len({c["candidate_id"] for c in first}) == len(first),
        "double_sign_transformed_rows": transformed_rows,
        "first_source_time": first[0]["source_time"] if first else None,
        "last_source_time": first[-1]["source_time"] if first else None,
        "normalizer_version": first[0]["normalizer_version"] if first else None,
        "unit_conversion": "MILLION_KRW_TO_KRW_X1000000; THOUSAND_SHARE_TO_SHARE_X1000; KOSPI200_NATIVE_DIVIDE_100_TO_INDEX_POINT",
        "provider_net_recomputation": False,
        "data_quality_replay": "NEXT",
        "direct_runtime": "NOT_YET_PROMOTED",
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
