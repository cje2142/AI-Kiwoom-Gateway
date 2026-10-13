"""Consumer-safe Stock/Futures snapshots built from Final Common Events."""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Mapping

from ai_kiwoom_gateway.features.engine import FeatureEngine
from ai_kiwoom_gateway.features.microstructure import canonical_price
from ai_kiwoom_gateway.state.latest_events import LatestEventState


def _num(value: Any) -> float | None:
    if value is None:
        return None
    return float(Decimal(str(value)))


def _price(payload: Mapping[str, Any], native: Any) -> float | None:
    value = canonical_price(
        native,
        sign_semantics=str(payload.get("price_sign_semantics", "")),
    )
    return float(value) if value is not None else None


def build_futures_context(
    *,
    symbol: str,
    state: LatestEventState,
    features: FeatureEngine,
) -> dict[str, Any] | None:
    trade = state.get("FUTURES_TRADE_PRINT", symbol)
    book = state.get("FUTURES_ORDERBOOK_SNAPSHOT", symbol)
    if trade is None and book is None:
        return None

    tp = trade.get("payload", {}) if trade else {}
    bp = book.get("payload", {}) if book else {}
    t = tp.get("trade", {}) if isinstance(tp, Mapping) else {}
    m = tp.get("market", {}) if isinstance(tp, Mapping) else {}
    p = tp.get("position", {}) if isinstance(tp, Mapping) else {}
    b = tp.get("basis", {}) if isinstance(tp, Mapping) else {}
    summary = bp.get("summary", {}) if isinstance(bp, Mapping) else {}

    snapshot_time = max(
        x["received_at"] for x in (trade, book) if x is not None
    )
    f = features.feature_snapshot(symbol=symbol, orderbook_event=book)

    return {
        "symbol": symbol,
        "name": None,
        "snapshot_time": snapshot_time,
        "quote": {
            "last": _price(tp, t.get("current_price_native_signed")) if trade else None,
            "best_bid": _price(bp, summary.get("best_bid_native_signed")) if book else None,
            "best_ask": _price(bp, summary.get("best_ask_native_signed")) if book else None,
            "signed_trade_volume": t.get("signed_trade_quantity_contract"),
            "cumulative_volume": m.get("cumulative_volume_contract"),
            "cumulative_turnover": _num(m.get("cumulative_turnover_native")),
        },
        "position": {
            "open_interest": p.get("open_interest_contract"),
            "open_interest_change": f["open_interest_delta"],
            "open_interest_previous_day_change": p.get(
                "open_interest_previous_day_change_contract"
            ),
        },
        "basis": {
            "kospi200": _price(tp, b.get("kospi200_native")) if trade else None,
            "market_basis": _num(b.get("market_basis_native")),
            "theoretical_basis": _num(b.get("theoretical_basis_native")),
            "theoretical_price": _price(tp, b.get("theoretical_price_native")) if trade else None,
            "divergence": _num(b.get("divergence_native")),
        },
        "participant_flow": {
            "foreign_net_buy": None,
            "institution_net_buy": None,
            "verification_status": "HOLD",
            "source_id": None,
        },
        "microstructure": {
            "ofi": f["level1_ofi"],
            "trade_imbalance": f["trade_imbalance"],
            "microprice": f["microprice"],
            "position_flow_state": f["position_flow_state"],
            "feature_version": f["feature_version"],
        },
        "feature_refs": [f["feature_version"]],
        "data_quality": {
            "trade": trade.get("data_quality") if trade else "MISSING",
            "orderbook": book.get("data_quality") if book else "MISSING",
            "continuity": f["continuity_status"],
            "feature_usage_class": f["usage_class"],
        },
    }


def build_stock_snapshot(
    *,
    symbol: str,
    state: LatestEventState,
    features: FeatureEngine,
) -> dict[str, Any] | None:
    trade = state.get("TRADE_PRINT", symbol)
    book = state.get("ORDERBOOK_SNAPSHOT", symbol)
    if trade is None and book is None:
        return None

    tp = trade.get("payload", {}) if trade else {}
    bp = book.get("payload", {}) if book else {}
    t = tp.get("trade", {}) if isinstance(tp, Mapping) else {}
    m = tp.get("market", {}) if isinstance(tp, Mapping) else {}
    summary = bp.get("summary", {}) if isinstance(bp, Mapping) else {}
    levels = bp.get("levels", []) if isinstance(bp, Mapping) else []
    level1 = (
        next(
            (
                item
                for item in levels
                if isinstance(item, Mapping) and item.get("level") == 1
            ),
            None,
        )
        if isinstance(levels, list)
        else None
    )
    level1_bid = level1.get("bid") if isinstance(level1, Mapping) else None
    level1_ask = level1.get("ask") if isinstance(level1, Mapping) else None
    best_bid_native = summary.get("best_bid_native_signed_krw")
    best_ask_native = summary.get("best_ask_native_signed_krw")
    if best_bid_native is None and isinstance(level1_bid, Mapping):
        best_bid_native = level1_bid.get(
            "price_native_signed_krw",
            level1_bid.get("price_native_signed"),
        )
    if best_ask_native is None and isinstance(level1_ask, Mapping):
        best_ask_native = level1_ask.get(
            "price_native_signed_krw",
            level1_ask.get("price_native_signed"),
        )
    snapshot_time = max(
        x["received_at"] for x in (trade, book) if x is not None
    )
    f = features.feature_snapshot(symbol=symbol, orderbook_event=book)

    last = _price(tp, t.get("current_price_native_signed_krw")) if trade else None
    best_bid = _price(bp, best_bid_native) if book else None
    best_ask = _price(bp, best_ask_native) if book else None
    spread = (
        best_ask - best_bid
        if best_ask is not None and best_bid is not None
        else None
    )
    spread_pct = (
        spread / last * 100
        if spread is not None and last not in (None, 0)
        else None
    )

    return {
        "symbol": symbol,
        "name": None,
        "market": trade.get("market") if trade else book.get("market", "KRX"),
        "snapshot_time": snapshot_time,
        "quote": {
            "last": last,
            "change_pct": _num(t.get("change_pct")),
            "best_bid": best_bid,
            "best_ask": best_ask,
            "spread": spread,
            "spread_pct": spread_pct,
        },
        "volume": {
            "cumulative_volume": m.get("cumulative_volume_share"),
            "cumulative_turnover": m.get("cumulative_turnover_krw"),
            "execution_strength": None,
        },
        "investor_flow": {
            "foreign_net_buy_amount": None,
            "institution_net_buy_amount": None,
            "foreign_net_buy_quantity": None,
            "institution_net_buy_quantity": None,
        },
        "microstructure": {
            "ofi": f["level1_ofi"],
            "trade_imbalance": f["trade_imbalance"],
            "microprice": f["microprice"],
            "execution_pressure": f["top_book_imbalance"],
            "feature_version": f["feature_version"],
        },
        "feature_refs": [f["feature_version"]],
        "data_quality": {
            "trade": trade.get("data_quality") if trade else "MISSING",
            "orderbook": book.get("data_quality") if book else "MISSING",
            "continuity": f["continuity_status"],
            "feature_usage_class": f["usage_class"],
        },
    }
