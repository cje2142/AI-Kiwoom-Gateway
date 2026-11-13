"""Isolated diagnostic capture using bounded, read-only Kiwoom market endpoints.

This is deliberately separate from the canonical operational Raw DB path.
It writes only to a unique scratch DB beneath this checkout's
runtime_data/diagnostic_capture directory. It does not establish operational
Gate A/B evidence and must never be promoted automatically.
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
from ai_kiwoom_gateway.config.secrets import WindowsCredentialManagerSecretProvider
from ai_kiwoom_gateway.errors import EndpointNotAllowedError
from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore
from ai_kiwoom_gateway.storage.writer import StorageWriter
from ai_kiwoom_gateway.transport.httpx_transport import HttpxRestTransport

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


def isolated_paths(repo_root: Path, stamp: str) -> tuple[Path, Path]:
    """Return a unique scratch DB and manifest path confined to this checkout."""
    root = repo_root.resolve(strict=True)
    if not (root / ".git").exists():
        raise ValueError("isolated capture must run from a Git checkout")
    if not (root / "04_Core/storage/schema_v0.1.sql").is_file():
        raise ValueError("Gateway schema marker is missing")

    run_dir = root / "runtime_data" / "diagnostic_capture" / stamp
    db_path = run_dir / "market_raw.sqlite3"
    canonical = root / "runtime_data" / "market_capture" / "market_raw.sqlite3"

    resolved_run = run_dir.resolve(strict=False)
    resolved_db = db_path.resolve(strict=False)
    if resolved_db == canonical.resolve(strict=False):
        raise ValueError("isolated DB must not equal the canonical operational DB")
    if os.path.commonpath((str(root), str(resolved_run))) != str(root):
        raise ValueError("diagnostic run directory escapes the candidate checkout")
    if os.path.commonpath((str(root), str(resolved_db))) != str(root):
        raise ValueError("diagnostic DB escapes the candidate checkout")
    if run_dir.exists() or db_path.exists():
        raise FileExistsError("diagnostic run path already exists; refusing reuse")
    return db_path, run_dir / "manifest.json"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Bounded isolated diagnostic capture; never writes the operational Raw DB."
    )
    parser.add_argument(
        "--ack-live-read-only-market-data",
        action="store_true",
        help="Acknowledge one OAuth token request and up to six read-only market-data GETs.",
    )
    return parser.parse_args()


def _summary(endpoint: str, market: str, payload: dict) -> dict:
    result = {
        "endpoint": endpoint,
        "market": market,
        "return_code": payload.get("return_code"),
        "return_msg": payload.get("return_msg"),
    }
    if endpoint == "ka90005":
        rows = payload.get("prm_trde_trnsn")
        result["row_count"] = len(rows) if isinstance(rows, list) else None
    elif endpoint == "ka20001":
        for key in (
            "cur_prc", "pred_pre_sig", "pred_pre", "flu_rt",
            "trde_frmatn_stk_num", "upl", "rising", "stdns", "fall", "lst",
        ):
            result[key] = payload.get(key)
    elif endpoint == "ka10051":
        rows = payload.get("inds_netprps")
        result["row_count"] = len(rows) if isinstance(rows, list) else None
        if isinstance(rows, list):
            aggregate_code = "001" if market == "KOSPI" else "101"
            aggregate = [
                row for row in rows
                if isinstance(row, dict) and str(row.get("inds_cd")) == aggregate_code
            ]
            if len(aggregate) == 1:
                row = aggregate[0]
                result["aggregate_code"] = row.get("inds_cd")
                result["aggregate_name"] = row.get("inds_nm")
                result["aggregate_flow_native"] = {
                    "foreign": row.get("frgnr_netprps"),
                    "institution": row.get("orgn_netprps"),
                    "individual": row.get("ind_netprps"),
                }
    return result


async def run(args: argparse.Namespace) -> int:
    if not args.ack_live_read_only_market_data:
        raise SystemExit(
            "refusing live requests: pass --ack-live-read-only-market-data explicitly"
        )
    if os.name != "nt":
        raise SystemExit("Windows Credential Manager provider requires Windows")

    secrets = WindowsCredentialManagerSecretProvider()
    # Credential preflight precedes all filesystem and SQLite side effects.
    secrets.get_app_key()
    secrets.get_app_secret()

    repo_root = Path(__file__).resolve().parents[2]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    db_path, manifest_path = isolated_paths(repo_root, stamp)
    db_path.parent.mkdir(parents=True, exist_ok=False)

    transport = HttpxRestTransport()
    store = SQLiteStore.open(db_path)
    writer: StorageWriter | None = None
    captures: list[dict] = []
    session_id = f"isolated-diagnostic-{uuid4()}"
    try:
        schema_path = repo_root / "04_Core/storage/schema_v0.1.sql"
        store.initialize_schema(str(schema_path))
        store.create_session(
            session_id=session_id,
            gateway_version="0.1.0",
            gateway_commit=None,
            config_hash="isolated-readonly-diagnostic-capture-v0.1",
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
            collector_id="isolated-market-snapshot-diagnostic",
            session_id=session_id,
            timeout_sec=10,
            token_manager=token_manager,
            transport=transport,
            storage_writer=writer,
            endpoint_resolver=validation_resolver,
            execution_enabled=False,
        )

        date_kst = datetime.now(_SEOUL).strftime("%Y%m%d")
        requests = []
        for market in ("KOSPI", "KOSDAQ"):
            requests.extend([
                (market, build_ka90005_request(
                    date=date_kst, market=market, stex_tp="1",
                    amt_qty_tp="1", min_tic_tp="1",
                    capture_reason="ISOLATED_DIAGNOSTIC_CAPTURE",
                )),
                (market, build_ka20001_request(
                    market=market,
                    capture_reason="ISOLATED_DIAGNOSTIC_CAPTURE",
                )),
                (market, build_ka10051_request(
                    market=market, basis="amount", stex_tp="1",
                    capture_reason="ISOLATED_DIAGNOSTIC_CAPTURE",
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
            if ack.status == "PERSISTED":
                row = store.fetch_raw_capture(ack.capture_id)
                if row is None:
                    raise RuntimeError("persisted diagnostic capture could not be read back")
                payload = json.loads(bytes(row["payload_raw"]).decode("utf-8"))
                item.update({
                    "received_at": row["received_at"],
                    "payload_sha256": row["payload_sha256"],
                    "payload_size_bytes": row["payload_size_bytes"],
                    "summary": _summary(request.source_endpoint, market, payload),
                })
            else:
                item["error_code"] = ack.error_code
            captures.append(item)

        ok = len(captures) == 6 and all(
            item["status"] == "PERSISTED"
            and item.get("summary", {}).get("return_code") == 0
            for item in captures
        )
        result = {
            "status": (
                "ISOLATED_DIAGNOSTIC_CAPTURE_PASS"
                if ok else "ISOLATED_DIAGNOSTIC_CAPTURE_INCOMPLETE"
            ),
            "environment": "PRODUCTION_READ_ONLY_DIAGNOSTIC",
            "read_only": True,
            "execution_enabled": False,
            "operational_gates_bypassed": ["A", "B"],
            "operational_gate_status_unchanged": True,
            "session_id": session_id,
            "db_path": str(db_path),
            "capture_date_kst": date_kst,
            "captures": captures,
            "direct_runtime_auto_promotion": False,
            "canonical_operational_db_touched": False,
        }
        manifest_path.write_text(
            json.dumps(result, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        store.finish_session(
            session_id=session_id,
            status="CLOSED",
            notes=(
                "isolated diagnostic capture completed"
                if ok else "isolated diagnostic capture incomplete"
            ),
        )
        print(json.dumps({"manifest": str(manifest_path), **result}, ensure_ascii=False, indent=2))
        return 0 if ok else 2
    except BaseException as exc:
        try:
            store.finish_session(
                session_id=session_id,
                status="CRASHED",
                notes=f"{type(exc).__name__}: isolated diagnostic capture failed",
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
