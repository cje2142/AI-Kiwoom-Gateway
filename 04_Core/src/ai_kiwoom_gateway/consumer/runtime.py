"""Read-only consumer runtime: Final Events -> compact snapshots."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable, Mapping

from ai_kiwoom_gateway.consumer.hub import SnapshotHub
from ai_kiwoom_gateway.consumer.readiness import evaluate_readiness
from ai_kiwoom_gateway.features.engine import FeatureEngine
from ai_kiwoom_gateway.snapshot.builders import (
    build_futures_context,
    build_stock_snapshot,
)
from ai_kiwoom_gateway.snapshot.market import build_market_snapshot
from ai_kiwoom_gateway.consumer.market_freshness import assess_market_snapshot
from ai_kiwoom_gateway.snapshot.sector import build_sector_snapshot
from ai_kiwoom_gateway.state.latest_events import LatestEventState


_STOCK_EVENTS = {"TRADE_PRINT", "ORDERBOOK_SNAPSHOT"}
_FUTURES_EVENTS = {
    "FUTURES_TRADE_PRINT",
    "FUTURES_ORDERBOOK_SNAPSHOT",
}
_MARKET_EVENTS = {
    "PROGRAM_FLOW",
    "MARKET_INDEX_BREADTH",
    "MARKET_INVESTOR_FLOW",
}
_SECTOR_EVENTS = {"SECTOR_INDEX", "SECTOR_INVESTOR_FLOW"}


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
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.state = state or LatestEventState()
        self.features = features or FeatureEngine()
        self.hub = hub or SnapshotHub()
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._stock: dict[str, dict[str, Any]] = {}
        self._futures: dict[str, dict[str, Any]] = {}
        self._market: dict[str, dict[str, Any]] = {}
        self._market_event: dict[tuple[str, str], dict[str, Any]] = {}
        self._sector: dict[str, dict[str, Any]] = {}
        self._sector_event: dict[tuple[str, str], dict[str, Any]] = {}
        self._quality: dict[tuple[str, str], dict[str, Any]] = {}
        self._generation: dict[tuple[str, str], int] = {}
        self._snapshot_generation: dict[tuple[str, str], int] = {}
        self._ingest_true_returns = 0
        self._ingest_false_returns = 0
        self._ingest_false_reason_counts: dict[str, int] = {}
        self._ingest_false_by_event_type: dict[str, dict[str, int]] = {}
        self._ingest_false_by_market: dict[str, dict[str, int]] = {}
        self._last_ingest_false_return: dict[str, str] | None = None

    def ingest_diagnostics(self) -> dict[str, Any]:
        """Return payload-free, process-local counts of boolean ingest results.

        Exceptions are recorded by the calling bridge's failure diagnostics;
        this method only classifies normal True/False returns.
        """
        return {
            "component": "consumer-runtime",
            "accepted_returns": self._ingest_true_returns,
            "false_returns": self._ingest_false_returns,
            "false_return_reason_counts": dict(sorted(self._ingest_false_reason_counts.items())),
            "false_returns_by_event_type": {
                event_type: dict(sorted(reasons.items()))
                for event_type, reasons in sorted(self._ingest_false_by_event_type.items())
            },
            "false_returns_by_market": {
                market: dict(sorted(reasons.items()))
                for market, reasons in sorted(self._ingest_false_by_market.items())
            },
            "last_false_return": (
                dict(self._last_ingest_false_return)
                if self._last_ingest_false_return is not None
                else None
            ),
            "counter_scope": "PROCESS_LOCAL_RESET_ON_RESTART",
            "raw_payloads_exposed": False,
            "read_only": True,
            "execution_enabled": False,
        }

    def _record_false_return(
        self,
        reason_code: str,
        event_type: str,
        *,
        market: Any = None,
    ) -> bool:
        self._ingest_false_returns += 1
        self._ingest_false_reason_counts[reason_code] = (
            self._ingest_false_reason_counts.get(reason_code, 0) + 1
        )
        known_event_types = _STOCK_EVENTS | _FUTURES_EVENTS | _MARKET_EVENTS | _SECTOR_EVENTS
        event_bucket = event_type if event_type in known_event_types else "UNSUPPORTED"
        by_type = self._ingest_false_by_event_type.setdefault(event_bucket, {})
        by_type[reason_code] = by_type.get(reason_code, 0) + 1

        market_bucket = market.upper() if isinstance(market, str) else None
        if market_bucket in {"KOSPI", "KOSDAQ"}:
            by_market = self._ingest_false_by_market.setdefault(market_bucket, {})
            by_market[reason_code] = by_market.get(reason_code, 0) + 1
        self._last_ingest_false_return = {
            "reason_code": reason_code,
            "event_type": event_bucket,
        }
        if market_bucket in {"KOSPI", "KOSDAQ"}:
            self._last_ingest_false_return["market"] = market_bucket
        return False

    def _record_true_return(self) -> bool:
        self._ingest_true_returns += 1
        return True

    @property
    def has_data(self) -> bool:
        return bool(self._stock or self._futures or self._market or self._sector)

    async def ingest_event(self, event: Mapping[str, Any]) -> bool:
        symbol_raw = event.get("symbol")
        event_type = str(event.get("event_type", ""))
        if event_type not in _STOCK_EVENTS | _FUTURES_EVENTS | _MARKET_EVENTS | _SECTOR_EVENTS:
            return self._record_false_return("UNSUPPORTED_EVENT_TYPE", event_type)

        if event_type in _MARKET_EVENTS:
            market_raw = event.get("market")
            if not isinstance(market_raw, str) or not market_raw:
                return self._record_false_return("MARKET_IDENTITY_MISSING", event_type)
            symbol = normalize_consumer_symbol(market_raw)
            asset = "market"
        elif event_type in _SECTOR_EVENTS:
            market_raw = event.get("market")
            if not isinstance(market_raw, str) or not market_raw:
                return self._record_false_return("SECTOR_MARKET_IDENTITY_MISSING", event_type)
            if not isinstance(symbol_raw, str) or not symbol_raw:
                return self._record_false_return("SECTOR_SYMBOL_MISSING", event_type, market=market_raw)
            symbol = _sector_key(market_raw, symbol_raw)
            asset = "sector"
        else:
            if not isinstance(symbol_raw, str) or not symbol_raw:
                return self._record_false_return("SYMBOL_MISSING", event_type)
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
            return self._record_false_return(
                "QUALITY_GATE_BLOCKED", event_type,
                market=(
                    symbol if asset == "market"
                    else market_raw if asset == "sector"
                    else None
                ),
            )

        if event_type in _MARKET_EVENTS:
            market_key = (event_type, symbol)
            previous = self._market_event.get(market_key)
            if previous is not None and not _is_newer_market_event(event, previous):
                await self._publish_bundle(asset=asset, symbol=symbol)
                return self._record_false_return("MARKET_EVENT_NOT_NEWER", event_type, market=symbol)
            self._market_event[market_key] = dict(event)
            snapshot = build_market_snapshot(
                market=symbol,
                program_event=self._market_event.get(("PROGRAM_FLOW", symbol)),
                index_breadth_event=self._market_event.get(("MARKET_INDEX_BREADTH", symbol)),
                investor_event=self._market_event.get(("MARKET_INVESTOR_FLOW", symbol)),
            )
            if snapshot is None:
                return self._record_false_return("MARKET_SNAPSHOT_NOT_BUILT", event_type, market=symbol)
            self._market[symbol] = snapshot
            self._snapshot_generation[key] = self._snapshot_generation.get(key, 0) + 1
            await self.hub.publish(
                self.topic("market", symbol),
                snapshot,
            )
            await self._publish_bundle(asset="market", symbol=symbol)
            await self._refresh_sector_market_reference(symbol)
            return self._record_true_return()

        if event_type in _SECTOR_EVENTS:
            sector_key = symbol
            market_name, sector_code = _split_sector_key(sector_key)
            sector_event_key = (event_type, sector_key)
            previous = self._sector_event.get(sector_event_key)
            if previous is not None and not _is_newer_market_event(event, previous):
                await self._publish_bundle(asset=asset, symbol=symbol)
                return self._record_false_return("SECTOR_EVENT_NOT_NEWER", event_type, market=market_name)
            self._sector_event[sector_event_key] = dict(event)
            snapshot = build_sector_snapshot(
                market=market_name,
                sector_code=sector_code,
                index_event=self._sector_event.get(("SECTOR_INDEX", sector_key)),
                investor_event=self._sector_event.get(("SECTOR_INVESTOR_FLOW", sector_key)),
                market_snapshot=self._market.get(market_name),
            )
            if snapshot is None:
                return self._record_false_return("SECTOR_SNAPSHOT_NOT_BUILT", event_type, market=market_name)
            self._sector[sector_key] = snapshot
            self._snapshot_generation[key] = self._snapshot_generation.get(key, 0) + 1
            await self.hub.publish(self.topic("sector", sector_key), snapshot)
            await self._publish_bundle(asset="sector", symbol=sector_key)
            return self._record_true_return()

        accepted = self.state.ingest(event)
        if not accepted:
            return self._record_false_return("LATEST_EVENT_STATE_REJECTED", event_type)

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
        return self._record_true_return()

    def stock_snapshot(self, symbol: str) -> dict[str, Any] | None:
        value = self._stock.get(normalize_consumer_symbol(symbol))
        return dict(value) if value is not None else None

    def futures_context(self, symbol: str) -> dict[str, Any] | None:
        value = self._futures.get(normalize_consumer_symbol(symbol))
        return dict(value) if value is not None else None

    def market_snapshot_freshness(self, market: str) -> dict[str, Any]:
        """Return freshness status for a cached market snapshot without exposing payloads."""
        value = self._market.get(normalize_consumer_symbol(market))
        return assess_market_snapshot(value, now=self._clock())

    def market_snapshot(self, market: str) -> dict[str, Any] | None:
        normalized = normalize_consumer_symbol(market)
        value = self._market.get(normalized)
        if value is None:
            return None
        freshness = assess_market_snapshot(value, now=self._clock())
        if freshness["status"] == "STALE":
            return None
        # Receipt-time-only snapshots remain visible for diagnostics, but readiness
        # is HOLD until a reviewed source-time fallback policy exists.
        return dict(value)

    def sector_snapshot(self, market: str, sector_code: str) -> dict[str, Any] | None:
        value = self._sector.get(_sector_key(market, sector_code))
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
        elif asset == "market":
            return {
                "feature_version": None,
                "usage_class": "NONE",
                "continuity_status": "NOT_APPLICABLE",
            }
        elif asset == "sector":
            snapshot = self._sector.get(normalized)
            relative = (
                snapshot.get("relative_strength")
                if isinstance(snapshot, Mapping)
                else None
            )
            return {
                "feature_version": "sector-relative-strength-0.1.0",
                "usage_class": "RESEARCH",
                "continuity_status": "NOT_APPLICABLE",
                "relative_strength": relative,
            }
        else:
            raise ValueError("asset must be stock, futures, market or sector")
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
            else (
                "PROGRAM_FLOW",
                "MARKET_INDEX_BREADTH",
                "MARKET_INVESTOR_FLOW",
            )
            if asset == "market"
            else ("SECTOR_INDEX", "SECTOR_INVESTOR_FLOW")
            if asset == "sector"
            else None
        )
        if event_types is None:
            raise ValueError("asset must be stock, futures, market or sector")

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
        freshness_reason = None
        if asset == "market":
            freshness = self.market_snapshot_freshness(normalized)
            cached = self._market.get(normalized)
            snapshot = (
                dict(cached)
                if cached is not None and freshness["status"] != "STALE"
                else None
            )
            if freshness["status"] in {"STALE", "UNVERIFIED"}:
                freshness_reason = freshness["reason_code"]
        else:
            snapshot = self.current_payload(asset=asset, symbol=normalized)
        quality = self.quality_state(asset=asset, symbol=normalized)
        if snapshot is None and not quality["events"]:
            return None

        readiness = evaluate_readiness(
            asset=asset,
            snapshot=snapshot,
            quality_state=quality,
            freshness_reason=freshness_reason,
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
                "market_snapshot": "AVAILABLE",
                "sector_snapshot": "AVAILABLE",
            },
            "market_snapshot_components": {
                "program_flow": "AVAILABLE_DIRECT_RUNTIME",
                "reference_index": "PARTIAL_KOSPI200_CONTEXT_ONLY",
                "primary_market_index": "AVAILABLE_DIRECT_RUNTIME",
                "breadth": "AVAILABLE_DIRECT_RUNTIME",
                "aggregate_investor_flow": "AVAILABLE_DIRECT_RUNTIME",
            },
            "sector_snapshot_components": {
                "sector_index_breadth": "AVAILABLE_DIRECT_RUNTIME",
                "sector_investor_flow": "AVAILABLE_DIRECT_RUNTIME",
                "market_reference": "AVAILABLE_DIRECT_RUNTIME",
                "relative_strength": "RESEARCH",
                "validation_scope": "REPRESENTATIVE_SECTOR_PATHS",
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
                        "market_snapshot",
                        "sector_snapshot",
                    ],
                    "pending": [],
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

    async def _refresh_sector_market_reference(self, market: str) -> None:
        market = normalize_consumer_symbol(market)
        for sector_key in [
            key for key in self._sector
            if key.startswith(f"{market}-")
        ]:
            market_name, sector_code = _split_sector_key(sector_key)
            snapshot = build_sector_snapshot(
                market=market_name,
                sector_code=sector_code,
                index_event=self._sector_event.get(("SECTOR_INDEX", sector_key)),
                investor_event=self._sector_event.get(("SECTOR_INVESTOR_FLOW", sector_key)),
                market_snapshot=self._market.get(market_name),
            )
            if snapshot is None:
                continue
            self._sector[sector_key] = snapshot
            key = ("sector", sector_key)
            self._generation[key] = self._generation.get(key, 0) + 1
            self._snapshot_generation[key] = self._snapshot_generation.get(key, 0) + 1
            await self.hub.publish(self.topic("sector", sector_key), snapshot)
            await self._publish_bundle(asset="sector", symbol=sector_key)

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
        if asset == "market":
            return self.market_snapshot(symbol)
        if asset == "sector":
            return dict(self._sector[symbol]) if symbol in self._sector else None
        raise ValueError("asset must be stock, futures, market or sector")

    @staticmethod
    def bundle_topic(asset: str, symbol: str) -> str:
        if asset not in {"stock", "futures", "market", "sector"}:
            raise ValueError("asset must be stock, futures, market or sector")
        return f"bundle:{asset}:{normalize_consumer_symbol(symbol)}"

    @staticmethod
    def topic(asset: str, symbol: str) -> str:
        if asset not in {"stock", "futures", "market", "sector"}:
            raise ValueError("asset must be stock, futures, market or sector")
        return f"{asset}:{normalize_consumer_symbol(symbol)}"



def _is_newer_market_event(
    candidate: Mapping[str, Any],
    previous: Mapping[str, Any],
) -> bool:
    candidate_time = str(
        candidate.get("source_time") or candidate.get("received_at") or ""
    )
    previous_time = str(
        previous.get("source_time") or previous.get("received_at") or ""
    )
    if candidate_time != previous_time:
        return candidate_time > previous_time

    candidate_lineage = candidate.get("lineage")
    previous_lineage = previous.get("lineage")
    candidate_sequence = (
        int(candidate_lineage.get("store_sequence", -1))
        if isinstance(candidate_lineage, Mapping)
        else -1
    )
    previous_sequence = (
        int(previous_lineage.get("store_sequence", -1))
        if isinstance(previous_lineage, Mapping)
        else -1
    )
    return candidate_sequence > previous_sequence



def _sector_key(market: str, sector_code: str) -> str:
    market_key = normalize_consumer_symbol(market)
    code = normalize_consumer_symbol(sector_code)
    if len(code) != 3 or not code.isdigit():
        raise ValueError("sector_code must be a 3-digit industry code")
    return f"{market_key}-{code}"


def _split_sector_key(value: str) -> tuple[str, str]:
    normalized = normalize_consumer_symbol(value)
    market, sep, sector_code = normalized.partition("-")
    if not sep or len(sector_code) != 3 or not sector_code.isdigit():
        raise ValueError("invalid sector key")
    return market, sector_code
