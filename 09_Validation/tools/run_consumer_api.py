"""Run the localhost-only Consumer API with read-only event bridges."""
from __future__ import annotations

import argparse
import asyncio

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
from ai_kiwoom_gateway.consumer.source_identity import (
    build_source_identity,
    format_source_identity,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=18766)
    parser.add_argument("--adapter-base-url", default="http://127.0.0.1:18765")
    parser.add_argument(
        "--market-capture-db",
        default=None,
        help="Optional existing Raw capture SQLite DB to read in read-only mode.",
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


def main() -> int:
    args = parse_args()
    try:
        # Force the production Consumer modules to load before fingerprinting.
        # This reports their import origins; memory byte identity is not claimed.
        from ai_kiwoom_gateway.consumer import openapi_stock_bridge as _stock_bridge_module
        from ai_kiwoom_gateway.consumer import runtime as _runtime_module
        from ai_kiwoom_gateway.consumer import app as _app_module
        from ai_kiwoom_gateway.quality import realtime_common as _quality_module

        _ = (
            _stock_bridge_module,
            _runtime_module,
            _app_module,
            _quality_module,
        )
        print(
            "CONSUMER_SOURCE_IDENTITY "
            + format_source_identity(build_source_identity()),
            flush=True,
        )
    except Exception as exc:
        # A diagnostic failure must not silently alter the read-only service path.
        print(
            "CONSUMER_SOURCE_IDENTITY "
            + format_source_identity({
                "schema_version": "consumer-source-identity-0.1",
                "status": "DIAGNOSTIC_ERROR",
                "error_type": type(exc).__name__,
                "memory_byte_identity": "NOT_PROVEN",
            }),
            flush=True,
        )
    if args.bind not in {"127.0.0.1", "localhost"}:
        raise SystemExit(
            "Consumer API v0.1 is localhost-only; use 127.0.0.1 or localhost"
        )
    if not 1024 <= args.port <= 65535:
        raise SystemExit("port must be between 1024 and 65535")
    if args.market_capture_db:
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
    ):
        raise SystemExit(
            "--market-capture-max-age-sec and --market-capture-start-after-sequence "
            "require --market-capture-db"
        )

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
    if args.market_capture_db:
        market_ingestor = MarketCaptureConsumerIngestor(runtime)
        market_poller = SQLiteMarketCapturePoller(
            market_ingestor,
            database_path=args.market_capture_db,
            max_age_seconds=args.market_capture_max_age_sec,
            start_after_sequence=args.market_capture_start_after_sequence,
            poll_interval_seconds=args.market_capture_poll_sec,
        )
        app.state.market_capture_ingestor = market_ingestor
        app.state.market_capture_poller = market_poller
    else:
        app.state.market_capture_ingestor = None
        app.state.market_capture_poller = None

    @app.on_event("startup")
    async def _start_bridge() -> None:
        app.state.openapi_futures_bridge_task = asyncio.create_task(bridge.run())
        app.state.openapi_stock_bridge_task = asyncio.create_task(stock_bridge.run())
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
