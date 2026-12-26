"""Replay one stored Market Snapshot Production capture offline.

This tool never performs network or broker execution. DIRECT_RUNTIME is explicit
and requires acknowledgement that ka90005 freshness/progression was separately
verified by the Production series audit.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime
from ai_kiwoom_gateway.normalizer.ka10051 import normalize_ka10051_capture
from ai_kiwoom_gateway.normalizer.ka20001 import normalize_ka20001_capture
from ai_kiwoom_gateway.normalizer.ka90005 import normalize_ka90005_capture
from ai_kiwoom_gateway.quality.ka90005 import evaluate_ka90005_candidate
from ai_kiwoom_gateway.quality.market_rest import (
    evaluate_ka10051_market_candidate,
    evaluate_ka20001_candidate,
)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--db", required=True)
    p.add_argument("--manifest", required=True)
    p.add_argument("--out")
    p.add_argument(
        "--ack-ka90005-runtime-freshness-evidence",
        action="store_true",
        help="Acknowledge that linked ka90005 Production series freshness evidence already passed.",
    )
    return p.parse_args()


def _semantic_hash(value: Any) -> str:
    raw = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _attach(candidate: dict, quality) -> dict:
    out = dict(candidate)
    out["data_quality"] = quality.data_quality
    out["quality_report"] = quality.quality_report
    return out
async def run(args: argparse.Namespace) -> int:
    if not args.ack_ka90005_runtime_freshness_evidence:
        raise SystemExit(
            "DIRECT_RUNTIME replay requires linked ka90005 Production freshness evidence acknowledgement"
        )

    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    if manifest.get("environment") != "PRODUCTION":
        raise SystemExit("manifest must be Production")
    if manifest.get("execution_enabled") is not False:
        raise SystemExit("execution must remain disabled")

    conn = sqlite3.connect(f"{Path(args.db).resolve().as_uri()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row

    def record(capture_id: str) -> dict:
        row = conn.execute(
            "SELECT * FROM raw_capture WHERE capture_id = ?", (capture_id,)
        ).fetchone()
        if row is None:
            raise RuntimeError(f"capture not found: {capture_id}")
        return dict(row)

    result = {
        "status": "MARKET_SNAPSHOT_PRODUCTION_REPLAY_PASS",
        "environment": "PRODUCTION",
        "network_used": False,
        "execution_used": False,
        "markets": {},
        "direct_runtime_auto_promotion": False,
    }

    try:
        for market in ("KOSPI", "KOSDAQ"):
            caps = {
                item["endpoint"]: item
                for item in manifest["captures"]
                if item["market"] == market
            }
            if set(caps) != {"ka90005", "ka20001", "ka10051"}:
                raise RuntimeError(f"{market}: required captures missing")

            program_rows = normalize_ka90005_capture(
                record(caps["ka90005"]["capture_id"]),
                normalized_at=datetime(2026, 9, 28, tzinfo=timezone.utc),
            )
            program = max(
                program_rows,
                key=lambda item: str(item.get("source_time") or ""),
            )
            program = _attach(
                program,
                evaluate_ka90005_candidate(
                    program,
                    source_verification="DIRECT_RUNTIME",
                    runtime_freshness_verified=True,
                ),
            )

            index = normalize_ka20001_capture(
                record(caps["ka20001"]["capture_id"]),
                normalized_at=datetime(2026, 9, 28, tzinfo=timezone.utc),
            )[0]
            index = _attach(
                index,
                evaluate_ka20001_candidate(
                    index, source_verification="DIRECT_RUNTIME"
                ),
            )
            investor_rows = normalize_ka10051_capture(
                record(caps["ka10051"]["capture_id"]),
                normalized_at=datetime(2026, 9, 28, tzinfo=timezone.utc),
            )
            market_rows = [
                item for item in investor_rows
                if item["event_type"] == "MARKET_INVESTOR_FLOW"
            ]
            if len(market_rows) != 1:
                raise RuntimeError(f"{market}: expected one aggregate investor row")
            investor = market_rows[0]
            investor = _attach(
                investor,
                evaluate_ka10051_market_candidate(
                    investor, source_verification="DIRECT_RUNTIME"
                ),
            )

            runtime = ConsumerRuntime()
            for event in (program, index, investor):
                if not await runtime.ingest_event(event):
                    raise RuntimeError(
                        f"{market}: runtime rejected {event['event_type']}"
                    )

            snapshot = runtime.market_snapshot(market)
            bundle = runtime.bundle(asset="market", symbol=market)
            if snapshot is None or bundle is None:
                raise RuntimeError(f"{market}: snapshot/bundle missing")

            quality = {
                event["event_type"]: {
                    "data_quality": event["data_quality"],
                    "gate_action": event["quality_report"]["gate_action"],
                }
                for event in (program, index, investor)
            }
            passed = (
                all(
                    row["data_quality"] == "VERIFIED"
                    and row["gate_action"] == "ACCEPT"
                    for row in quality.values()
                )
                and snapshot["data_quality"]["market_snapshot_completeness"] == "COMPLETE"
                and bundle["readiness"]["state"] == "READY"
                and bundle["constraints"]["read_only"] is True
                and bundle["constraints"]["execution_enabled"] is False
            )
            result["markets"][market] = {
                "pass": passed,
                "quality": quality,
                "snapshot": snapshot,
                "readiness": bundle["readiness"],
                "constraints": bundle["constraints"],
                "source_capture_ids": {
                    key: value["capture_id"] for key, value in caps.items()
                },
            }
        result["semantic_hash"] = _semantic_hash({
            market: {
                "snapshot": row["snapshot"],
                "readiness": row["readiness"],
            }
            for market, row in result["markets"].items()
        })
        if not all(row["pass"] for row in result["markets"].values()):
            result["status"] = "MARKET_SNAPSHOT_PRODUCTION_REPLAY_FAILED"

        text = json.dumps(result, ensure_ascii=False, indent=2)
        if args.out:
            Path(args.out).write_text(text, encoding="utf-8")
        print(text)
        return 0 if result["status"].endswith("_PASS") else 2
    finally:
        conn.close()


def main() -> int:
    return asyncio.run(run(parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
