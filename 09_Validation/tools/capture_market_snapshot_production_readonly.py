"""Bounded Production read-only capture for Market Snapshot source validation.

Captures KOSPI and KOSDAQ from:
- ka90005 PROGRAM_FLOW
- ka20001 MARKET_INDEX_BREADTH
- ka10051 MARKET_INVESTOR_FLOW

Safety:
- read-only endpoints only
- execution_enabled=False
- explicit --ack-read-only-production required
- Environment credentials remain the default; Windows Credential Manager is explicit opt-in with no fallback
- Raw payloads stay under runtime_data/ by default
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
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
from ai_kiwoom_gateway.errors import EndpointNotAllowedError
from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore
from ai_kiwoom_gateway.storage.writer import StorageWriter
from ai_kiwoom_gateway.transport.httpx_transport import HttpxRestTransport
from ai_kiwoom_gateway.validation.secret_provider_selection import (
    add_secret_provider_argument,
    create_secret_provider,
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


_DEDICATED_PRODUCTION_DATABASE = Path(
    r"D:\chatgpr\GatewayStorage\AI-Kiwoom-Gateway\v0.1\storage_raw.sqlite3"
)


def _reject_dedicated_production_database(db_path: Path) -> None:
    """Reject the dedicated production DB before validation tools create/open it.

    These one-shot validation captures own a disposable validation DB. They
    must never be pointed at the Storage Host's dedicated production database.
    """
    candidate = Path(os.path.abspath(os.fspath(db_path)))
    protected = _DEDICATED_PRODUCTION_DATABASE

    if os.path.normcase(os.path.normpath(str(candidate))) == os.path.normcase(
        os.path.normpath(str(protected))
    ):
        raise SystemExit(
            "refusing dedicated production Storage DB; use a separate validation DB"
        )

    try:
        if candidate.parent.exists():
            resolved_candidate = candidate.parent.resolve(strict=True) / candidate.name
            resolved_protected = protected.parent.resolve(strict=False) / protected.name
            if os.path.normcase(os.path.normpath(str(resolved_candidate))) == os.path.normcase(
                os.path.normpath(str(resolved_protected))
            ):
                raise SystemExit(
                    "refusing dedicated production Storage DB through a resolved path alias"
                )
    except (OSError, RuntimeError):
        raise SystemExit("cannot safely resolve validation DB path; refusing to continue")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--db")
    p.add_argument("--manifest")
    p.add_argument("--ack-read-only-production", action="store_true")
    add_secret_provider_argument(p)
    return p.parse_args()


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

    # Constructing the provider does not retrieve credentials. Actual credential
    # reads occur only when the issuer requests app key/secret after explicit ack.

    now = datetime.now(timezone.utc)
    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    run_dir = Path("runtime_data") / "validation" / f"market_snapshot_production_{stamp}"
    db_path = Path(args.db) if args.db else run_dir / "raw.sqlite3"
    _reject_dedicated_production_database(db_path)
    run_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = Path(args.manifest) if args.manifest else run_dir / "manifest.json"
    date_kst = datetime.now(_SEOUL).strftime("%Y%m%d")

    secrets = create_secret_provider(args.secret_provider)
    transport = HttpxRestTransport()
    store = SQLiteStore.open(db_path)
    writer: StorageWriter | None = None
    captures: list[dict] = []
    try:
        store.initialize_schema("04_Core/storage/schema_v0.1.sql")
        session_id = f"market-snapshot-production-{uuid4()}"
        store.create_session(
            session_id=session_id,
            gateway_version="0.1.0",
            gateway_commit=None,
            config_hash="market-snapshot-production-validation-v0.1",
            host_instance_id=platform.node() or "unknown-host",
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
            item.update({
                "received_at": row["received_at"],
                "payload_sha256": row["payload_sha256"],
                "payload_size_bytes": row["payload_size_bytes"],
                "request_context": json.loads(row["request_context_json"]),
                "summary": _summary(request.source_endpoint, market, payload),
            })
            captures.append(item)
        ok = len(captures) == 6 and all(
            item["status"] == "PERSISTED"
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
            "direct_runtime_auto_promotion": False,
        }
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(
            json.dumps(result, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        store.finish_session(
            session_id=session_id,
            status="CLOSED",
            notes=(
                "capture completed successfully"
                if ok
                else "capture incomplete; one or more read-only collectors did not persist valid payloads"
            ),
        )
        print(json.dumps({"manifest": str(manifest_path), **result}, ensure_ascii=False, indent=2))
        return 0 if ok else 2
    except BaseException as exc:
        if "session_id" in locals():
            try:
                store.finish_session(
                    session_id=session_id,
                    status="CRASHED",
                    notes=f"{type(exc).__name__}: capture failed before successful completion",
                )
            except Exception:
                pass
        raise
    finally:
        if writer is not None:
            await writer.stop()
        store.close()
        await transport.aclose()


def main() -> int:
    return asyncio.run(run(parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
