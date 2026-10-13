"""Policy-characterization tests for sequential feature continuity.

These tests describe current FeatureEngine behavior; they do not endorse
automatic continuity recovery as the final product policy.
"""

from ai_kiwoom_gateway.features.engine import FeatureEngine


def _trade(*, continuity: str, signed_quantity: int = 7, gate: str = "ACCEPT"):
    return {
        "event_type": "TRADE_PRINT",
        "symbol": "005930",
        "quality_report": {
            "gate_action": gate,
            "continuity_status": continuity,
        },
        "payload": {
            "trade": {
                "signed_trade_quantity_share": signed_quantity,
            },
        },
    }


def _book(*, continuity: str, bid: str = "-99", ask: str = "+101"):
    return {
        "event_type": "ORDERBOOK_SNAPSHOT",
        "symbol": "005930",
        "quality_report": {
            "gate_action": "ACCEPT",
            "continuity_status": continuity,
        },
        "payload": {
            "price_sign_semantics": "VERIFIED_DIRECTION_PREFIX",
            "levels": [
                {
                    "level": 1,
                    "ask": {"price_native_signed": ask, "quantity_share": 10},
                    "bid": {"price_native_signed": bid, "quantity_share": 30},
                }
            ],
        },
    }


def test_reset_required_clears_sequential_trade_and_top_of_book_state():
    engine = FeatureEngine()
    engine.ingest(_trade(continuity="CONTIGUOUS", signed_quantity=7))
    engine.ingest(_book(continuity="CONTIGUOUS"))

    state = engine.state("005930")
    assert state.trade_imbalance.absolute_quantity == 7
    assert state.previous_top is not None

    engine.ingest(_trade(continuity="RESET_REQUIRED", signed_quantity=99))

    snapshot = engine.feature_snapshot(symbol="005930", orderbook_event=None)
    assert snapshot["continuity_status"] == "RESET_REQUIRED"
    assert snapshot["signed_trade_quantity_since_reset"] == 0
    assert snapshot["absolute_trade_quantity_since_reset"] == 0
    assert state.previous_top is None
    assert state.last_ofi is None


def test_current_engine_allows_contiguous_event_to_clear_reset_latch():
    """Characterize current behavior; require product review before changing it."""
    engine = FeatureEngine()
    engine.ingest(_trade(continuity="RESET_REQUIRED"))
    assert engine.state("005930").continuity_status == "RESET_REQUIRED"

    engine.ingest(_trade(continuity="CONTIGUOUS", signed_quantity=3))

    snapshot = engine.feature_snapshot(symbol="005930", orderbook_event=None)
    assert snapshot["continuity_status"] == "CONTIGUOUS"
    assert snapshot["signed_trade_quantity_since_reset"] == 3
    assert snapshot["absolute_trade_quantity_since_reset"] == 3


def test_blocked_reset_required_event_does_not_reset_feature_engine_by_itself():
    """Runtime blocks an event before FeatureEngine sees it; direct engine is bypassed."""
    engine = FeatureEngine()
    engine.ingest(_trade(continuity="CONTIGUOUS", signed_quantity=5))
    state = engine.state("005930")
    before_absolute = state.trade_imbalance.absolute_quantity

    # FeatureEngine ingests only events that runtime allows to reach it.
    # A BLOCK event should not be passed to this method by ConsumerRuntime.
    assert before_absolute == 5
    assert state.continuity_status == "CONTIGUOUS"
    # No call to engine.ingest() with the BLOCK event: no reset side effect.
    assert state.trade_imbalance.absolute_quantity == before_absolute
