"""Bounded Production read-only capture for Market Snapshot source validation.

Captures KOSPI and KOSDAQ from:
- ka90005 PROGRAM_FLOW
- ka20001 MARKET_INDEX_BREADTH
- ka10051 MARKET_INVESTOR_FLOW

Safety:
- read-only endpoints only
- execution_enabled=False
- explicit --ack-read-only-production required
- explicit total HTTP request budget and fresh one-use guard required
- APP KEY / APP SECRET read only from environment
- Raw payloads stay under runtime_data/ by default
"""

from __future__ import annotations

import argparse
import asyncio
import json
import platform
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

from ai_kiwoom_gateway.auth.kiwoom_issuer import KiwoomTokenIssuer
from ai_kiwoom_gateway.auth.token_manager import TokenManager
from ai_kiwoom_gateway.collectors.rest.base import BaseRestCollector
from ai_kiwoom_gateway.collectors.rest.endpoint_registry import get_endpoint
from ai_kiwoom_gateway.collectors.rest.ka10051 import build_ka10051_request
from ai_kiwoom_gateway.collectors.rest.ka20001 import build_ka20001_request
from ai_kiwoom_gateway.collectors.rest.ka90005 import build_ka90005_request
from ai_kiwoom_gateway.config.secrets import EnvironmentSecretProvider
from ai_kiwoom_gateway.errors import EndpointNotAllowedError
from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore
from ai_kiwoom_gateway.storage.writer import StorageWriter
from ai_kiwoom_gateway.transport.httpx_transport import HttpxRestTransport
from production_capture_guard import (
    BudgetedRestTransport,
    TotalRequestBudget,
    consume_one_use_guard,
)

PRODUCTION_BASE_URL = "https://api.kiwoom.com"
TOKEN_PATH = "/oauth2/token"
_ALLOWED = {"ka90005", "ka20001", "ka10051"}
_SEOUL = ZoneInfo("Asia/Seoul")


def validation_resolver(source_endpoint: str, execution_enabled: bool):
    if execution_enabled:
        raise EndpointNotAllowedError("execution must remain disabled")
    if source_endpoint not in _ALLOWED:
        raise EndpointNotAllowedError(f"endpoint not allowed: {source_endpoint}")
    spec = get_endpoint(source_endpoint)
    if not spec.read_only:
        raise EndpointNotAllowedError(f"{source_endpoint} is not read-only")
    if spec.verification != "SPEC_VERIFIED":
        raise EndpointNotAllowedError(
            f"{source_endpoint} must be SPEC_VERIFIED, got {spec.verification}"
        )
    return replace(spec, enabled=True)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--db")
    p.add_argument("--manifest")
    p.add_argument("--ack-read-only-production", action="store_true")
    p.add_argument(
        "--max-total-http-requests",
        type=int,
        required=True,
        help="Hard cap counting OAuth and every market-data transport attempt.",
    )
    p.add_argument(
        "--guard-path",
        required=True,
        help="Path for a new one-use .consumed guard; existing paths are refused.",
    )
    return p.parse_args()


def _http_status_from_transport_status(value: str | None) -> int | None:
    if not isinstance(value, str) or not value.startswith("HTTP_"):
        return None
    try:
        status = int(value[5:])
    except ValueError:
        return None
    return status if 100 <= status <= 599 else None


def _summary(endpoint: str, market: str, payload: dict) -> dict:
    out = {
        "endpoint": endpoint,
        "market": market,
        "return_code": payload.get("return_code"),
        "return_msg": payload.get("return_msg"),
    }
    if endpoint == "ka90005":
        rows = payload.get("prm_trde_trnsn")
        out["row_count"] = len(rows) if isinstance(rows, list) else None
    elif endpoint == "ka20001":
        for key in (
            "cur_prc", "pred_pre_sig", "pred_pre", "flu_rt",
            "trde_frmatn_stk_num", "upl", "rising", "stdns", "fall", "lst",
        ):
            out[key] = payload.get(key)
    elif endpoint == "ka10051":
        rows = payload.get("inds_netprps")
        out["row_count"] = len(rows) if isinstance(rows, list) else None
        if isinstance(rows, list):
            aggregate_code = "001" if market == "KOSPI" else "101"
            aggregate = [
                row for row in rows
                if isinstance(row, dict) and str(row.get("inds_cd")) == aggregate_code
            ]
            if len(aggregate) == 1:
                row = aggregate[0]
                out["aggregate_code"] = row.get("inds_cd")
                out["aggregate_name"] = row.get("inds_nm")
                out["aggregate_flow_native"] = {
                    "foreign": row.get("frgnr_netprps"),
                    "institution": row.get("orgn_netprps"),
                    "individual": row.get("ind_netprps"),
                }
    return out


async def run(args: argparse.Namespace) -> int:
    if not args.ack_read_only_production:
        raise SystemExit(
            "production validation requires --ack-read-only-production"
        )

    # Validate the cap before consuming a guard or opening any output.
    budget = TotalRequestBudget(args.max_total_http_requests)

    run_id = str(uuid4())
    now = datetime.now(timezone.utc)
    stamp = f"{now.strftime('%Y%m%dT%H%M%SZ')}_{run_id[:8]}"
    run_dir = Path("runtime_data") / "validation" / f"market_snapshot_production_{stamp}"
    db_path = Path(args.db) if args.db else run_dir / "raw.sqlite3"
    manifest_path = Path(args.manifest) if args.manifest else run_dir / "manifest.json"

    # Fail before consuming the guard if any output path already exists.
    if run_dir.exists() or db_path.exists() or manifest_path.exists():
        raise SystemExit("capture output path already exists; refusing overwrite")
    if db_path.resolve(strict=False) == manifest_path.resolve(strict=False):
        raise SystemExit("database and manifest paths must be distinct")

    guard_path = Path(args.guard_path)
    guard_resolved = guard_path.resolve(strict=False)
    run_resolved = run_dir.resolve(strict=False)
    if guard_resolved == run_resolved or run_resolved in guard_resolved.parents:
        raise SystemExit("guard path must be outside the capture output directory")
    if guard_resolved in {
        db_path.resolve(strict=False),
        manifest_path.resolve(strict=False),
    }:
        raise SystemExit("guard path must be distinct from database and manifest paths")

    # Guard is consumed before output initialization or any network I/O.
    consume_one_use_guard(
        guard_path,
        run_id=run_id,
        max_requests=args.max_total_http_requests,
    )

    run_dir.mkdir(parents=True, exist_ok=False)
    date_kst = datetime.now(_SEOUL).strftime("%Y%m%d")

    transport = BudgetedRestTransport(HttpxRestTransport(), budget)
    store = SQLiteStore.open(db_path)
    writer: StorageWriter | None = None
    captures: list[dict] = []
    try:
        store.initialize_schema("04_Core/storage/schema_v0.1.sql")
        session_id = f"market-snapshot-production-{run_id}"
        store.create_session(
            session_id=session_id,
            gateway_version="0.1.0",
            gateway_commit=None,
            config_hash="market-snapshot-production-validation-v0.1",
            host_instance_id=platform.node() or "unknown-host",
        )
        secrets = EnvironmentSecretProvider(
            app_key_env="KIWOOM_APP_KEY",
            app_secret_env="KIWOOM_APP_SECRET",
        )
        issuer = KiwoomTokenIssuer(
            base_url=PRODUCTION_BASE_URL,
            token_path=TOKEN_PATH,
            transport=transport,
            secrets=secrets,
            timeout_sec=10,
        )
        token_manager = TokenManager(issuer, refresh_safety_margin_sec=300)
        allocator = StoreSequenceAllocator(store.connection, range_size=100)
        writer = StorageWriter(store, allocator)
        await writer.start()
        collector = BaseRestCollector(
            base_url=PRODUCTION_BASE_URL,
            collector_id="market-snapshot-production-readonly-validation",
            session_id=session_id,
            timeout_sec=10,
            token_manager=token_manager,
            transport=transport,
            storage_writer=writer,
            endpoint_resolver=validation_resolver,
            execution_enabled=False,
        )

        requests = []
        for market in ("KOSPI", "KOSDAQ"):
            requests.extend([
                (market, build_ka90005_request(
                    date=date_kst, market=market, stex_tp="1",
                    amt_qty_tp="1", min_tic_tp="1",
                    capture_reason="MARKET_SNAPSHOT_PRODUCTION_VALIDATION",
                )),
                (market, build_ka20001_request(
                    market=market,
                    capture_reason="MARKET_SNAPSHOT_PRODUCTION_VALIDATION",
                )),
                (market, build_ka10051_request(
                    market=market, basis="amount", stex_tp="1",
                    capture_reason="MARKET_SNAPSHOT_PRODUCTION_VALIDATION",
                )),
            ])

        for market, request in requests:
            ack = await collector.collect(request)
            item = {
                "market": market,
                "endpoint": request.source_endpoint,
                "status": ack.status,
                "capture_id": ack.capture_id,
                "store_sequence": ack.store_sequence,
            }
            if ack.status != "PERSISTED":
                item["error_code"] = ack.error_code
                captures.append(item)
                continue
            row = store.fetch_raw_capture(ack.capture_id)
            if row is None:
                raise RuntimeError("persisted capture could not be read back")
            payload = json.loads(bytes(row["payload_raw"]).decode("utf-8"))
            http_status = _http_status_from_transport_status(row["transport_status"])
            item.update({
                "http_status": http_status,
                "received_at": row["received_at"],
                "payload_sha256": row["payload_sha256"],
                "payload_size_bytes": row["payload_size_bytes"],
                "request_context": json.loads(row["request_context_json"]),
                "summary": _summary(request.source_endpoint, market, payload),
            })
            captures.append(item)
        ok = len(captures) == 6 and all(
            item["status"] == "PERSISTED"
            and item.get("http_status") == 200
            and item.get("summary", {}).get("return_code") == 0
            for item in captures
        )
        result = {
            "status": (
                "MARKET_SNAPSHOT_PRODUCTION_CAPTURE_PASS"
                if ok else "MARKET_SNAPSHOT_PRODUCTION_CAPTURE_INCOMPLETE"
            ),
            "environment": "PRODUCTION",
            "read_only": True,
            "execution_enabled": False,
            "session_id": session_id,
            "db_path": str(db_path),
            "capture_date_kst": date_kst,
            "captures": captures,
            "request_budget": {
                "max_total_http_requests": budget.max_requests,
                "transport_attempts": budget.attempts,
            },
            "direct_runtime_auto_promotion": False,
        }
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(
            json.dumps(result, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(json.dumps({"manifest": str(manifest_path), **result}, ensure_ascii=False, indent=2))
        return 0 if ok else 2
    finally:
        if writer is not None:
            await writer.stop()
        store.close()
        await transport.aclose()


def main() -> int:
    return asyncio.run(run(parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
