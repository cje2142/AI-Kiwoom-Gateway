"""Run the localhost-only Consumer API with read-only event bridges."""
from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path

import uvicorn
from fastapi import FastAPI

from ai_kiwoom_gateway.consumer.app import create_app
from ai_kiwoom_gateway.consumer.market_rest_bridge import (
    MarketCaptureConsumerIngestor,
    SQLiteMarketCapturePoller,
)
from ai_kiwoom_gateway.consumer.openapi_futures_bridge import OpenApiFuturesConsumerBridge
from ai_kiwoom_gateway.consumer.openapi_stock_bridge import OpenApiStockConsumerBridge
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime
from ai_kiwoom_gateway.storage.db_path import resolve_operational_db_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=18766)
    parser.add_argument("--adapter-base-url", default="http://127.0.0.1:18765")
    parser.add_argument(
        "--disable-openapi-bridges",
        action="store_true",
        help="Skip the stock/futures bridge tasks that poll the local Adapter.",
    )
    parser.add_argument(
        "--market-capture-db",
        default=None,
        help="Optional existing Raw capture SQLite DB to read in read-only mode.",
    )
    parser.add_argument(
        "--market-capture-operational-data-root",
        default=None,
        help="Explicit canonical Gateway checkout root containing the shared Raw DB.",
    )
    parser.add_argument(
        "--market-capture-manifest",
        default=None,
        help="Required Writer capture manifest supplying the expected physical SQLite identity.",
    )
    parser.add_argument(
        "--market-capture-max-age-sec",
        type=float,
        default=None,
        help="Required positive received_at age bound when --market-capture-db is supplied.",
    )
    parser.add_argument(
        "--market-capture-start-after-sequence",
        type=int,
        default=None,
        help=(
            "Required non-negative store_sequence cursor when --market-capture-db "
            "is supplied. No automatic historical backfill or durable checkpoint."
        ),
    )
    parser.add_argument(
        "--market-capture-poll-sec",
        type=float,
        default=1.0,
        help="Read-only capture poll interval (minimum 0.2 seconds).",
    )
    return parser.parse_args()


def _load_expected_database_identity(
    manifest_path: str | Path,
    *,
    expected_database_path: str | Path | None = None,
) -> dict[str, str]:
    """Load the Writer physical identity from the bounded capture manifest."""
    try:
        manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit("market capture identity manifest is unreadable or invalid JSON") from exc
    if not isinstance(manifest, dict):
        raise SystemExit("market capture identity manifest must be a JSON object")
    if (
        manifest.get("status") != "MARKET_SNAPSHOT_RAW_PERSISTENCE_PASS"
        or manifest.get("environment") != "PRODUCTION"
        or manifest.get("read_only") is not True
        or manifest.get("execution_enabled") is not False
        or manifest.get("payload_content_readback") is not False
    ):
        raise SystemExit("market capture identity manifest does not satisfy read-only capture invariants")
    identity = manifest.get("database_identity")
    required = (
        "database_name", "database_path", "identity_method",
        "volume_serial", "file_index", "identity_key",
    )
    if not isinstance(identity, dict) or any(
        not isinstance(identity.get(key), str) or not identity.get(key).strip()
        for key in required
    ):
        raise SystemExit("market capture identity manifest has no complete Writer database identity")
    if identity.get("database_name") != "main":
        raise SystemExit("Writer database identity must identify SQLite main")
    if identity.get("identity_method") not in {
        "WINDOWS_VOLUME_SERIAL_FILE_INDEX", "POSIX_DEVICE_INODE"
    }:
        raise SystemExit("Writer database identity method is unsupported")
    if identity["identity_key"] != (
        f"{identity['volume_serial']}:{identity['file_index']}"
    ):
        raise SystemExit("Writer database identity fields are inconsistent")
    if expected_database_path is not None:
        manifest_db_path = os.path.normcase(
            os.fspath(Path(identity["database_path"]).expanduser().resolve(strict=False))
        )
        consumer_db_path = os.path.normcase(
            os.fspath(Path(expected_database_path).expanduser().resolve(strict=False))
        )
        if manifest_db_path != consumer_db_path:
            raise SystemExit(
                "Writer manifest database path does not match canonical Consumer database path"
            )
    return {key: identity[key] for key in required}


def main() -> int:
    args = parse_args()
    if args.bind not in {"127.0.0.1", "localhost"}:
        raise SystemExit(
            "Consumer API v0.1 is localhost-only; use 127.0.0.1 or localhost"
        )
    if not 1024 <= args.port <= 65535:
        raise SystemExit("port must be between 1024 and 65535")
    if args.market_capture_db:
        if not args.market_capture_operational_data_root:
            raise SystemExit(
                "--market-capture-operational-data-root is required with --market-capture-db"
            )
        if not args.market_capture_manifest:
            raise SystemExit(
                "--market-capture-manifest is required with --market-capture-db"
            )
        if args.market_capture_max_age_sec is None or args.market_capture_max_age_sec <= 0:
            raise SystemExit(
                "--market-capture-max-age-sec must be positive with --market-capture-db"
            )
        if args.market_capture_start_after_sequence is None or args.market_capture_start_after_sequence < 0:
            raise SystemExit(
                "--market-capture-start-after-sequence must be non-negative with --market-capture-db"
            )
        if args.market_capture_poll_sec < 0.2:
            raise SystemExit("--market-capture-poll-sec must be at least 0.2")
    elif (
        args.market_capture_max_age_sec is not None
        or args.market_capture_start_after_sequence is not None
        or args.market_capture_manifest is not None
        or args.market_capture_operational_data_root is not None
    ):
        raise SystemExit(
            "--market-capture-operational-data-root, --market-capture-max-age-sec, "
            "--market-capture-start-after-sequence and --market-capture-manifest require --market-capture-db"
        )

    market_capture_db_path = None
    if args.market_capture_db:
        market_capture_db_path = resolve_operational_db_path(
            args.market_capture_db,
            args.market_capture_operational_data_root,
        )
        expected_database_identity = _load_expected_database_identity(
            args.market_capture_manifest,
            expected_database_path=market_capture_db_path,
        )
    else:
        expected_database_identity = None

    runtime = ConsumerRuntime()
    app = create_app(runtime)
    bridge = OpenApiFuturesConsumerBridge(
        runtime,
        adapter_base_url=args.adapter_base_url,
    )
    stock_bridge = OpenApiStockConsumerBridge(
        runtime,
        adapter_base_url=args.adapter_base_url,
    )
    market_poller = None
    if market_capture_db_path is not None:
        market_ingestor = MarketCaptureConsumerIngestor(runtime)
        market_poller = SQLiteMarketCapturePoller(
            market_ingestor,
            database_path=market_capture_db_path,
            max_age_seconds=args.market_capture_max_age_sec,
            start_after_sequence=args.market_capture_start_after_sequence,
            poll_interval_seconds=args.market_capture_poll_sec,
            expected_database_identity=expected_database_identity,
        )
        app.state.market_capture_ingestor = market_ingestor
        app.state.market_capture_poller = market_poller
    else:
        app.state.market_capture_ingestor = None
        app.state.market_capture_poller = None

    @app.on_event("startup")
    async def _start_bridge() -> None:
        if not args.disable_openapi_bridges:
            app.state.openapi_futures_bridge_task = asyncio.create_task(bridge.run())
            app.state.openapi_stock_bridge_task = asyncio.create_task(stock_bridge.run())
        else:
            print("OPENAPI_BRIDGES=DISABLED_BY_FLAG", flush=True)
        if market_poller is not None:
            app.state.market_capture_poller_task = asyncio.create_task(market_poller.run())

    @app.on_event("shutdown")
    async def _stop_bridge() -> None:
        bridge.stop()
        stock_bridge.stop()
        futures_task = getattr(app.state, "openapi_futures_bridge_task", None)
        stock_task = getattr(app.state, "openapi_stock_bridge_task", None)
        if market_poller is not None:
            market_poller.stop()
        market_task = getattr(app.state, "market_capture_poller_task", None)
        if futures_task is not None:
            await futures_task
        if stock_task is not None:
            await stock_task
        if market_task is not None:
            await market_task

    uvicorn.run(
        app,
        host=args.bind,
        port=args.port,
        log_level="info",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
