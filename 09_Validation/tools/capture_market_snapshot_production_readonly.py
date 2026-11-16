"""Bounded Production read-only capture for Market Snapshot source validation.

Captures KOSPI and KOSDAQ from:
- ka90005 PROGRAM_FLOW
- ka20001 MARKET_INDEX_BREADTH
- ka10051 MARKET_INVESTOR_FLOW

Safety:
- read-only endpoints only
- execution_enabled=False
- explicit --ack-read-only-production required
- explicit local credential provider; no fallback
- Writer and Consumer bind to the same validated canonical operational root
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
from ai_kiwoom_gateway.config.secrets import (
    EnvironmentSecretProvider,
    WindowsCredentialManagerSecretProvider,
)
from ai_kiwoom_gateway.errors import EndpointNotAllowedError
from ai_kiwoom_gateway.storage.db_path import (
    CANONICAL_DB_RELATIVE_PATH,
    resolve_operational_db_path,
)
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


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument(
        "--operational-data-root",
        required=True,
        help="Explicit canonical Gateway checkout root containing the shared Raw DB.",
    )
    p.add_argument(
        "--db",
        default=CANONICAL_DB_RELATIVE_PATH,
        help="The one approved repository-relative Raw DB path.",
    )
    p.add_argument(
        "--manifest",
        help="Optional manifest filename inside the new RunRoot (not an arbitrary path).",
    )
    p.add_argument(
        "--credential-provider",
        required=True,
        choices=("environment", "windows-credential-manager"),
        help="Explicit local credential source; no automatic fallback is performed.",
    )
    p.add_argument("--ack-read-only-production", action="store_true")
    return p.parse_args()





_REQUIRED_CAPTURE_SESSION_COLUMNS = {
    "session_id", "started_at", "gateway_version", "gateway_commit",
    "config_hash", "host_instance_id", "status", "ended_at", "notes",
}
_REQUIRED_RAW_CAPTURE_COLUMNS = {
    "capture_id", "store_sequence", "session_id", "collector_id",
    "collector_sequence", "source", "source_channel", "source_endpoint",
    "transport", "capture_type", "asset_class", "market", "symbol",
    "request_id", "subscription_id", "source_time_raw", "source_time",
    "source_time_quality", "received_at", "capture_completed_at",
    "capture_fidelity", "request_context_json", "payload_encoding",
    "payload_raw", "payload_sha256", "payload_size_bytes", "transport_status",
    "validation_json", "metadata_json", "created_at",
}


def _require_existing_raw_schema(store: SQLiteStore) -> None:
    """Check required v0.1 tables/columns without running DDL or schema creation."""
    expected = {
        "schema_meta": {"key", "value"},
        "sequence_allocator": {"name", "next_value"},
        "capture_session": _REQUIRED_CAPTURE_SESSION_COLUMNS,
        "raw_capture": _REQUIRED_RAW_CAPTURE_COLUMNS,
    }
    available = {
        str(row["name"])
        for row in store.connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
    }
    missing_tables = set(expected) - available
    if missing_tables:
        raise RuntimeError(
            "existing Raw DB schema is incomplete; missing tables: "
            + ", ".join(sorted(missing_tables))
        )
    for table, required_columns in expected.items():
        actual_columns = {
            str(row["name"])
            for row in store.connection.execute(f"PRAGMA table_info({table})").fetchall()
        }
        missing_columns = required_columns - actual_columns
        if missing_columns:
            raise RuntimeError(
                f"existing Raw DB table {table} is incomplete; missing columns: "
                + ", ".join(sorted(missing_columns))
            )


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

    try:
        db_path = resolve_operational_db_path(args.db, args.operational_data_root)
        operational_root = db_path.parents[2]
    except (OSError, ValueError) as exc:
        raise SystemExit(f"invalid operational DB root/path: {exc}") from exc
    if not db_path.is_file():
        raise SystemExit(
            "approved operational Raw DB must already exist; refusing implicit DB creation"
        )

    if args.credential_provider == "windows-credential-manager":
        secrets = WindowsCredentialManagerSecretProvider()
    else:
        secrets = EnvironmentSecretProvider(
            app_key_env="KIWOOM_APP_KEY",
            app_secret_env="KIWOOM_APP_SECRET",
        )
    # Credential availability is checked before filesystem and SQLite side effects.
    secrets.get_app_key()
    secrets.get_app_secret()

    now = datetime.now(timezone.utc)
    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    run_dir = operational_root / "runtime_data" / "validation" / f"market_snapshot_production_{stamp}"
    if run_dir.exists():
        raise SystemExit("unique production RunRoot already exists; refusing reuse")
    if args.manifest:
        manifest_name = Path(args.manifest)
        if manifest_name.is_absolute() or len(manifest_name.parts) != 1 or manifest_name.name in {".", ".."}:
            raise SystemExit("--manifest must be a filename inside the unique RunRoot")
        manifest_path = run_dir / manifest_name.name
    else:
        manifest_path = run_dir / "manifest.json"
    date_kst = datetime.now(_SEOUL).strftime("%Y%m%d")

    # Open only an existing DB; validate it before creating a new RunRoot.
    store = SQLiteStore.open(db_path, require_existing=True)
    transport: HttpxRestTransport | None = None
    database_identity: dict[str, str] | None = None
    writer: StorageWriter | None = None
    captures: list[dict] = []
    try:
        database_identity = store.main_database_identity()
        _require_existing_raw_schema(store)
        run_dir.mkdir(parents=True, exist_ok=False)
        transport = HttpxRestTransport()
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
            "operational_data_root": str(operational_root),
            "db_path": str(db_path.resolve(strict=True)),
            "database_identity": database_identity,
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
        # Mark sessions as failed when initialization progressed far enough to
        # create one; preserve the original exception if finalization also fails.
        if "session_id" in locals():
            try:
                store.finish_session(
                    session_id=session_id,
                    status="CRASHED",
                    notes=f"{type(exc).__name__}: capture failed before successful completion",
                )
            except Exception:
                # Do not mask the original capture/finalization exception.
                pass
        raise
    finally:
        if writer is not None:
            await writer.stop()
        store.close()
        if transport is not None:
            await transport.aclose()


def main() -> int:
    return asyncio.run(run(parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
