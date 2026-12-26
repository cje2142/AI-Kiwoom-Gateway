"""One-shot ka90005 demo Raw capture through AI-Kiwoom-Gateway.

This validation tool deliberately bypasses the default disabled endpoint state
only for ka90005 in the Kiwoom demo environment. It never enables execution.
"""

from __future__ import annotations

import os
import argparse
import asyncio
import json
import platform
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

_DEDICATED_PRODUCTION_DATABASE = Path("D:\\chatgpr\\GatewayStorage\\AI-Kiwoom-Gateway\\v0.1\\storage_raw.sqlite3")


def _reject_dedicated_production_database(db_path: Path) -> None:
    candidate = Path(os.path.normcase(os.path.normpath(os.path.abspath(str(db_path)))))
    protected = Path(
        os.path.normcase(
            os.path.normpath(os.path.abspath(str(_DEDICATED_PRODUCTION_DATABASE)))
        )
    )
    if candidate == protected:
        raise SystemExit(
            "demo validation DB cannot target the dedicated production Storage DB"
        )
    if candidate.parent.exists():
        try:
            resolved_parent = candidate.parent.resolve(strict=True)
            resolved_protected_parent = _DEDICATED_PRODUCTION_DATABASE.parent.resolve(
                strict=True
            )
        except (OSError, RuntimeError) as exc:
            raise SystemExit(
                "cannot safely resolve demo validation DB parent; refusing open"
            ) from exc
        if os.path.normcase(str(resolved_parent)) == os.path.normcase(
            str(resolved_protected_parent)
        ):
            raise SystemExit(
                "demo validation DB cannot target the dedicated production Storage DB"
            )
from uuid import uuid4

from ai_kiwoom_gateway.auth.kiwoom_issuer import KiwoomTokenIssuer
from ai_kiwoom_gateway.auth.token_manager import TokenManager
from ai_kiwoom_gateway.collectors.rest.base import BaseRestCollector
from ai_kiwoom_gateway.collectors.rest.endpoint_registry import get_endpoint
from ai_kiwoom_gateway.collectors.rest.ka90005 import build_ka90005_request
from ai_kiwoom_gateway.collectors.rest.models import EndpointSpec
from ai_kiwoom_gateway.config.secrets import EnvironmentSecretProvider
from ai_kiwoom_gateway.errors import EndpointNotAllowedError
from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator
from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore
from ai_kiwoom_gateway.storage.writer import StorageWriter
from ai_kiwoom_gateway.transport.httpx_transport import HttpxRestTransport


MOCK_BASE_URL = "https://mockapi.kiwoom.com"
TOKEN_PATH = "/oauth2/token"


def validation_resolver(
    source_endpoint: str,
    execution_enabled: bool,
) -> EndpointSpec:
    if execution_enabled:
        raise EndpointNotAllowedError("execution must remain disabled")
    if source_endpoint != "ka90005":
        raise EndpointNotAllowedError(
            f"validation tool only permits ka90005, got {source_endpoint}"
        )

    spec = get_endpoint(source_endpoint)
    if not spec.read_only:
        raise EndpointNotAllowedError("ka90005 is not marked read-only")
    if spec.verification != "SPEC_VERIFIED":
        raise EndpointNotAllowedError(
            f"ka90005 must be SPEC_VERIFIED, got {spec.verification}"
        )
    if spec.http_path != "/api/dostk/mrkcond":
        raise EndpointNotAllowedError("ka90005 path mismatch")

    return replace(spec, enabled=True)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Capture one ka90005 demo Raw response through the Gateway."
    )
    parser.add_argument("--date", required=True, help="YYYYMMDD")
    parser.add_argument(
        "--market",
        choices=("KOSPI", "KOSDAQ"),
        default="KOSPI",
    )
    parser.add_argument(
        "--exchange",
        choices=("KRX", "NXT", "ALL"),
        default="KRX",
    )
    parser.add_argument(
        "--basis",
        choices=("amount", "quantity"),
        default="amount",
    )
    parser.add_argument(
        "--interval",
        choices=("tick", "minute"),
        default="minute",
    )
    parser.add_argument(
        "--db",
        default=None,
        help="Optional SQLite output path.",
    )
    return parser.parse_args()


def _map_exchange(value: str) -> str:
    return {"KRX": "1", "NXT": "2", "ALL": "3"}[value]


def _map_basis(value: str) -> str:
    return {"amount": "1", "quantity": "2"}[value]


def _map_interval(value: str) -> str:
    return {"tick": "0", "minute": "1"}[value]


async def run(args: argparse.Namespace) -> int:
    now = datetime.now(timezone.utc)
    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    db_path = (
        Path(args.db)
        if args.db
        else Path("runtime_data")
        / "validation"
        / f"ka90005_demo_{stamp}.sqlite3"
    )
    _reject_dedicated_production_database(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    transport = HttpxRestTransport()
    store = SQLiteStore.open(db_path)
    writer: StorageWriter | None = None

    try:
        store.initialize_schema("04_Core/storage/schema_v0.1.sql")

        session_id = f"ka90005-demo-{uuid4()}"
        store.create_session(
            session_id=session_id,
            gateway_version="0.1.0",
            gateway_commit=None,
            config_hash="ka90005-demo-validation-v0.1",
            host_instance_id=platform.node() or "unknown-host",
        )

        secrets = EnvironmentSecretProvider(
            app_key_env="APP_KEY_MOCK",
            app_secret_env="APP_SECRET_MOCK",
        )
        issuer = KiwoomTokenIssuer(
            base_url=MOCK_BASE_URL,
            token_path=TOKEN_PATH,
            transport=transport,
            secrets=secrets,
            timeout_sec=10,
        )
        token_manager = TokenManager(
            issuer,
            refresh_safety_margin_sec=300,
        )

        allocator = StoreSequenceAllocator(
            store.connection,
            range_size=100,
        )
        writer = StorageWriter(store, allocator)
        await writer.start()

        collector = BaseRestCollector(
            base_url=MOCK_BASE_URL,
            collector_id="kiwoom-rest-ka90005-demo-validation",
            session_id=session_id,
            timeout_sec=10,
            token_manager=token_manager,
            transport=transport,
            storage_writer=writer,
            endpoint_resolver=validation_resolver,
            execution_enabled=False,
        )

        request = build_ka90005_request(
            date=args.date,
            market=args.market,
            stex_tp=_map_exchange(args.exchange),
            amt_qty_tp=_map_basis(args.basis),
            min_tic_tp=_map_interval(args.interval),
            capture_reason="MOCK_DIRECT_RUNTIME_VALIDATION",
        )

        ack = await collector.collect(request)
        if ack.status != "PERSISTED":
            print(
                json.dumps(
                    {
                        "status": ack.status,
                        "capture_id": ack.capture_id,
                        "store_sequence": ack.store_sequence,
                        "error_code": ack.error_code,
                    },
                    ensure_ascii=False,
                )
            )
            return 2

        row = store.fetch_raw_capture(ack.capture_id)
        if row is None:
            raise RuntimeError("persisted capture could not be read back")

        raw = bytes(row["payload_raw"])
        payload = json.loads(raw.decode("utf-8"))
        rows = payload.get("prm_trde_trnsn")
        if not isinstance(rows, list):
            raise RuntimeError("response root prm_trde_trnsn is missing or invalid")

        observed_double_sign: set[str] = set()
        for item in rows:
            if not isinstance(item, dict):
                continue
            for key, value in item.items():
                if isinstance(value, str) and value.startswith("--"):
                    observed_double_sign.add(key)

        summary = {
            "status": "PERSISTED",
            "capture_id": ack.capture_id,
            "store_sequence": ack.store_sequence,
            "db_path": str(db_path),
            "source_endpoint": row["source_endpoint"],
            "payload_sha256": row["payload_sha256"],
            "payload_size_bytes": row["payload_size_bytes"],
            "response_root": "prm_trde_trnsn",
            "row_count": len(rows),
            "return_code": payload.get("return_code"),
            "return_msg": payload.get("return_msg"),
            "observed_double_sign_fields": sorted(observed_double_sign),
            "source_time_note": (
                "demo cntr_tm is not treated as wall-clock freshness evidence"
            ),
        }
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0
    finally:
        if writer is not None:
            await writer.stop()
        store.close()
        await transport.aclose()


def main() -> int:
    return asyncio.run(run(parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
