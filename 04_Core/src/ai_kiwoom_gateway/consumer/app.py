"""FastAPI read-only Consumer API for Market/Trading Master."""

from __future__ import annotations

from typing import Literal

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect

from ai_kiwoom_gateway.consumer.runtime import (
    ConsumerRuntime,
    normalize_consumer_symbol,
)
from ai_kiwoom_gateway.consumer.trust_snapshot import (
    ConsumerTrustContext,
    ConsumerTrustError,
)


API_VERSION = "0.1"


def create_app(
    runtime: ConsumerRuntime | None = None,
    *,
    trust_context: ConsumerTrustContext | None = None,
    verified_consumer_trust: object | None = None,
) -> FastAPI:
    consumer = runtime or ConsumerRuntime()
    if trust_context is not None and not isinstance(trust_context, ConsumerTrustContext):
        raise TypeError("trust_context must be a ConsumerTrustContext")
    app_trust_context = trust_context
    app_trust_error: str | None = None
    if verified_consumer_trust is not None and trust_context is None:
        raise TypeError("verified_consumer_trust requires a ConsumerTrustContext")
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
    app.state.consumer_trust_context = app_trust_context
    if app_trust_context is not None:
        try:
            if verified_consumer_trust is None:
                verified_consumer_trust = app_trust_context.read_verified_snapshot()
            from ai_kiwoom_gateway.consumer.trust_snapshot import VerifiedConsumerTrustSnapshot
            if not isinstance(verified_consumer_trust, VerifiedConsumerTrustSnapshot):
                raise ConsumerTrustError("verified Consumer trust snapshot has an invalid type")
            app.state.verified_consumer_trust = verified_consumer_trust
            app.state.consumer_trust_status = "SNAPSHOT_AUTHENTICATED"
        except ConsumerTrustError as exc:
            app_trust_error = type(exc).__name__
            app.state.consumer_trust_status = "UNAVAILABLE"
    else:
        app_trust_error = "ConsumerTrustContextRequired"
        app.state.consumer_trust_status = "UNAVAILABLE"
    app.state.consumer_trust_error = app_trust_error

    @app.get("/health")
    async def health() -> dict:
        return {
            "status": "READY" if consumer.has_data else "READY_NO_DATA",
            "api_version": API_VERSION,
            "read_only": True,
            "execution_enabled": False,
            "raw_market_stream_exposed": False,
            "feature_usage_class": "RESEARCH",
            "consumer_trust_status": app.state.consumer_trust_status,
            "consumer_trust_required": True,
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
                "reason": (
                    "consumer_trust_unavailable"
                    if app.state.consumer_trust_status != "SNAPSHOT_AUTHENTICATED"
                    else "market_capture_db_not_configured"
                ),
            }
        if app.state.consumer_trust_status != "SNAPSHOT_AUTHENTICATED":
            return {
                "status": "DISABLED",
                "read_only": True,
                "execution_enabled": False,
                "production_requests_enabled": False,
                "reason": "consumer_trust_unavailable",
            }
        return {
            "status": "READ_ONLY_CAPTURE_INGEST_ENABLED",
            "read_only": True,
            "execution_enabled": False,
            "production_requests_enabled": False,
            "poller": poller.diagnostics(),
            "ingestor": ingestor.diagnostics(),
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
