"""Read-only consumer runtime: Final Events -> compact snapshots."""

from __future__ import annotations

from typing import Any, Mapping

from ai_kiwoom_gateway.consumer.hub import SnapshotHub
from ai_kiwoom_gateway.consumer.readiness import evaluate_readiness
from ai_kiwoom_gateway.features.engine import FeatureEngine
from ai_kiwoom_gateway.snapshot.builders import (
    build_futures_context,
    build_stock_snapshot,
)
from ai_kiwoom_gateway.state.latest_events import LatestEventState


_STOCK_EVENTS = {"TRADE_PRINT", "ORDERBOOK_SNAPSHOT"}
_FUTURES_EVENTS = {
    "FUTURES_TRADE_PRINT",
    "FUTURES_ORDERBOOK_SNAPSHOT",
}


def normalize_consumer_symbol(value: str) -> str:
    symbol = value.strip().upper()
    if not symbol or len(symbol) > 32:
        raise ValueError("invalid symbol")
    if not all(ch.isalnum() or ch in {"_", "-"} for ch in symbol):
        raise ValueError("invalid symbol")
    return symbol


class ConsumerRuntime:
    def __init__(
        self,
        *,
        state: LatestEventState | None = None,
        features: FeatureEngine | None = None,
        hub: SnapshotHub | None = None,
    ) -> None:
        self.state = state or LatestEventState()
        self.features = features or FeatureEngine()
        self.hub = hub or SnapshotHub()
        self._stock: dict[str, dict[str, Any]] = {}
        self._futures: dict[str, dict[str, Any]] = {}
        self._quality: dict[tuple[str, str], dict[str, Any]] = {}
        self._generation: dict[tuple[str, str], int] = {}
        self._snapshot_generation: dict[tuple[str, str], int] = {}

    @property
    def has_data(self) -> bool:
        return bool(self._stock or self._futures)

    async def ingest_event(self, event: Mapping[str, Any]) -> bool:
        symbol_raw = event.get("symbol")
        event_type = str(event.get("event_type", ""))
        if not isinstance(symbol_raw, str) or not symbol_raw:
            return False
        if event_type not in _STOCK_EVENTS | _FUTURES_EVENTS:
            return False

        symbol = normalize_consumer_symbol(symbol_raw)
        asset = "stock" if event_type in _STOCK_EVENTS else "futures"
        key = (asset, symbol)
        self._generation[key] = self._generation.get(key, 0) + 1

        report = event.get("quality_report")
        gate_action = (
            str(report.get("gate_action", "BLOCK"))
            if isinstance(report, Mapping)
            else "BLOCK"
        )
        self._quality[(event_type, symbol)] = {
            "event_type": event_type,
            "data_quality": str(event.get("data_quality", "INVALID")),
            "gate_action": gate_action,
            "source_time": event.get("source_time"),
            "received_at": event.get("received_at"),
            "continuity_status": (
                report.get("continuity_status")
                if isinstance(report, Mapping)
                else "UNKNOWN"
            ),
            "store_sequence": (
                event.get("lineage", {}).get("store_sequence")
                if isinstance(event.get("lineage"), Mapping)
                else None
            ),
        }

        if gate_action == "BLOCK":
            await self._publish_bundle(asset=asset, symbol=symbol)
            return False

        accepted = self.state.ingest(event)
        if not accepted:
            return False

        self.features.ingest(event)

        if event_type in _STOCK_EVENTS:
            snapshot = build_stock_snapshot(
                symbol=symbol,
                state=self.state,
                features=self.features,
            )
            if snapshot is not None:
                self._stock[symbol] = snapshot
                self._snapshot_generation[key] = self._snapshot_generation.get(key, 0) + 1
                await self.hub.publish(
                    self.topic("stock", symbol),
                    snapshot,
                )
                await self._publish_bundle(asset="stock", symbol=symbol)
        else:
            snapshot = build_futures_context(
                symbol=symbol,
                state=self.state,
                features=self.features,
            )
            if snapshot is not None:
                self._futures[symbol] = snapshot
                self._snapshot_generation[key] = self._snapshot_generation.get(key, 0) + 1
                await self.hub.publish(
                    self.topic("futures", symbol),
                    snapshot,
                )
                await self._publish_bundle(asset="futures", symbol=symbol)
        return True

    def stock_snapshot(self, symbol: str) -> dict[str, Any] | None:
        value = self._stock.get(normalize_consumer_symbol(symbol))
        return dict(value) if value is not None else None

    def futures_context(self, symbol: str) -> dict[str, Any] | None:
        value = self._futures.get(normalize_consumer_symbol(symbol))
        return dict(value) if value is not None else None

    def feature_snapshot(
        self,
        *,
        asset: str,
        symbol: str,
    ) -> dict[str, Any]:
        normalized = normalize_consumer_symbol(symbol)
        if asset == "stock":
            book = self.state.get("ORDERBOOK_SNAPSHOT", normalized)
        elif asset == "futures":
            book = self.state.get(
                "FUTURES_ORDERBOOK_SNAPSHOT",
                normalized,
            )
        else:
            raise ValueError("asset must be stock or futures")
        return self.features.feature_snapshot(
            symbol=normalized,
            orderbook_event=book,
        )

    def quality_state(
        self,
        *,
        asset: str,
        symbol: str,
    ) -> dict[str, Any]:
        normalized = normalize_consumer_symbol(symbol)
        event_types = (
            ("TRADE_PRINT", "ORDERBOOK_SNAPSHOT")
            if asset == "stock"
            else (
                "FUTURES_TRADE_PRINT",
                "FUTURES_ORDERBOOK_SNAPSHOT",
            )
            if asset == "futures"
            else None
        )
        if event_types is None:
            raise ValueError("asset must be stock or futures")

        rows = [
            self._quality.get((event_type, normalized))
            for event_type in event_types
        ]
        return {
            "asset": asset,
            "symbol": normalized,
            "events": [row for row in rows if row is not None],
            "feature": self.feature_snapshot(
                asset=asset,
                symbol=normalized,
            ),
        }

    def bundle(
        self,
        *,
        asset: str,
        symbol: str,
    ) -> dict[str, Any] | None:
        normalized = normalize_consumer_symbol(symbol)
        key = (asset, normalized)
        snapshot = self.current_payload(asset=asset, symbol=normalized)
        quality = self.quality_state(asset=asset, symbol=normalized)
        if snapshot is None and not quality["events"]:
            return None

        readiness = evaluate_readiness(
            asset=asset,
            snapshot=snapshot,
            quality_state=quality,
        )
        feature = quality["feature"]
        return {
            "bundle_schema_version": "0.1",
            "asset": asset,
            "symbol": normalized,
            "generation": self._generation.get(key, 0),
            "snapshot_generation": self._snapshot_generation.get(key, 0),
            "readiness": readiness,
            "snapshot": snapshot,
            "features": feature,
            "quality": {
                "events": quality["events"],
            },
            "constraints": {
                "read_only": True,
                "execution_enabled": False,
                "broker_native_fields_exposed": False,
                "raw_market_stream_exposed": False,
                "feature_usage_class": feature.get("usage_class", "RESEARCH"),
            },
        }

    def capabilities(self) -> dict[str, Any]:
        return {
            "consumer_contract_version": "0.1",
            "api_version": "0.1",
            "read_only": True,
            "execution_enabled": False,
            "localhost_only_runner": True,
            "broker_native_fields_exposed": False,
            "raw_market_stream_exposed": False,
            "data_products": {
                "stock_snapshot": "AVAILABLE",
                "futures_context": "AVAILABLE",
                "quality_state": "AVAILABLE",
                "consumer_bundle": "AVAILABLE",
                "compact_websocket": "AVAILABLE",
                "market_snapshot": "PENDING",
                "sector_snapshot": "PENDING",
            },
            "feature_policy": {
                "default_usage_class": "RESEARCH",
                "core_feature_set": [],
                "automatic_promotion": False,
            },
            "consumer_profiles": {
                "AI_MARKET_MASTER": {
                    "available_now": [
                        "stock_snapshot",
                        "futures_context",
                        "quality_state",
                        "consumer_bundle",
                    ],
                    "pending": ["market_snapshot", "sector_snapshot"],
                },
                "AI_TRADING_MASTER": {
                    "available_now": [
                        "stock_snapshot",
                        "futures_context",
                        "quality_state",
                        "consumer_bundle",
                    ],
                    "pending": [],
                },
            },
        }

    async def _publish_bundle(
        self,
        *,
        asset: str,
        symbol: str,
    ) -> None:
        payload = self.bundle(asset=asset, symbol=symbol)
        if payload is not None:
            await self.hub.publish(
                self.bundle_topic(asset, symbol),
                payload,
            )

    def current_payload(
        self,
        *,
        asset: str,
        symbol: str,
    ) -> dict[str, Any] | None:
        if asset == "stock":
            return self.stock_snapshot(symbol)
        if asset == "futures":
            return self.futures_context(symbol)
        raise ValueError("asset must be stock or futures")

    @staticmethod
    def bundle_topic(asset: str, symbol: str) -> str:
        if asset not in {"stock", "futures"}:
            raise ValueError("asset must be stock or futures")
        return f"bundle:{asset}:{normalize_consumer_symbol(symbol)}"

    @staticmethod
    def topic(asset: str, symbol: str) -> str:
        if asset not in {"stock", "futures"}:
            raise ValueError("asset must be stock or futures")
        return f"{asset}:{normalize_consumer_symbol(symbol)}"
