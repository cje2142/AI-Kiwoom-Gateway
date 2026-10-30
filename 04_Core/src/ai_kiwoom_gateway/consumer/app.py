"""FastAPI read-only Consumer API for Market/Trading Master."""

from __future__ import annotations

from typing import Literal

from fastapi import FastAPI, HTTPException, Response, WebSocket, WebSocketDisconnect

from ai_kiwoom_gateway.consumer.runtime import (
    ConsumerRuntime,
    normalize_consumer_symbol,
)


API_VERSION = "0.1"


def _snapshot_ws_delivery(
    consumer: ConsumerRuntime,
    *,
    asset: str,
    symbol: str,
    queued_payload: dict,
) -> dict | None:
    """Re-read market state at send time and attach its eligibility metadata."""
    if asset == "market":
        freshness = consumer.market_snapshot_freshness(symbol)
        payload = consumer.current_payload(asset=asset, symbol=symbol)
        if payload is None:
            return None
        return {
            "payload": payload,
            "freshness": {
                "status": freshness["status"],
                "reason_code": freshness["reason_code"],
                "age_seconds": freshness["age_seconds"],
                "decision_eligible": freshness["decision_eligible"],
            },
        }
    return {"payload": queued_payload}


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
        runtime_market_snapshots = _market_runtime_snapshot_diagnostics(consumer)
        if poller is None or ingestor is None:
            return {
                "status": "DISABLED",
                "read_only": True,
                "execution_enabled": False,
                "production_requests_enabled": False,
                "reason": "market_capture_db_not_configured",
                "runtime_market_snapshots": runtime_market_snapshots,
                "consumer_runtime": consumer.ingest_diagnostics(),
            }
        return {
            "status": "READ_ONLY_CAPTURE_INGEST_ENABLED",
            "read_only": True,
            "execution_enabled": False,
            "production_requests_enabled": False,
            "poller": poller.diagnostics(),
            "ingestor": ingestor.diagnostics(),
            "runtime_market_snapshots": runtime_market_snapshots,
            "consumer_runtime": consumer.ingest_diagnostics(),
        }

    @app.get("/v1/stocks/{symbol}/snapshot")
    async def stock_snapshot(symbol: str) -> dict:
        value = _safe_symbol(symbol)
        payload = consumer.stock_snapshot(value)
        if payload is None:
            raise HTTPException(status_code=404, detail="stock snapshot not found")
        return payload

    @app.get("/v1/markets/{market}/snapshot")
    async def market_snapshot(market: str, response: Response) -> dict:
        value = _safe_symbol(market)
        freshness = consumer.market_snapshot_freshness(value)
        payload = consumer.market_snapshot(value)
        if payload is None:
            raise HTTPException(status_code=404, detail="market snapshot not found")
        # Additive headers preserve the existing JSON body and HTTP status contract.
        response.headers["X-Market-Snapshot-Freshness"] = freshness["status"]
        response.headers["X-Market-Snapshot-Decision-Eligible"] = (
            "true" if freshness["decision_eligible"] else "false"
        )
        response.headers["X-Market-Snapshot-Reason"] = freshness["reason_code"]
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
                initial_delivery = _snapshot_ws_delivery(
                    consumer,
                    asset=asset,
                    symbol=value,
                    queued_payload=current,
                )
                if initial_delivery is not None:
                    initial_message = {
                        "type": "SNAPSHOT",
                        "asset": asset,
                        "symbol": value,
                        "payload": initial_delivery["payload"],
                    }
                    if asset == "market":
                        initial_message["freshness"] = initial_delivery["freshness"]
                    await websocket.send_json(initial_message)

            while True:
                queued_payload = await queue.get()
                delivery = _snapshot_ws_delivery(
                    consumer,
                    asset=asset,
                    symbol=value,
                    queued_payload=queued_payload,
                )
                if delivery is None:
                    continue
                message = {
                    "type": "SNAPSHOT",
                    "asset": asset,
                    "symbol": value,
                    "payload": delivery["payload"],
                }
                if asset == "market":
                    message["freshness"] = delivery["freshness"]
                await websocket.send_json(message)
        except WebSocketDisconnect:
            pass
        finally:
            await consumer.hub.unsubscribe(topic, queue)

    return app


def _market_runtime_snapshot_diagnostics(consumer: ConsumerRuntime) -> dict:
    """Summarize in-memory market state without exposing event payloads.

    Read-only diagnostics only: no capture DB query, provider request, runtime
    mutation, or change to the snapshot endpoint's HTTP status semantics.
    """
    markets: dict[str, dict] = {}
    safe_event_fields = (
        "event_type",
        "data_quality",
        "gate_action",
        "source_time",
        "received_at",
        "store_sequence",
    )
    # The component summary is a separate allowlist: do not return arbitrary
    # nested snapshot fields through a diagnostic endpoint.
    safe_component_endpoints = {
        "program_flow": "ka90005",
        "primary_market_index": "ka20001",
        "breadth": "ka20001",
        "investor_flow": "ka10051",
    }
    safe_component_status_values = {
        "MISSING", "INVALID", "PARTIAL", "COMPLETE", "VALID", "DEGRADED", "UNKNOWN"
    }
    safe_component_gate_actions = {"BLOCK", "DEGRADED", "ALLOW", "PASS"}
    for market in ("KOSPI", "KOSDAQ"):
        freshness = consumer.market_snapshot_freshness(market)
        snapshot = consumer.market_snapshot(market)
        quality = consumer.quality_state(asset="market", symbol=market)
        events = quality.get("events", [])
        observed_events = [
            {key: event.get(key) for key in safe_event_fields if key in event}
            for event in events
            if isinstance(event, dict)
        ]
        bundle = consumer.bundle(asset="market", symbol=market)
        snapshot_quality = (
            snapshot.get("data_quality", {})
            if isinstance(snapshot, dict)
            else {}
        )
        readiness = bundle.get("readiness", {}) if isinstance(bundle, dict) else {}

        raw_component_status = (
            snapshot.get("component_status")
            if isinstance(snapshot, dict)
            else None
        )
        safe_component_status = None
        if isinstance(snapshot, dict):
            safe_component_status = {}
            for component_name, source_endpoint in safe_component_endpoints.items():
                raw_component = (
                    raw_component_status.get(component_name)
                    if isinstance(raw_component_status, dict)
                    else None
                )
                raw_component = raw_component if isinstance(raw_component, dict) else {}
                raw_status = raw_component.get("status")
                status = (
                    raw_status
                    if isinstance(raw_status, str) and raw_status in safe_component_status_values
                    else "UNKNOWN"
                )
                component = {
                    "status": status,
                    "source_endpoint": source_endpoint,
                }
                raw_gate_action = raw_component.get("gate_action")
                if (
                    isinstance(raw_gate_action, str)
                    and raw_gate_action in safe_component_gate_actions
                ):
                    component["gate_action"] = raw_gate_action
                raw_basis = raw_component.get("timestamp_basis")
                if raw_basis in {"SOURCE_TIME", "RECEIVED_AT_ONLY", "MISSING"}:
                    component["timestamp_basis"] = raw_basis
                safe_component_status[component_name] = component

        if snapshot is not None and freshness["status"] == "UNVERIFIED":
            reason_code = freshness["reason_code"]
        elif snapshot is not None:
            reason_code = "SNAPSHOT_AVAILABLE"
        elif freshness["status"] == "STALE":
            reason_code = freshness["reason_code"]
        elif observed_events:
            reason_code = "OBSERVED_EVENTS_WITHOUT_SNAPSHOT"
        else:
            reason_code = "NO_MARKET_EVENTS_OBSERVED"

        markets[market] = {
            "snapshot_available": snapshot is not None,
            "snapshot_freshness": {
                "status": freshness["status"],
                "reason_code": freshness["reason_code"],
                "age_seconds": freshness["age_seconds"],
                "decision_eligible": freshness["decision_eligible"],
            },
            "snapshot_time": snapshot.get("snapshot_time") if isinstance(snapshot, dict) else None,
            "snapshot_completeness": (
                snapshot_quality.get("market_snapshot_completeness", "UNKNOWN")
                if isinstance(snapshot_quality, dict) and snapshot is not None
                else "MISSING"
            ),
            "component_status": safe_component_status,
            "observed_event_count": len(observed_events),
            "observed_events": observed_events,
            "bundle_available": bundle is not None,
            "readiness_state": readiness.get("state") if isinstance(readiness, dict) else None,
            "generation": bundle.get("generation") if isinstance(bundle, dict) else None,
            "snapshot_generation": bundle.get("snapshot_generation") if isinstance(bundle, dict) else None,
            "reason_code": reason_code,
        }

    return {
        "markets": markets,
        "read_only": True,
        "execution_enabled": False,
        "raw_payloads_exposed": False,
    }


def _safe_symbol(symbol: str) -> str:
    try:
        return normalize_consumer_symbol(symbol)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="invalid symbol") from exc
