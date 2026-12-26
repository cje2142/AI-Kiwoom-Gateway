"""Offline replay for one Sector Snapshot Production validation capture.

This tool performs no network calls and no broker execution.

DIRECT_RUNTIME replay requires explicit acknowledgement that:
- ka90005 Production freshness/progression evidence already passed
- representative sector-path promotion is under explicit review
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
    evaluate_ka10051_sector_candidate,
    evaluate_ka20001_candidate,
    evaluate_ka20001_sector_candidate,
)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--db", required=True)
    p.add_argument("--manifest", required=True)
    p.add_argument("--out")
    p.add_argument(
        "--ack-ka90005-runtime-freshness-evidence",
        action="store_true",
    )
    p.add_argument(
        "--ack-sector-direct-runtime-review",
        action="store_true",
    )
    return p.parse_args()


def _semantic_hash(value: Any) -> str:
    raw = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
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
    if not args.ack_sector_direct_runtime_review:
        raise SystemExit(
            "sector DIRECT_RUNTIME replay requires explicit promotion-review acknowledgement"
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
            "SELECT * FROM raw_capture WHERE capture_id = ?",
            (capture_id,),
        ).fetchone()
        if row is None:
            raise RuntimeError(f"capture not found: {capture_id}")
        return dict(row)

    result = {
        "status": "SECTOR_SNAPSHOT_PRODUCTION_REPLAY_PASS",
        "environment": "PRODUCTION",
        "network_used": False,
        "execution_used": False,
        "markets": {},
        "promotion_scope": "REPRESENTATIVE_SECTOR_PATHS",
        "direct_runtime_auto_promotion": False,
    }

    runtime = ConsumerRuntime()
    market_state: dict[str, dict] = {}

    try:
        for market in ("KOSPI", "KOSDAQ"):
            caps = [
                item
                for item in manifest["captures"]
                if item["market"] == market
                and item.get("sector_code") is None
            ]
            by_endpoint = {item["endpoint"]: item for item in caps}
            if set(by_endpoint) != {"ka90005", "ka20001", "ka10051"}:
                raise RuntimeError(f"{market}: aggregate source set incomplete")

            program_rows = normalize_ka90005_capture(
                record(by_endpoint["ka90005"]["capture_id"]),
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
                record(by_endpoint["ka20001"]["capture_id"]),
                normalized_at=datetime(2026, 9, 28, tzinfo=timezone.utc),
            )[0]
            index = _attach(
                index,
                evaluate_ka20001_candidate(
                    index,
                    source_verification="DIRECT_RUNTIME",
                ),
            )

            flows = normalize_ka10051_capture(
                record(by_endpoint["ka10051"]["capture_id"]),
                normalized_at=datetime(2026, 9, 28, tzinfo=timezone.utc),
            )
            aggregate = [
                item
                for item in flows
                if item["event_type"] == "MARKET_INVESTOR_FLOW"
            ]
            if len(aggregate) != 1:
                raise RuntimeError(f"{market}: aggregate flow count != 1")
            market_flow = _attach(
                aggregate[0],
                evaluate_ka10051_market_candidate(
                    aggregate[0],
                    source_verification="DIRECT_RUNTIME",
                ),
            )

            for event in (program, index, market_flow):
                if not await runtime.ingest_event(event):
                    raise RuntimeError(
                        f"{market}: market event rejected {event['event_type']}"
                    )

            market_bundle = runtime.bundle(asset="market", symbol=market)
            if (
                market_bundle is None
                or market_bundle["readiness"]["state"] != "READY"
            ):
                raise RuntimeError(f"{market}: market reference not READY")

            market_state[market] = {
                "aggregate_caps": by_endpoint,
                "flows": flows,
                "market_bundle": market_bundle,
            }
        for market in ("KOSPI", "KOSDAQ"):
            flow_by_code = {
                item["symbol"]: item
                for item in market_state[market]["flows"]
                if item["event_type"] == "SECTOR_INVESTOR_FLOW"
            }
            sector_caps = [
                item
                for item in manifest["captures"]
                if item["market"] == market
                and item["endpoint"] == "ka20001"
                and item.get("sector_code") is not None
            ]
            sector_rows = {}

            for cap in sector_caps:
                code = str(cap["sector_code"])
                index = normalize_ka20001_capture(
                    record(cap["capture_id"]),
                    normalized_at=datetime(2026, 9, 28, tzinfo=timezone.utc),
                )[0]
                if index["event_type"] != "SECTOR_INDEX" or index["symbol"] != code:
                    raise RuntimeError(f"{market}-{code}: invalid sector index")
                index = _attach(
                    index,
                    evaluate_ka20001_sector_candidate(
                        index,
                        source_verification="DIRECT_RUNTIME",
                    ),
                )

                flow = flow_by_code.get(code)
                if flow is None:
                    raise RuntimeError(f"{market}-{code}: sector flow missing")
                flow = _attach(
                    flow,
                    evaluate_ka10051_sector_candidate(
                        flow,
                        source_verification="DIRECT_RUNTIME",
                    ),
                )

                for event in (index, flow):
                    if not await runtime.ingest_event(event):
                        raise RuntimeError(
                            f"{market}-{code}: rejected {event['event_type']}"
                        )

                snapshot = runtime.sector_snapshot(market, code)
                bundle = runtime.bundle(
                    asset="sector",
                    symbol=f"{market}-{code}",
                )
                if snapshot is None or bundle is None:
                    raise RuntimeError(f"{market}-{code}: snapshot/bundle missing")

                passed = (
                    index["data_quality"] == "VERIFIED"
                    and index["quality_report"]["gate_action"] == "ACCEPT"
                    and flow["data_quality"] == "VERIFIED"
                    and flow["quality_report"]["gate_action"] == "ACCEPT"
                    and snapshot["data_quality"]["completeness"] == "COMPLETE"
                    and bundle["readiness"]["state"] == "READY"
                    and bundle["constraints"]["read_only"] is True
                    and bundle["constraints"]["execution_enabled"] is False
                    and snapshot["relative_strength"]["usage_class"] == "RESEARCH"
                )

                sector_rows[code] = {
                    "pass": passed,
                    "sector_name": snapshot["sector_name"],
                    "quality": {
                        "SECTOR_INDEX": {
                            "data_quality": index["data_quality"],
                            "gate_action": index["quality_report"]["gate_action"],
                        },
                        "SECTOR_INVESTOR_FLOW": {
                            "data_quality": flow["data_quality"],
                            "gate_action": flow["quality_report"]["gate_action"],
                        },
                    },
                    "snapshot": snapshot,
                    "readiness": bundle["readiness"],
                    "constraints": bundle["constraints"],
                    "source_capture_ids": {
                        "ka20001": cap["capture_id"],
                        "ka10051": (
                            market_state[market]["aggregate_caps"]["ka10051"]["capture_id"]
                        ),
                    },
                }

            result["markets"][market] = sector_rows
        result["semantic_hash"] = _semantic_hash({
            market: {
                code: {
                    "snapshot": row["snapshot"],
                    "readiness": row["readiness"],
                }
                for code, row in sector_rows.items()
            }
            for market, sector_rows in result["markets"].items()
        })

        if not all(
            row["pass"]
            for sector_rows in result["markets"].values()
            for row in sector_rows.values()
        ):
            result["status"] = "SECTOR_SNAPSHOT_PRODUCTION_REPLAY_FAILED"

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
