"""Characterize ConsumerRuntime.bundle() during deterministic interleaved state updates.

This test documents the current mixed-generation possibility; it does not authorize
trading or define the final public consistency contract.
"""

import asyncio

from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime


def _trade():
    return {
        "event_type": "FUTURES_TRADE_PRINT",
        "symbol": "A016C000",
        "market": "KRX",
        "source_time": "2026-09-24T10:00:01+09:00",
        "received_at": "2026-09-24T10:00:01+09:00",
        "payload": {
            "trade": {
                "current_price_native_signed": "+100",
                "signed_trade_quantity_contract": 2,
            },
            "market": {
                "cumulative_volume_contract": 100,
                "cumulative_turnover_native": "1000",
            },
            "position": {
                "open_interest_contract": 500,
                "open_interest_previous_day_change_contract": 5,
            },
            "basis": {},
            "price_sign_semantics": "VERIFIED_DIRECTION_PREFIX",
        },
        "data_quality": "VERIFIED",
        "quality_report": {
            "gate_action": "ACCEPT",
            "continuity_status": "CONTIGUOUS",
        },
        "lineage": {"store_sequence": 1},
    }


def _book(*, ask_price, bid_price, ask_quantity, bid_quantity, seq):
    stamp = f"2026-09-24T10:00:0{seq}+09:00"
    return {
        "event_type": "FUTURES_ORDERBOOK_SNAPSHOT",
        "symbol": "A016C000",
        "market": "KRX",
        "source_time": stamp,
        "received_at": stamp,
        "payload": {
            "levels": [{
                "level": 1,
                "ask": {
                    "price_native_signed": f"+{ask_price}",
                    "quantity_contract": ask_quantity,
                },
                "bid": {
                    "price_native_signed": f"-{bid_price}",
                    "quantity_contract": bid_quantity,
                },
            }],
            "summary": {
                "best_ask_native_signed": f"+{ask_price}",
                "best_bid_native_signed": f"-{bid_price}",
            },
            "price_sign_semantics": "VERIFIED_DIRECTION_PREFIX",
        },
        "data_quality": "VERIFIED",
        "quality_report": {
            "gate_action": "ACCEPT",
            "continuity_status": "CONTIGUOUS",
        },
        "lineage": {"store_sequence": seq},
    }


def test_bundle_can_mix_cached_snapshot_with_newer_feature_state(monkeypatch):
    runtime = ConsumerRuntime()
    asyncio.run(runtime.ingest_event(_trade()))
    asyncio.run(runtime.ingest_event(_book(
        ask_price=101,
        bid_price=99,
        ask_quantity=10,
        bid_quantity=30,
        seq=2,
    )))

    original_quality_state = runtime.quality_state

    def interleave_update(*, asset, symbol):
        # Deterministically model an accepted event arriving after bundle()
        # obtains current_payload(), but before it obtains quality_state().
        newer_book = _book(
            ask_price=111,
            bid_price=109,
            ask_quantity=10,
            bid_quantity=90,
            seq=3,
        )
        assert runtime.state.ingest(newer_book) is True
        runtime.features.ingest(newer_book)
        return original_quality_state(asset=asset, symbol=symbol)

    monkeypatch.setattr(runtime, "quality_state", interleave_update)

    bundle = runtime.bundle(asset="futures", symbol="A016C000")

    # Snapshot remains the cached generation built from the older book.
    assert bundle["snapshot"]["quote"]["best_bid"] == 99.0
    # Features are recomputed from the newer latest-event/feature state.
    assert bundle["features"]["microprice"] == 110.8
    assert bundle["snapshot"]["microstructure"]["microprice"] != bundle["features"]["microprice"]
    # This characterization is deliberately read-only and synthetic.
    assert bundle["constraints"]["read_only"] is True
    assert bundle["constraints"]["execution_enabled"] is False
