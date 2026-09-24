from decimal import Decimal

from ai_kiwoom_gateway.features.microstructure import (
    TradeImbalanceAccumulator,
    level1_ofi,
    microprice,
    position_flow_state,
    top_book_imbalance,
)


def test_trade_imbalance_since_reset() -> None:
    x = TradeImbalanceAccumulator()
    x.update(10)
    x.update(-4)
    assert x.signed_quantity == 6
    assert x.absolute_quantity == 14
    assert x.ratio == Decimal(6) / Decimal(14)
    x.reset()
    assert x.ratio is None


def test_microprice_and_book_imbalance() -> None:
    assert microprice(
        bid_price=Decimal("100"),
        ask_price=Decimal("101"),
        bid_quantity=30,
        ask_quantity=10,
    ) == Decimal("100.75")
    assert top_book_imbalance(30, 10) == Decimal("0.5")


def test_level1_ofi_uses_sequential_absolute_snapshots() -> None:
    previous = {
        "bid_price": Decimal("100"),
        "ask_price": Decimal("101"),
        "bid_quantity": 10,
        "ask_quantity": 12,
    }
    current = {
        "bid_price": Decimal("100"),
        "ask_price": Decimal("101"),
        "bid_quantity": 15,
        "ask_quantity": 9,
    }
    assert level1_ofi(previous, current) == Decimal(8)


def test_position_flow_state_matrix() -> None:
    assert position_flow_state(price_delta=Decimal("1"), open_interest_delta=2) == "NEW_LONG"
    assert position_flow_state(price_delta=Decimal("-1"), open_interest_delta=2) == "NEW_SHORT"
    assert position_flow_state(price_delta=Decimal("1"), open_interest_delta=-2) == "SHORT_COVERING"
    assert position_flow_state(price_delta=Decimal("-1"), open_interest_delta=-2) == "LONG_LIQUIDATION"
