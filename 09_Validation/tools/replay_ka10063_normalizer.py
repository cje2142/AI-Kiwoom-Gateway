"""Normalize one stored ka10063 Raw capture offline and compare determinism."""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ai_kiwoom_gateway.normalizer.ka10063 import normalize_ka10063_capture


def _stable(candidate: dict[str, Any]) -> dict[str, Any]:
    value = dict(candidate)
    value.pop("normalized_at", None)
    return value


def _hash(candidates: list[dict[str, Any]]) -> str:
    raw = json.dumps(
        [_stable(item) for item in candidates],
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
    a = normalize_ka10063_capture(
        record,
        normalized_at=datetime(2026, 9, 24, 0, 0, tzinfo=timezone.utc),
    )
    b = normalize_ka10063_capture(
        record,
        normalized_at=datetime(2026, 9, 24, 1, 0, tzinfo=timezone.utc),
    )
    hash_a = _hash(a)
    hash_b = _hash(b)
    if hash_a != hash_b:
        raise SystemExit("normalizer semantic determinism check failed")

    summary = {
        "status": "NORMALIZER_REPLAY_PASS",
        "network_used": False,
        "execution_used": False,
        "capture_id": args.capture_id,
        "candidate_count": len(a),
        "semantic_hash": hash_a,
        "candidate_ids_unique": len({c["candidate_id"] for c in a}) == len(a),
        "normalizer_version": a[0]["normalizer_version"] if a else None,
        "source_time_policy": "NULL_MISSING",
        "amount_conversion": "MILLION_KRW_X1000000_TO_KRW",
        "quantity_conversion": "ONE_SHARE_TO_SHARE",
        "price_sign_semantics": "VERIFIED_DIRECTIONAL_PREFIX_ABSOLUTE_PRICE_20260928",
        "data_quality_replay": "NEXT",
        "direct_runtime": "ELIGIBLE_FOR_EXPLICIT_REVIEW",
        "direct_runtime_auto_promotion": False,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
