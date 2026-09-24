"""Offline audit for stored 0B/0D NDJSON segment files."""

from __future__ import annotations

import argparse
import json

from ai_kiwoom_gateway.validation.realtime_audit import (
    audit_realtime_records,
    load_segment_records,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("segments", nargs="+")
    parser.add_argument("--types", default="0B,0D")
    parser.add_argument("--future-tolerance-sec", type=float, default=5)
    parser.add_argument("--max-age-sec", type=float, default=15)
    args = parser.parse_args()

    endpoints = tuple(dict.fromkeys(x.strip() for x in args.types.split(",") if x.strip()))
    result = audit_realtime_records(
        load_segment_records(args.segments),
        expected_endpoints=endpoints,
        future_tolerance_sec=args.future_tolerance_sec,
        max_age_sec=args.max_age_sec,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result["status"] == "REALTIME_RUNTIME_AUDIT_PASS_CANDIDATE":
        return 0
    if result["status"].startswith("REALTIME_RUNTIME_AUDIT_FAIL"):
        return 2
    return 3


if __name__ == "__main__":
    raise SystemExit(main())
