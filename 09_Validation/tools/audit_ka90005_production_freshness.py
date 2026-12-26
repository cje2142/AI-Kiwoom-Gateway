"""Audit stored ka90005 production captures for timestamp sanity and continuity.

This tool is offline/read-only:
- no network access
- no execution/order capability
- reads only persisted Raw Capture SQLite files
- never promotes DIRECT_RUNTIME by itself
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo


SEOUL = ZoneInfo("Asia/Seoul")


def _load_capture(db_path: Path) -> dict[str, Any]:
    conn = sqlite3.connect(f"{Path(str(db_path)).resolve().as_uri()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute(
            "SELECT * FROM raw_capture ORDER BY store_sequence LIMIT 1"
        ).fetchone()
    finally:
        conn.close()

    if row is None:
        raise ValueError(f"{db_path}: raw_capture is empty")

    record = dict(row)
    if record.get("source_endpoint") != "ka90005":
        raise ValueError(f"{db_path}: source_endpoint is not ka90005")

    request_context = json.loads(record["request_context_json"])
    request_date = str(request_context.get("date", ""))
    if len(request_date) != 8 or not request_date.isdigit():
        raise ValueError(f"{db_path}: invalid request date")

    raw = record["payload_raw"]
    if isinstance(raw, memoryview):
        raw = raw.tobytes()
    payload = json.loads(bytes(raw).decode("utf-8"))
    rows = payload.get("prm_trde_trnsn")
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"{db_path}: prm_trde_trnsn is empty or invalid")

    source_times: list[datetime] = []
    for item in rows:
        if not isinstance(item, dict):
            continue
        raw_time = str(item.get("cntr_tm", ""))
        if len(raw_time) != 6 or not raw_time.isdigit():
            continue
        source_times.append(
            datetime.strptime(
                request_date + raw_time,
                "%Y%m%d%H%M%S",
            ).replace(tzinfo=SEOUL)
        )

    if not source_times:
        raise ValueError(f"{db_path}: no valid cntr_tm values")

    received_at = datetime.fromisoformat(str(record["received_at"]))
    if received_at.tzinfo is None:
        raise ValueError(f"{db_path}: received_at must be timezone-aware")
    received_seoul = received_at.astimezone(SEOUL)

    return {
        "db_path": str(db_path),
        "capture_id": str(record["capture_id"]),
        "received_at": received_at,
        "received_at_seoul": received_seoul,
        "payload_sha256": str(record["payload_sha256"]),
        "row_count": len(rows),
        "earliest_source_time": min(source_times),
        "latest_source_time": max(source_times),
    }


def audit(
    captures: list[dict[str, Any]],
    *,
    future_tolerance_sec: float,
) -> dict[str, Any]:
    ordered = sorted(captures, key=lambda x: x["received_at"])
    details: list[dict[str, Any]] = []
    future_violation = False

    for item in ordered:
        future_lead_sec = (
            item["latest_source_time"] - item["received_at_seoul"]
        ).total_seconds()
        if future_lead_sec > future_tolerance_sec:
            future_violation = True

        details.append(
            {
                "db_path": item["db_path"],
                "capture_id": item["capture_id"],
                "received_at_seoul": item["received_at_seoul"].isoformat(),
                "earliest_source_time": item["earliest_source_time"].isoformat(),
                "latest_source_time": item["latest_source_time"].isoformat(),
                "latest_source_age_sec": round(-future_lead_sec, 3),
                "future_lead_sec": round(max(future_lead_sec, 0.0), 3),
                "payload_sha256": item["payload_sha256"],
                "row_count": item["row_count"],
            }
        )

    payload_hashes = {item["payload_sha256"] for item in ordered}
    progression_observed = False
    source_time_regression = False

    for previous, current in zip(ordered, ordered[1:]):
        if current["latest_source_time"] < previous["latest_source_time"]:
            source_time_regression = True
        if (
            current["latest_source_time"] > previous["latest_source_time"]
            or current["payload_sha256"] != previous["payload_sha256"]
        ):
            progression_observed = True

    received_span_sec = 0.0
    if len(ordered) >= 2:
        received_span_sec = (
            ordered[-1]["received_at"] - ordered[0]["received_at"]
        ).total_seconds()

    if future_violation:
        status = "FRESHNESS_AUDIT_FAIL_FUTURE_SOURCE_TIME"
        direct_runtime_eligible = False
    elif source_time_regression:
        status = "FRESHNESS_AUDIT_FAIL_SOURCE_TIME_REGRESSION"
        direct_runtime_eligible = False
    elif len(ordered) < 2:
        status = "FRESHNESS_AUDIT_INCONCLUSIVE_SINGLE_CAPTURE"
        direct_runtime_eligible = False
    elif not progression_observed:
        status = "FRESHNESS_AUDIT_INCONCLUSIVE_NO_PROGRESSION"
        direct_runtime_eligible = False
    else:
        status = "FRESHNESS_TIMESTAMP_AND_PROGRESSION_OBSERVED"
        direct_runtime_eligible = False

    return {
        "status": status,
        "network_used": False,
        "execution_used": False,
        "capture_count": len(ordered),
        "future_tolerance_sec": future_tolerance_sec,
        "received_span_sec": round(received_span_sec, 3),
        "payloads_all_identical": len(payload_hashes) == 1,
        "progression_observed": progression_observed,
        "source_time_regression": source_time_regression,
        "direct_runtime_eligible": direct_runtime_eligible,
        "promotion_note": (
            "Audit evidence only. DIRECT_RUNTIME requires explicit promotion review "
            "after valid market-time freshness and continuity evidence."
        ),
        "captures": details,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("db", nargs="+", help="Stored ka90005 SQLite capture paths")
    parser.add_argument(
        "--future-tolerance-sec",
        type=float,
        default=60.0,
        help="Maximum allowed source-time lead over received_at.",
    )
    args = parser.parse_args()

    captures = [_load_capture(Path(value)) for value in args.db]
    result = audit(
        captures,
        future_tolerance_sec=args.future_tolerance_sec,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))

    if result["status"].startswith("FRESHNESS_AUDIT_FAIL"):
        return 2
    if result["status"].startswith("FRESHNESS_AUDIT_INCONCLUSIVE"):
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
