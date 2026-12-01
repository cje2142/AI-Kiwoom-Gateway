"""FastAPI read-only Consumer API for Market/Trading Master."""

from __future__ import annotations

from typing import Literal

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect

from ai_kiwoom_gateway.consumer.runtime import (
    ConsumerRuntime,
    normalize_consumer_symbol,
)


API_VERSION = "0.1"


def create_app(
    runtime: ConsumerRuntime | None = None,
) -> FastAPI:
    consumer = runtime or ConsumerRuntime()

    app = FastAPI(
        title="AI Kiwoom Gateway Consumer API",
        version=API_VERSION,
        description=(
            "Read-only compact snapshots for AI Market Master "
            "and AI Trading Master. No broker-native TR/FID API "
            "and no execution endpoint."
        ),
    )
    app.state.consumer_runtime = consumer

    @app.get("/health")
    async def health() -> dict:
        return {
            "status": "READY" if consumer.has_data else "READY_NO_DATA",
            "api_version": API_VERSION,
            "read_only": True,
            "execution_enabled": False,
            "raw_market_stream_exposed": False,
            "feature_usage_class": "RESEARCH",
        }

    @app.get("/v1/capabilities")
    async def capabilities() -> dict:
        return consumer.capabilities()

    @app.get("/v1/diagnostics/market-ingest")
    async def market_ingest_diagnostics() -> dict:
        poller = getattr(app.state, "market_capture_poller", None)
        ingestor = getattr(app.state, "market_capture_ingestor", None)
        if poller is None or ingestor is None:
            return {
                "status": "DISABLED",
                "read_only": True,
                "execution_enabled": False,
                "production_requests_enabled": False,
                "reason": "market_capture_db_not_configured",
            }
        return {
            "status": "READ_ONLY_CAPTURE_INGEST_ENABLED",
            "read_only": True,
            "execution_enabled": False,
            "production_requests_enabled": False,
            "poller": poller.diagnostics(),
            "ingestor": ingestor.diagnostics(),
        }

    @app.get("/v1/diagnostics/stock-bridge")
    async def stock_bridge_diagnostics() -> dict:
        """Read existing Bridge counters only; never poll or control the Bridge."""
        bridge = getattr(app.state, "openapi_stock_bridge", None)
        if bridge is None:
            return {
                "status": "UNAVAILABLE",
                "reason": "stock_bridge_reference_not_registered",
                "read_only": True,
                "execution_enabled": False,
            }

        symbols: dict[str, dict] = {}
        for symbol in ("005930", "000660"):
            quality = consumer.quality_state(asset="stock", symbol=symbol)
            key = ("stock", symbol)
            symbols[symbol] = {
                "generation": consumer._generation.get(key, 0),
                "snapshot_generation": consumer._snapshot_generation.get(key, 0),
                "snapshot_present": consumer.stock_snapshot(symbol) is not None,
                "quality_events": quality.get("events", []),
            }

        return {
            "status": "AVAILABLE",
            "read_only": True,
            "execution_enabled": False,
            "bridge": bridge.diagnostics(),
            "consumer": {"symbols": symbols, "runtime_state": "IN_MEMORY_ONLY"},
            "interpretation": {
                "cursor": "Bridge high-water mark; not a durable database cursor",
                "ingested": "events accepted by ConsumerRuntime.ingest_event",
                "rejected": "duplicate/out-of-order or deterministic ConsumerRuntime policy rejection",
                "generation": "Runtime ingest attempts recorded by symbol",
                "snapshot_generation": "snapshots published by symbol",
                "store_sequence": "quality lineage field; not proof of shared physical DB identity",
            },
        }

    @app.get("/v1/stocks/{symbol}/snapshot")
    async def stock_snapshot(symbol: str) -> dict:
        value = _safe_symbol(symbol)
        payload = consumer.stock_snapshot(value)
        if payload is None:
            raise HTTPException(status_code=404, detail="stock snapshot not found")
        return payload

    @app.get("/v1/markets/{market}/snapshot")
    async def market_snapshot(market: str) -> dict:
        value = _safe_symbol(market)
        payload = consumer.market_snapshot(value)
        if payload is None:
            raise HTTPException(status_code=404, detail="market snapshot not found")
        return payload

    @app.get("/v1/sectors/{market}/{sector_code}/snapshot")
    async def sector_snapshot(market: str, sector_code: str) -> dict:
        market_value = _safe_symbol(market)
        code_value = _safe_symbol(sector_code)
        try:
            payload = consumer.sector_snapshot(market_value, code_value)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="invalid sector") from exc
        if payload is None:
            raise HTTPException(status_code=404, detail="sector snapshot not found")
        return payload

    @app.get("/v1/futures/{symbol}/context")
    async def futures_context(symbol: str) -> dict:
        value = _safe_symbol(symbol)
        payload = consumer.futures_context(value)
        if payload is None:
            raise HTTPException(status_code=404, detail="futures context not found")
        return payload

    @app.get("/v1/features/{asset}/{symbol}")
    async def feature_snapshot(
        asset: Literal["stock", "futures", "market", "sector"],
        symbol: str,
    ) -> dict:
        value = _safe_symbol(symbol)
        return consumer.feature_snapshot(asset=asset, symbol=value)

    @app.get("/v1/quality/{asset}/{symbol}")
    async def quality_state(
        asset: Literal["stock", "futures", "market", "sector"],
        symbol: str,
    ) -> dict:
        value = _safe_symbol(symbol)
        return consumer.quality_state(asset=asset, symbol=value)

    @app.get("/v1/bundle/{asset}/{symbol}")
    async def consumer_bundle(
        asset: Literal["stock", "futures", "market", "sector"],
        symbol: str,
    ) -> dict:
        value = _safe_symbol(symbol)
        payload = consumer.bundle(asset=asset, symbol=value)
        if payload is None:
            raise HTTPException(status_code=404, detail="consumer bundle not found")
        return payload

    @app.websocket("/v1/ws/bundle/{asset}/{symbol}")
    async def bundle_ws(
        websocket: WebSocket,
        asset: str,
        symbol: str,
    ) -> None:
        if asset not in {"stock", "futures", "market", "sector"}:
            await websocket.close(code=1008)
            return
        try:
            value = normalize_consumer_symbol(symbol)
        except ValueError:
            await websocket.close(code=1008)
            return

        topic = consumer.bundle_topic(asset, value)
        queue = await consumer.hub.subscribe(topic)
        await websocket.accept()
        try:
            current = consumer.bundle(asset=asset, symbol=value)
            if current is not None:
                await websocket.send_json({
                    "type": "CONSUMER_BUNDLE",
                    "asset": asset,
                    "symbol": value,
                    "payload": current,
                })

            while True:
                payload = await queue.get()
                await websocket.send_json({
                    "type": "CONSUMER_BUNDLE",
                    "asset": asset,
                    "symbol": value,
                    "payload": payload,
                })
        except WebSocketDisconnect:
            pass
        finally:
            await consumer.hub.unsubscribe(topic, queue)

    @app.websocket("/v1/ws/{asset}/{symbol}")
    async def snapshot_ws(
        websocket: WebSocket,
        asset: str,
        symbol: str,
    ) -> None:
        if asset not in {"stock", "futures", "market", "sector"}:
            await websocket.close(code=1008)
            return
        try:
            value = normalize_consumer_symbol(symbol)
        except ValueError:
            await websocket.close(code=1008)
            return

        topic = consumer.topic(asset, value)
        queue = await consumer.hub.subscribe(topic)
        await websocket.accept()
        try:
            current = consumer.current_payload(asset=asset, symbol=value)
            if current is not None:
                await websocket.send_json({
                    "type": "SNAPSHOT",
                    "asset": asset,
                    "symbol": value,
                    "payload": current,
                })

            while True:
                payload = await queue.get()
                await websocket.send_json({
                    "type": "SNAPSHOT",
                    "asset": asset,
                    "symbol": value,
                    "payload": payload,
                })
        except WebSocketDisconnect:
            pass
        finally:
            await consumer.hub.unsubscribe(topic, queue)

    return app


def _safe_symbol(symbol: str) -> str:
    try:
        return normalize_consumer_symbol(symbol)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="invalid symbol") from exc
