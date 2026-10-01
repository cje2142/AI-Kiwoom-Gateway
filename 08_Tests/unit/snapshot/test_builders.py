from ai_kiwoom_gateway.features.engine import FeatureEngine
from ai_kiwoom_gateway.snapshot.builders import build_futures_context
from ai_kiwoom_gateway.state.latest_events import LatestEventState


def _event(event_type, payload, seq):
    return {
        "event_type": event_type,
        "symbol": "A016C000",
        "market": "KRX",
        "received_at": f"2026-09-24T10:00:0{seq}+09:00",
        "payload": payload,
        "data_quality": "VERIFIED",
        "quality_report": {
            "gate_action": "ACCEPT",
            "continuity_status": "CONTIGUOUS",
        },
        "lineage": {"store_sequence": seq},
    }


def test_futures_snapshot_exposes_no_participant_inference() -> None:
    state = LatestEventState()
    features = FeatureEngine()

    trade = _event(
        "FUTURES_TRADE_PRINT",
        {
            "trade": {
                "current_price_native_signed": "+100",
                "signed_trade_quantity_contract": 3,
            },
            "market": {
                "cumulative_volume_contract": 100,
                "cumulative_turnover_native": "500",
            },
            "position": {
                "open_interest_contract": 1000,
                "open_interest_previous_day_change_contract": 5,
            },
            "basis": {
                "kospi200_native": "99.8",
                "market_basis_native": "0.2",
                "theoretical_basis_native": "0.1",
                "theoretical_price_native": "99.9",
                "divergence_native": "0.01",
            },
            "price_sign_semantics": "VERIFIED_DIRECTION_PREFIX",
        },
        1,
    )
    book = _event(
        "FUTURES_ORDERBOOK_SNAPSHOT",
        {
            "levels": [{
                "level": 1,
                "ask": {"price_native_signed": "+101", "quantity_contract": 10},
                "bid": {"price_native_signed": "-99", "quantity_contract": 30},
            }],
            "summary": {
                "best_ask_native_signed": "+101",
                "best_bid_native_signed": "-99",
            },
            "price_sign_semantics": "VERIFIED_DIRECTION_PREFIX",
        },
        2,
    )

    for event in (trade, book):
        state.ingest(event)
        features.ingest(event)

    snap = build_futures_context(
        symbol="A016C000",
        state=state,
        features=features,
    )
    assert snap is not None
    assert snap["quote"]["last"] == 100.0
    assert snap["quote"]["best_bid"] == 99.0
    assert snap["quote"]["best_ask"] == 101.0
    assert snap["basis"]["kospi200"] == 99.8
    assert snap["basis"]["theoretical_price"] == 99.9
    assert snap["microstructure"]["microprice"] == 100.5
    assert snap["participant_flow"]["verification_status"] == "HOLD"
    assert snap["participant_flow"]["foreign_net_buy"] is None


def test_pending_price_semantics_blocks_price_features() -> None:
    state = LatestEventState()
    features = FeatureEngine()
    book = _event(
        "FUTURES_ORDERBOOK_SNAPSHOT",
        {
            "levels": [{
                "level": 1,
                "ask": {"price_native_signed": "+101", "quantity_contract": 10},
                "bid": {"price_native_signed": "-99", "quantity_contract": 30},
            }],
            "summary": {
                "best_ask_native_signed": "+101",
                "best_bid_native_signed": "-99",
            },
            "price_sign_semantics": "PENDING_DIRECT_RUNTIME",
        },
        1,
    )
    state.ingest(book)
    features.ingest(book)
    snap = build_futures_context(
        symbol="A016C000",
        state=state,
        features=features,
    )
    assert snap["quote"]["best_bid"] is None
    assert snap["quote"]["best_ask"] is None
    assert snap["microstructure"]["microprice"] is None
    assert snap["microstructure"]["ofi"] is None


def test_futures_basis_price_fields_use_canonical_price_sign_semantics() -> None:
    state = LatestEventState()
    features = FeatureEngine()
    trade = _event(
        "FUTURES_TRADE_PRINT",
        {
            "trade": {
                "current_price_native_signed": "-1078.25",
                "signed_trade_quantity_contract": 1,
            },
            "market": {
                "cumulative_volume_contract": 100,
                "cumulative_turnover_native": "500",
            },
            "position": {
                "open_interest_contract": 1000,
                "open_interest_previous_day_change_contract": 5,
            },
            "basis": {
                "kospi200_native": "-1073.06",
                "market_basis_native": "+5.19",
                "theoretical_basis_native": "+6.07",
                "theoretical_price_native": "-1079.13",
                "divergence_native": "-0.08",
            },
            "price_sign_semantics": "VERIFIED_DIRECTION_PREFIX",
        },
        1,
    )
    state.ingest(trade)
    features.ingest(trade)
    snap = build_futures_context(
        symbol="A016C000",
        state=state,
        features=features,
    )
    assert snap is not None
    assert snap["quote"]["last"] == 1078.25
    assert snap["basis"]["kospi200"] == 1073.06
    assert snap["basis"]["theoretical_price"] == 1079.13
    assert snap["basis"]["market_basis"] == 5.19
    assert snap["basis"]["divergence"] == -0.08
