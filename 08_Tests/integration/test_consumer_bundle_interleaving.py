"""Characterize ConsumerRuntime.bundle() during deterministic event interleaving.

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
    interleaved = False

    def interleave_real_event(*, asset, symbol):
        nonlocal interleaved
        if not interleaved:
            # A real ConsumerRuntime event ingestion occurs after bundle()
            # has obtained its cached payload but before it reads quality/features.
            interleaved = True
            asyncio.run(runtime.ingest_event(_book(
                ask_price=111,
                bid_price=109,
                ask_quantity=10,
                bid_quantity=90,
                seq=3,
            )))
        # Nested bundle publication from ingest_event also calls this method;
        # the one-shot guard above prevents recursive event injection.
        return original_quality_state(asset=asset, symbol=symbol)

    monkeypatch.setattr(runtime, "quality_state", interleave_real_event)

    bundle = runtime.bundle(asset="futures", symbol="A016C000")

    # The outer call retains the cached snapshot object obtained before ingestion.
    assert bundle["snapshot"]["quote"]["best_bid"] == 99.0
    assert bundle["snapshot"]["microstructure"]["microprice"] == 100.5
    # The outer call reads the feature state after the newer accepted event.
    assert bundle["features"]["microprice"] == 110.8
    # The bundle counters and quality row reflect the newer accepted event,
    # while the cached snapshot above still reflects sequence 2.
    assert bundle["generation"] == 3
    assert bundle["snapshot_generation"] == 3
    orderbook_quality = next(
        row for row in bundle["quality"]["events"]
        if row["event_type"] == "FUTURES_ORDERBOOK_SNAPSHOT"
    )
    assert orderbook_quality["store_sequence"] == 3
    assert orderbook_quality["source_time"] == "2026-09-24T10:00:03+09:00"
    # This characterization remains synthetic and read-only.
    assert bundle["constraints"]["read_only"] is True
    assert bundle["constraints"]["execution_enabled"] is False
