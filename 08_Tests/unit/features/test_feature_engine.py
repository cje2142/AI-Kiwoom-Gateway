from ai_kiwoom_gateway.features.engine import FeatureEngine


def _event(event_type, payload, seq, continuity="CONTIGUOUS"):
    return {
        "event_type": event_type,
        "symbol": "A016C000",
        "payload": payload,
        "data_quality": "VERIFIED",
        "quality_report": {
            "gate_action": "ACCEPT",
            "continuity_status": continuity,
        },
        "lineage": {"store_sequence": seq},
    }


def test_feature_engine_resets_sequential_features_on_gap() -> None:
    engine = FeatureEngine()
    engine.ingest(_event(
        "FUTURES_TRADE_PRINT",
        {
            "trade": {
                "signed_trade_quantity_contract": 5,
                "current_price_native_signed": "+100",
            },
            "position": {"open_interest_contract": 1000},
            "price_sign_semantics": "VERIFIED_DIRECTION_PREFIX",
        },
        1,
    ))
    engine.ingest(_event(
        "FUTURES_TRADE_PRINT",
        {
            "trade": {
                "signed_trade_quantity_contract": -2,
                "current_price_native_signed": "+101",
            },
            "position": {"open_interest_contract": 1005},
            "price_sign_semantics": "VERIFIED_DIRECTION_PREFIX",
        },
        2,
    ))
    before = engine.feature_snapshot(symbol="A016C000", orderbook_event=None)
    assert before["trade_imbalance"] == 3 / 7
    assert before["open_interest_delta"] == 5
    assert before["position_flow_state"] == "NEW_LONG"

    engine.ingest(_event(
        "FUTURES_TRADE_PRINT",
        {},
        3,
        continuity="RESET_REQUIRED",
    ))
    after = engine.feature_snapshot(symbol="A016C000", orderbook_event=None)
    assert after["trade_imbalance"] is None
    assert after["open_interest_delta"] is None
    assert after["continuity_status"] == "RESET_REQUIRED"
