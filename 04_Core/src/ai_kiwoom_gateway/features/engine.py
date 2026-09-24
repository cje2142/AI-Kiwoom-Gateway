"""Stateful research Feature Engine for stock and KOSPI200 futures."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Mapping

from ai_kiwoom_gateway.features.microstructure import (
    FEATURE_VERSION,
    TradeImbalanceAccumulator,
    canonical_price,
    level1_ofi,
    microprice,
    position_flow_state,
    top_book_imbalance,
)


def _number(value: Decimal | None) -> float | None:
    return float(value) if value is not None else None


def _accepted_for_features(event: Mapping[str, Any] | None) -> bool:
    if event is None:
        return False
    report = event.get("quality_report")
    if not isinstance(report, Mapping):
        return False
    return report.get("gate_action") in {"ACCEPT", "DEGRADED"}


def _continuity(event: Mapping[str, Any] | None) -> str:
    if event is None:
        return "UNKNOWN"
    report = event.get("quality_report")
    if not isinstance(report, Mapping):
        return "UNKNOWN"
    return str(report.get("continuity_status", "UNKNOWN"))


@dataclass
class SymbolFeatureState:
    trade_imbalance: TradeImbalanceAccumulator = field(
        default_factory=TradeImbalanceAccumulator
    )
    previous_top: dict[str, Any] | None = None
    previous_futures_price: Decimal | None = None
    previous_open_interest: int | None = None
    last_ofi: Decimal | None = None
    last_oi_delta: int | None = None
    last_position_flow_state: str | None = None
    continuity_status: str = "UNKNOWN"

    def reset_sequential(self) -> None:
        self.trade_imbalance.reset()
        self.previous_top = None
        self.previous_futures_price = None
        self.previous_open_interest = None
        self.last_ofi = None
        self.last_oi_delta = None
        self.last_position_flow_state = None
        self.continuity_status = "RESET_REQUIRED"


class FeatureEngine:
    def __init__(self) -> None:
        self._state: dict[str, SymbolFeatureState] = {}

    def state(self, symbol: str) -> SymbolFeatureState:
        return self._state.setdefault(symbol, SymbolFeatureState())

    def ingest(self, event: Mapping[str, Any]) -> None:
        symbol = event.get("symbol")
        if not isinstance(symbol, str) or not symbol:
            return
        state = self.state(symbol)
        continuity = _continuity(event)
        if continuity in {"RESET_REQUIRED", "GAP_DETECTED"}:
            state.reset_sequential()
            return
        if not _accepted_for_features(event):
            return
        if continuity == "CONTIGUOUS":
            state.continuity_status = "CONTIGUOUS"

        event_type = event.get("event_type")
        payload = event.get("payload")
        if not isinstance(payload, Mapping):
            return

        if event_type in {"TRADE_PRINT", "FUTURES_TRADE_PRINT"}:
            trade = payload.get("trade")
            if not isinstance(trade, Mapping):
                return
            signed = trade.get(
                "signed_trade_quantity_share",
                trade.get("signed_trade_quantity_contract"),
            )
            if signed is not None:
                state.trade_imbalance.update(int(signed))

        if event_type in {
            "ORDERBOOK_SNAPSHOT",
            "FUTURES_ORDERBOOK_SNAPSHOT",
        }:
            top = _extract_top(payload)
            if top is not None:
                state.last_ofi = level1_ofi(state.previous_top, top)
                state.previous_top = top

        if event_type == "FUTURES_TRADE_PRINT":
            trade = payload.get("trade")
            position = payload.get("position")
            if not isinstance(trade, Mapping) or not isinstance(position, Mapping):
                return
            semantics = str(payload.get("price_sign_semantics", ""))
            price = canonical_price(
                trade.get("current_price_native_signed"),
                sign_semantics=semantics,
            )
            oi = position.get("open_interest_contract")
            if oi is not None:
                oi = int(oi)
            if state.previous_open_interest is not None and oi is not None:
                state.last_oi_delta = oi - state.previous_open_interest
            else:
                state.last_oi_delta = None

            price_delta = (
                price - state.previous_futures_price
                if price is not None and state.previous_futures_price is not None
                else None
            )
            state.last_position_flow_state = position_flow_state(
                price_delta=price_delta,
                open_interest_delta=state.last_oi_delta,
            )
            if price is not None:
                state.previous_futures_price = price
            if oi is not None:
                state.previous_open_interest = oi

    def feature_snapshot(
        self,
        *,
        symbol: str,
        orderbook_event: Mapping[str, Any] | None,
    ) -> dict[str, Any]:
        state = self.state(symbol)
        top = (
            _extract_top(orderbook_event.get("payload", {}))
            if _accepted_for_features(orderbook_event)
            else None
        )
        micro = None
        imbalance = None
        if top is not None:
            micro = microprice(
                bid_price=top["bid_price"],
                ask_price=top["ask_price"],
                bid_quantity=top["bid_quantity"],
                ask_quantity=top["ask_quantity"],
            )
            imbalance = top_book_imbalance(
                top["bid_quantity"],
                top["ask_quantity"],
            )

        return {
            "feature_version": FEATURE_VERSION,
            "usage_class": "RESEARCH",
            "continuity_status": state.continuity_status,
            "trade_imbalance": _number(state.trade_imbalance.ratio),
            "signed_trade_quantity_since_reset": state.trade_imbalance.signed_quantity,
            "absolute_trade_quantity_since_reset": state.trade_imbalance.absolute_quantity,
            "level1_ofi": _number(state.last_ofi),
            "top_book_imbalance": _number(imbalance),
            "microprice": _number(micro),
            "open_interest_delta": state.last_oi_delta,
            "position_flow_state": state.last_position_flow_state,
        }


def _extract_top(payload: Mapping[str, Any]) -> dict[str, Any] | None:
    levels = payload.get("levels")
    if not isinstance(levels, list):
        return None
    level1 = next(
        (item for item in levels if isinstance(item, Mapping) and item.get("level") == 1),
        None,
    )
    if not isinstance(level1, Mapping):
        return None
    ask = level1.get("ask")
    bid = level1.get("bid")
    if not isinstance(ask, Mapping) or not isinstance(bid, Mapping):
        return None

    semantics = str(payload.get("price_sign_semantics", ""))
    ask_price = canonical_price(
        ask.get("price_native_signed", ask.get("price_native_signed_krw")),
        sign_semantics=semantics,
    )
    bid_price = canonical_price(
        bid.get("price_native_signed", bid.get("price_native_signed_krw")),
        sign_semantics=semantics,
    )
    ask_quantity = ask.get(
        "quantity_contract",
        ask.get("quantity_share"),
    )
    bid_quantity = bid.get(
        "quantity_contract",
        bid.get("quantity_share"),
    )
    if ask_price is None or bid_price is None:
        return None
    if ask_quantity is None or bid_quantity is None:
        return None

    return {
        "ask_price": ask_price,
        "bid_price": bid_price,
        "ask_quantity": int(ask_quantity),
        "bid_quantity": int(bid_quantity),
    }
