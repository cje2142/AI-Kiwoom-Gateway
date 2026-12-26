"""One-shot ka90005 production read-only Raw capture.

Safety boundary:
- production REST endpoint only
- ka90005 only
- read-only endpoint verification required
- execution_enabled is permanently False
- explicit --ack-read-only-production flag required
- secrets are read only from KIWOOM_APP_KEY / KIWOOM_APP_SECRET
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


PRODUCTION_BASE_URL = "https://api.kiwoom.com"
TOKEN_PATH = "/oauth2/token"


def validation_resolver(
    source_endpoint: str,
    execution_enabled: bool,
) -> EndpointSpec:
    if execution_enabled:
        raise EndpointNotAllowedError("execution must remain disabled")
    if source_endpoint != "ka90005":
        raise EndpointNotAllowedError(
            f"production validation tool only permits ka90005, got {source_endpoint}"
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
    parser = argparse.ArgumentParser(
        description="Capture one production ka90005 Raw response in read-only mode."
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
    parser.add_argument(
        "--ack-read-only-production",
        action="store_true",
        help=(
            "Required acknowledgement that this performs a production "
            "read-only market-data request and does not enable execution."
        ),
    )
    return parser.parse_args()


def _map_exchange(value: str) -> str:
    return {"KRX": "1", "NXT": "2", "ALL": "3"}[value]


def _map_basis(value: str) -> str:
    return {"amount": "1", "quantity": "2"}[value]


def _map_interval(value: str) -> str:
    return {"tick": "0", "minute": "1"}[value]


async def run(args: argparse.Namespace) -> int:
    if not args.ack_read_only_production:
        raise SystemExit(
            "production validation requires --ack-read-only-production"
        )

    now = datetime.now(timezone.utc)
    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    db_path = (
        Path(args.db)
        if args.db
        else Path("runtime_data")
        / "validation"
        / f"ka90005_production_readonly_{stamp}.sqlite3"
    )
    _reject_dedicated_production_database(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    transport = HttpxRestTransport()
    store = SQLiteStore.open(db_path)
    writer: StorageWriter | None = None

    try:
        store.initialize_schema("04_Core/storage/schema_v0.1.sql")

        session_id = f"ka90005-production-readonly-{uuid4()}"
        store.create_session(
            session_id=session_id,
            gateway_version="0.1.0",
            gateway_commit=None,
            config_hash="ka90005-production-readonly-validation-v0.1",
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
            base_url=PRODUCTION_BASE_URL,
            collector_id="kiwoom-rest-ka90005-production-readonly-validation",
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
            capture_reason="PRODUCTION_READ_ONLY_UNIT_VALIDATION",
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
                    indent=2,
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

        request_context = json.loads(row["request_context_json"])
        summary = {
            "status": "PERSISTED",
            "environment": "PRODUCTION",
            "read_only": True,
            "execution_enabled": False,
            "capture_id": ack.capture_id,
            "store_sequence": ack.store_sequence,
            "db_path": str(db_path),
            "source_endpoint": row["source_endpoint"],
            "request_amt_qty_tp": request_context.get("amt_qty_tp"),
            "payload_sha256": row["payload_sha256"],
            "payload_size_bytes": row["payload_size_bytes"],
            "response_root": "prm_trde_trnsn",
            "row_count": len(rows),
            "return_code": payload.get("return_code"),
            "return_msg": payload.get("return_msg"),
            "observed_double_sign_fields": sorted(observed_double_sign),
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
