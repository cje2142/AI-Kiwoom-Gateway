"""Deterministic microstructure features. No strategy or signal logic."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping


FEATURE_VERSION = "microstructure-0.1.0"
USAGE_CLASS = "RESEARCH"


def decimal_or_none(value: Any) -> Decimal | None:
    if value is None:
        return None
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    return result if result.is_finite() else None


def canonical_price(
    native_value: Any,
    *,
    sign_semantics: str,
) -> Decimal | None:
    value = decimal_or_none(native_value)
    if value is None:
        return None
    if sign_semantics == "VERIFIED_DIRECTION_PREFIX":
        return abs(value)
    if sign_semantics == "VERIFIED_UNSIGNED":
        return value
    return None


def top_book_imbalance(
    bid_quantity: int | None,
    ask_quantity: int | None,
) -> Decimal | None:
    if bid_quantity is None or ask_quantity is None:
        return None
    total = Decimal(bid_quantity + ask_quantity)
    if total == 0:
        return None
    return Decimal(bid_quantity - ask_quantity) / total


def microprice(
    *,
    bid_price: Decimal | None,
    ask_price: Decimal | None,
    bid_quantity: int | None,
    ask_quantity: int | None,
) -> Decimal | None:
    if (
        bid_price is None
        or ask_price is None
        or bid_quantity is None
        or ask_quantity is None
    ):
        return None
    total = bid_quantity + ask_quantity
    if total <= 0:
        return None
    return (
        ask_price * Decimal(bid_quantity)
        + bid_price * Decimal(ask_quantity)
    ) / Decimal(total)


def level1_ofi(
    previous: Mapping[str, Any] | None,
    current: Mapping[str, Any],
) -> Decimal | None:
    if previous is None:
        return None

    pb0 = decimal_or_none(previous.get("bid_price"))
    pa0 = decimal_or_none(previous.get("ask_price"))
    qb0 = previous.get("bid_quantity")
    qa0 = previous.get("ask_quantity")
    pb1 = decimal_or_none(current.get("bid_price"))
    pa1 = decimal_or_none(current.get("ask_price"))
    qb1 = current.get("bid_quantity")
    qa1 = current.get("ask_quantity")
    if None in (pb0, pa0, qb0, qa0, pb1, pa1, qb1, qa1):
        return None

    value = Decimal(0)
    if pb1 >= pb0:
        value += Decimal(qb1)
    if pb1 <= pb0:
        value -= Decimal(qb0)
    if pa1 <= pa0:
        value -= Decimal(qa1)
    if pa1 >= pa0:
        value += Decimal(qa0)
    return value


@dataclass
class TradeImbalanceAccumulator:
    signed_quantity: int = 0
    absolute_quantity: int = 0

    def reset(self) -> None:
        self.signed_quantity = 0
        self.absolute_quantity = 0

    def update(self, signed_trade_quantity: int) -> None:
        self.signed_quantity += int(signed_trade_quantity)
        self.absolute_quantity += abs(int(signed_trade_quantity))

    @property
    def ratio(self) -> Decimal | None:
        if self.absolute_quantity == 0:
            return None
        return Decimal(self.signed_quantity) / Decimal(self.absolute_quantity)


def position_flow_state(
    *,
    price_delta: Decimal | None,
    open_interest_delta: int | None,
) -> str | None:
    if price_delta is None or open_interest_delta is None:
        return None
    if price_delta > 0 and open_interest_delta > 0:
        return "NEW_LONG"
    if price_delta < 0 and open_interest_delta > 0:
        return "NEW_SHORT"
    if price_delta > 0 and open_interest_delta < 0:
        return "SHORT_COVERING"
    if price_delta < 0 and open_interest_delta < 0:
        return "LONG_LIQUIDATION"
    return "UNCLASSIFIED"
