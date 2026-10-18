"""Run the localhost-only Consumer API with read-only futures and stock bridges."""

from __future__ import annotations

import argparse
import asyncio

import uvicorn
from fastapi import FastAPI

from ai_kiwoom_gateway.consumer.app import create_app
from ai_kiwoom_gateway.consumer.openapi_futures_bridge import OpenApiFuturesConsumerBridge
from ai_kiwoom_gateway.consumer.openapi_stock_bridge import OpenApiStockConsumerBridge
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=18766)
    parser.add_argument("--adapter-base-url", default="http://127.0.0.1:18765")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.bind not in {"127.0.0.1", "localhost"}:
        raise SystemExit(
            "Consumer API v0.1 is localhost-only; "
            "use 127.0.0.1 or localhost"
        )
    if not 1024 <= args.port <= 65535:
        raise SystemExit("port must be between 1024 and 65535")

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

    @app.on_event("startup")
    async def _start_bridge() -> None:
        app.state.openapi_futures_bridge_task = asyncio.create_task(bridge.run())
        app.state.openapi_stock_bridge_task = asyncio.create_task(stock_bridge.run())

    @app.on_event("shutdown")
    async def _stop_bridge() -> None:
        bridge.stop()
        stock_bridge.stop()
        futures_task = getattr(app.state, "openapi_futures_bridge_task", None)
        stock_task = getattr(app.state, "openapi_stock_bridge_task", None)
        if futures_task is not None:
            await futures_task
        if stock_task is not None:
            await stock_task

    uvicorn.run(
        app,
        host=args.bind,
        port=args.port,
        log_level="info",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
