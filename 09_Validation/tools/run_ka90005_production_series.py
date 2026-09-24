"""Run a bounded ka90005 production read-only capture series.

This wrapper intentionally delegates every network request to
capture_ka90005_production_readonly.py so the existing safety boundary remains
single-sourced.

Safety:
- ka90005 only
- production read-only capture tool only
- execution/orders remain disabled
- credentials stay in environment only
- bounded capture count and minimum interval
- no automatic DIRECT_RUNTIME promotion
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


MIN_COUNT = 2
MAX_COUNT = 20
MIN_INTERVAL_SEC = 5.0
MAX_INTERVAL_SEC = 300.0


def validate_plan(count: int, interval_sec: float) -> None:
    if not MIN_COUNT <= count <= MAX_COUNT:
        raise ValueError(f"count must be between {MIN_COUNT} and {MAX_COUNT}")
    if not MIN_INTERVAL_SEC <= interval_sec <= MAX_INTERVAL_SEC:
        raise ValueError(
            f"interval-sec must be between {MIN_INTERVAL_SEC} and {MAX_INTERVAL_SEC}"
        )


def _extract_json(stdout: str) -> dict[str, Any]:
    start = stdout.find("{")
    end = stdout.rfind("}")
    if start < 0 or end < start:
        raise ValueError("child command did not emit a JSON object")
    value = json.loads(stdout[start : end + 1])
    if not isinstance(value, dict):
        raise ValueError("child JSON output must be an object")
    return value


def _run_capture(
    *,
    date: str,
    market: str,
    exchange: str,
    basis: str,
    interval: str,
) -> dict[str, Any]:
    command = [
        sys.executable,
        str(Path(__file__).with_name("capture_ka90005_production_readonly.py")),
        "--date",
        date,
        "--market",
        market,
        "--exchange",
        exchange,
        "--basis",
        basis,
        "--interval",
        interval,
        "--ack-read-only-production",
    ]
    completed = subprocess.run(
        command,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=os.environ.copy(),
    )
    if completed.returncode != 0:
        raise RuntimeError(
            "capture failed without exposing credentials; "
            f"exit_code={completed.returncode}; stderr={completed.stderr.strip()!r}"
        )

    result = _extract_json(completed.stdout)
    if result.get("status") != "PERSISTED":
        raise RuntimeError(f"capture did not persist: {result.get('status')!r}")
    if result.get("environment") != "PRODUCTION":
        raise RuntimeError("capture environment is not PRODUCTION")
    if result.get("read_only") is not True:
        raise RuntimeError("capture is not marked read_only")
    if result.get("execution_enabled") is not False:
        raise RuntimeError("execution boundary violation")
    return result


def _run_audit(db_paths: list[str]) -> tuple[int, dict[str, Any]]:
    command = [
        sys.executable,
        str(Path(__file__).with_name("audit_ka90005_production_freshness.py")),
        *db_paths,
    ]
    completed = subprocess.run(
        command,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    result = _extract_json(completed.stdout)
    return completed.returncode, result


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Run a bounded ka90005 production read-only capture series, "
            "then audit timestamp freshness/progression offline."
        )
    )
    parser.add_argument("--date", required=True, help="YYYYMMDD")
    parser.add_argument("--count", type=int, default=6)
    parser.add_argument("--interval-sec", type=float, default=10.0)
    parser.add_argument("--market", choices=("KOSPI", "KOSDAQ"), default="KOSPI")
    parser.add_argument("--exchange", choices=("KRX", "NXT", "ALL"), default="KRX")
    parser.add_argument("--basis", choices=("amount", "quantity"), default="amount")
    parser.add_argument("--interval", choices=("tick", "minute"), default="minute")
    parser.add_argument(
        "--ack-read-only-production-series",
        action="store_true",
        help="Required explicit acknowledgement for bounded production read-only captures.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not args.ack_read_only_production_series:
        raise SystemExit(
            "series validation requires --ack-read-only-production-series"
        )

    try:
        validate_plan(args.count, args.interval_sec)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc

    if not os.environ.get("KIWOOM_APP_KEY") or not os.environ.get("KIWOOM_APP_SECRET"):
        raise SystemExit(
            "production credentials are missing from this process environment; "
            "set KIWOOM_APP_KEY and KIWOOM_APP_SECRET without printing them"
        )

    started_at = datetime.now(timezone.utc)
    captures: list[dict[str, Any]] = []

    for index in range(args.count):
        result = _run_capture(
            date=args.date,
            market=args.market,
            exchange=args.exchange,
            basis=args.basis,
            interval=args.interval,
        )
        captures.append(
            {
                "index": index + 1,
                "capture_id": result["capture_id"],
                "db_path": result["db_path"],
                "payload_sha256": result["payload_sha256"],
                "row_count": result["row_count"],
            }
        )
        if index + 1 < args.count:
            time.sleep(args.interval_sec)

    audit_exit, audit = _run_audit([str(item["db_path"]) for item in captures])
    finished_at = datetime.now(timezone.utc)

    manifest = {
        "series_version": "ka90005-production-readonly-series-v0.1",
        "network_used": True,
        "execution_used": False,
        "environment": "PRODUCTION",
        "started_at": started_at.isoformat(),
        "finished_at": finished_at.isoformat(),
        "plan": {
            "date": args.date,
            "count": args.count,
            "interval_sec": args.interval_sec,
            "market": args.market,
            "exchange": args.exchange,
            "basis": args.basis,
            "interval": args.interval,
        },
        "captures": captures,
        "audit_exit_code": audit_exit,
        "audit": audit,
        "direct_runtime_auto_promotion": False,
    }

    stamp = started_at.strftime("%Y%m%dT%H%M%SZ")
    manifest_path = (
        Path("runtime_data")
        / "validation"
        / f"ka90005_production_series_{stamp}.json"
    )
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    summary = {
        "status": "SERIES_CAPTURE_COMPLETE",
        "environment": "PRODUCTION",
        "read_only": True,
        "execution_enabled": False,
        "capture_count": len(captures),
        "interval_sec": args.interval_sec,
        "manifest_path": str(manifest_path),
        "audit_status": audit.get("status"),
        "direct_runtime_eligible": audit.get("direct_runtime_eligible", False),
        "direct_runtime_auto_promotion": False,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))

    # Audit failures/inconclusive results are evidence outcomes, not series-runner crashes.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
