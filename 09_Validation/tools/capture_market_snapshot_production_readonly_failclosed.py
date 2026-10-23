"""Fail-closed single-use read-only KOSPI/KOSDAQ snapshot capture for Issue #22.

This candidate creates a new isolated Raw SQLite database and manifest per run.
It does not change Ops configuration or manage Consumer/Adapter processes.
It is intentionally not auto-launched by offline validation.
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
from urllib.parse import urlsplit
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
    CaptureAbortError,
    FailClosedReadOnlyTransport,
    TotalRequestBudget,
    consume_one_use_guard,
)

PRODUCTION_BASE_URL = "https://api.kiwoom.com"
TOKEN_PATH = "/oauth2/token"
_ALLOWED = {"ka90005", "ka20001", "ka10051"}
_SEOUL = ZoneInfo("Asia/Seoul")
MAX_CAPTURE_AGE_SECONDS = 300
MAX_MARKET_REQUESTS = 6
MAX_TOKEN_REQUESTS = 1
MAX_TOTAL_REQUESTS = MAX_MARKET_REQUESTS + MAX_TOKEN_REQUESTS


def validation_resolver(source_endpoint: str, execution_enabled: bool):
    if execution_enabled:
        raise EndpointNotAllowedError("execution must remain disabled")
    if source_endpoint not in _ALLOWED:
        raise EndpointNotAllowedError("endpoint not allowed")
    spec = get_endpoint(source_endpoint)
    if not spec.read_only or spec.verification != "SPEC_VERIFIED":
        raise EndpointNotAllowedError("endpoint must be verified and read-only")
    return replace(spec, enabled=True)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="One-shot fail-closed read-only capture; not run by offline validation."
    )
    p.add_argument("--ack-read-only-production", action="store_true", required=True)
    p.add_argument(
        "--max-total-http-requests", type=int, choices=(7,), default=7,
        help="Hard-coded cap: 1 OAuth token attempt + at most 6 market data attempts.",
    )
    p.add_argument("--guard-path", required=True, help="Must be a fresh unique one-use guard path.")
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
    """Return only bounded market-data evidence, never credentials or raw payloads."""
    out = {
        "endpoint": endpoint,
        "market": market,
        "return_code": payload.get("return_code"),
    }
    if endpoint == "ka90005":
        rows = payload.get("prm_trde_trnsn")
        out["row_count"] = len(rows) if isinstance(rows, list) else None
    elif endpoint == "ka20001":
        for key in ("cur_prc", "pred_pre_sig", "pred_pre", "flu_rt", "upl", "rising", "stdns", "fall", "lst"):
            if key in payload:
                out[key] = payload[key]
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


def _capture_age_seconds(received_at: object, now: datetime) -> float | None:
    if not isinstance(received_at, str) or not received_at:
        return None
    try:
        value = datetime.fromisoformat(received_at)
    except ValueError:
        return None
    if value.tzinfo is None or value.utcoffset() is None:
        return None
    return (now - value.astimezone(timezone.utc)).total_seconds()


async def run(args: argparse.Namespace) -> int:
    if not args.ack_read_only_production:
        raise SystemExit("READ_ONLY_PRODUCTION_ACK_REQUIRED")
    if args.max_total_http_requests != MAX_TOTAL_REQUESTS:
        raise SystemExit("TOTAL_REQUEST_CAP_MUST_BE_7")
    # Fail before creating the one-use guard or outputs. Never print credential values.
    if not os.environ.get("KIWOOM_APP_KEY") or not os.environ.get("KIWOOM_APP_SECRET"):
        raise SystemExit("KIWOOM_CREDENTIALS_MISSING_IN_CURRENT_PROCESS; VALUES_NOT_DISPLAYED")

    run_id = str(uuid4())
    started = datetime.now(timezone.utc)
    stamp = f"{started.strftime('%Y%m%dT%H%M%SZ')}_{run_id[:8]}"
    run_dir = Path("runtime_data") / "validation" / f"issue22_readonly_capture_{stamp}"
    db_path = run_dir / "raw.sqlite3"
    manifest_path = run_dir / "manifest.json"
    guard_path = Path(args.guard_path).resolve(strict=False)
    run_dir_resolved = run_dir.resolve(strict=False)

    if run_dir.exists() or db_path.exists() or manifest_path.exists():
        raise SystemExit("CAPTURE_OUTPUT_PATH_EXISTS_REFUSE_OVERWRITE")
    if guard_path == run_dir_resolved or run_dir_resolved in guard_path.parents:
        raise SystemExit("GUARD_MUST_BE_OUTSIDE_CAPTURE_DIRECTORY")
    if guard_path in {db_path.resolve(strict=False), manifest_path.resolve(strict=False)}:
        raise SystemExit("GUARD_PATH_MUST_BE_DISTINCT")

    # Atomically consume a new guard before initializing DB outputs or making requests.
    guard_evidence = consume_one_use_guard(guard_path, run_id=run_id)
    run_dir.mkdir(parents=True, exist_ok=False)
    date_kst = datetime.now(_SEOUL).strftime("%Y%m%d")

    budget = TotalRequestBudget(MAX_TOTAL_REQUESTS)
    transport = FailClosedReadOnlyTransport(HttpxRestTransport(), budget)
    store = None
    writer: StorageWriter | None = None
    session_created = False
    session_id = f"issue22-readonly-capture-{run_id}"
    captures: list[dict] = []
    failure_reason: str | None = None
    cleanup_errors: list[str] = []
    final_status = "MARKET_SNAPSHOT_PRODUCTION_CAPTURE_INCOMPLETE"

    try:
        store = SQLiteStore.open(db_path)
        store.initialize_schema("04_Core/storage/schema_v0.1.sql")
        store.create_session(
            session_id=session_id,
            gateway_version="0.1.0",
            gateway_commit=None,
            config_hash="issue22-failclosed-readonly-capture-v1",
            host_instance_id=platform.node() or "unknown-host",
        )
        session_created = True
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
            collector_id="issue22-failclosed-readonly-validation",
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
                    capture_reason="ISSUE22_BOUNDED_READ_ONLY_VALIDATION",
                )),
                (market, build_ka20001_request(
                    market=market,
                    capture_reason="ISSUE22_BOUNDED_READ_ONLY_VALIDATION",
                )),
                (market, build_ka10051_request(
                    market=market, basis="amount", stex_tp="1",
                    capture_reason="ISSUE22_BOUNDED_READ_ONLY_VALIDATION",
                )),
            ])

        for market, request in requests:
            item = {
                "market": market,
                "endpoint": request.source_endpoint,
                "request_id": request.request_id,
            }
            try:
                ack = await collector.collect(request)
            except CaptureAbortError as exc:
                item.update({"status": "ABORTED", "error_code": exc.reason_code})
                captures.append(item)
                failure_reason = exc.reason_code
                break
            except Exception as exc:
                # Record only the exception type; never log message/body/headers/secrets.
                code = f"REQUEST_ABORTED_{type(exc).__name__}"
                item.update({"status": "ABORTED", "error_code": code})
                captures.append(item)
                failure_reason = code
                break

            item.update({
                "status": ack.status,
                "capture_id": ack.capture_id,
                "store_sequence": ack.store_sequence,
            })
            if ack.status != "PERSISTED":
                item["error_code"] = str(ack.error_code or "CAPTURE_NOT_PERSISTED")
                captures.append(item)
                failure_reason = "CAPTURE_NOT_PERSISTED"
                break

            row = store.fetch_raw_capture(ack.capture_id)
            if row is None:
                item.update({"status": "ABORTED", "error_code": "PERSISTED_ROW_READBACK_MISSING"})
                captures.append(item)
                failure_reason = "PERSISTED_ROW_READBACK_MISSING"
                break

            http_status = _http_status_from_transport_status(row["transport_status"])
            try:
                payload = json.loads(bytes(row["payload_raw"]).decode("utf-8"))
            except (TypeError, UnicodeDecodeError, json.JSONDecodeError):
                item.update({"status": "ABORTED", "error_code": "PERSISTED_PAYLOAD_INVALID"})
                captures.append(item)
                failure_reason = "PERSISTED_PAYLOAD_INVALID"
                break

            summary = _summary(request.source_endpoint, market, payload)
            received_at = row["received_at"]
            age = _capture_age_seconds(received_at, datetime.now(timezone.utc))
            item.update({
                "http_status": http_status,
                "received_at": received_at,
                "capture_age_seconds": round(age, 3) if age is not None else None,
                "payload_sha256": row["payload_sha256"],
                "payload_size_bytes": row["payload_size_bytes"],
                "summary": summary,
            })
            captures.append(item)

            if http_status != 200:
                failure_reason = "HTTP_STATUS_NOT_200"
                break
            if age is None or age < 0 or age > MAX_CAPTURE_AGE_SECONDS:
                failure_reason = "CAPTURE_FRESHNESS_GATE_FAILED"
                break
            if summary.get("return_code") != 0:
                failure_reason = "PROVIDER_RETURN_CODE_NONZERO"
                break

    except Exception as exc:
        if failure_reason is None:
            failure_reason = f"RUN_ABORTED_{type(exc).__name__}"
    finally:
        if writer is not None:
            try:
                await writer.stop()
            except Exception as exc:
                cleanup_errors.append(f"WRITER_STOP_{type(exc).__name__}")
        try:
            await transport.aclose()
        except Exception as exc:
            cleanup_errors.append(f"TRANSPORT_CLOSE_{type(exc).__name__}")

        # Re-check every persisted record at end-of-capture before finalizing the session.
        final_age_check = datetime.now(timezone.utc)
        for item in captures:
            if item.get("status") != "PERSISTED" or not item.get("received_at"):
                continue
            final_age = _capture_age_seconds(item.get("received_at"), final_age_check)
            item["capture_age_seconds_at_finish"] = (
                round(final_age, 3) if final_age is not None else None
            )
            if final_age is None or final_age < 0 or final_age > MAX_CAPTURE_AGE_SECONDS:
                if failure_reason is None:
                    failure_reason = "CAPTURE_FRESHNESS_GATE_FAILED"

        if store is not None:
            if session_created:
                try:
                    store.finish_session(
                        session_id=session_id,
                        status="CLOSED" if failure_reason is None and not cleanup_errors else "CRASHED",
                        notes=None if failure_reason is None and not cleanup_errors else "Issue22 one-shot capture incomplete",
                    )
                except Exception as exc:
                    cleanup_errors.append(f"SESSION_FINALIZE_{type(exc).__name__}")
            try:
                store.close()
            except Exception as exc:
                cleanup_errors.append(f"STORE_CLOSE_{type(exc).__name__}")

    ok = (
        failure_reason is None
        and not cleanup_errors
        and len(captures) == 6
        and all(
            item.get("status") == "PERSISTED"
            and item.get("http_status") == 200
            and item.get("summary", {}).get("return_code") == 0
            and isinstance(item.get("capture_age_seconds_at_finish"), (int, float))
            and 0 <= item["capture_age_seconds_at_finish"] <= MAX_CAPTURE_AGE_SECONDS
            for item in captures
        )
        and transport.market_attempts == 6
        and transport.token_attempts <= MAX_TOKEN_REQUESTS
        and budget.attempts <= MAX_TOTAL_REQUESTS
    )
    if ok:
        final_status = "MARKET_SNAPSHOT_PRODUCTION_CAPTURE_PASS"

    result = {
        "schema_version": 1,
        "run_id": run_id,
        "status": final_status,
        "environment": "PRODUCTION",
        "read_only": True,
        "execution_enabled": False,
        "orders_authorized": False,
        "session_id": session_id,
        "db_path": str(db_path),
        "manifest_path": str(manifest_path),
        "capture_date_kst": date_kst,
        "started_at_utc": started.isoformat(),
        "finished_at_utc": datetime.now(timezone.utc).isoformat(),
        "max_capture_age_seconds": MAX_CAPTURE_AGE_SECONDS,
        "captures": captures,
        "failure_reason": failure_reason,
        "finalization_errors": cleanup_errors,
        "request_budget": {
            "max_total_http_requests": MAX_TOTAL_REQUESTS,
            "max_market_data_requests": MAX_MARKET_REQUESTS,
            "max_token_requests": MAX_TOKEN_REQUESTS,
            "transport_attempts": budget.attempts,
            "market_data_attempts": transport.market_attempts,
            "token_attempts": transport.token_attempts,
        },
        "one_use_guard": guard_evidence,
        "direct_runtime_auto_promotion": False,
        "consumer_adapter_lifecycle_operations": False,
        "official_config_changed": False,
    }
    try:
        manifest_path.write_text(
            json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
    except Exception as exc:
        print(f"FINALIZATION_ERROR=MANIFEST_WRITE_{type(exc).__name__}")
        print("STATUS=MARKET_SNAPSHOT_PRODUCTION_CAPTURE_INCOMPLETE")
        print(f"DB_PATH={db_path}")
        print("PRODUCTION_REQUESTS_MADE=" + str(budget.attempts))
        return 3

    print(json.dumps({
        "status": final_status,
        "read_only": True,
        "execution_enabled": False,
        "orders_authorized": False,
        "market_data_attempts": transport.market_attempts,
        "token_attempts": transport.token_attempts,
        "total_http_attempts": budget.attempts,
        "captures_persisted": sum(item.get("status") == "PERSISTED" for item in captures),
        "failure_reason": failure_reason,
        "finalization_errors": cleanup_errors,
        "db_path": str(db_path),
        "manifest_path": str(manifest_path),
        "official_config_changed": False,
        "consumer_adapter_lifecycle_operations": False,
    }, ensure_ascii=False, indent=2))
    return 0 if ok else 2


def main() -> int:
    return asyncio.run(run(parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
