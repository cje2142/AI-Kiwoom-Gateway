import pytest

from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime


def _trade(*, seq=1, gate="ACCEPT", quality="VERIFIED", price="+100"):
    return {
        "event_type": "FUTURES_TRADE_PRINT",
        "symbol": "A016C000",
        "market": "KRX",
        "source_time": f"2026-09-24T10:00:0{seq}+09:00",
        "received_at": f"2026-09-24T10:00:0{seq}+09:00",
        "payload": {
            "trade": {
                "current_price_native_signed": price,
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
        "data_quality": quality,
        "quality_report": {
            "gate_action": gate,
            "continuity_status": "CONTIGUOUS",
        },
        "lineage": {"store_sequence": seq},
    }


def _book(*, seq=2, gate="ACCEPT", quality="VERIFIED"):
    return {
        "event_type": "FUTURES_ORDERBOOK_SNAPSHOT",
        "symbol": "A016C000",
        "market": "KRX",
        "source_time": f"2026-09-24T10:00:0{seq}+09:00",
        "received_at": f"2026-09-24T10:00:0{seq}+09:00",
        "payload": {
            "levels": [{
                "level": 1,
                "ask": {
                    "price_native_signed": "+101",
                    "quantity_contract": 10,
                },
                "bid": {
                    "price_native_signed": "-99",
                    "quantity_contract": 30,
                },
            }],
            "summary": {
                "best_ask_native_signed": "+101",
                "best_bid_native_signed": "-99",
            },
            "price_sign_semantics": "VERIFIED_DIRECTION_PREFIX",
        },
        "data_quality": quality,
        "quality_report": {
            "gate_action": gate,
            "continuity_status": "CONTIGUOUS",
        },
        "lineage": {"store_sequence": seq},
    }


@pytest.mark.asyncio
async def test_bundle_ready_then_hold_without_overwriting_snapshot() -> None:
    runtime = ConsumerRuntime()
    await runtime.ingest_event(_trade())
    await runtime.ingest_event(_book())

    ready = runtime.bundle(asset="futures", symbol="A016C000")
    assert ready["readiness"]["state"] == "READY"
    assert ready["generation"] == 2
    assert ready["snapshot_generation"] == 2
    assert ready["snapshot"]["quote"]["last"] == 100.0

    await runtime.ingest_event(_trade(
        seq=3,
        gate="BLOCK",
        quality="INVALID",
        price="+999",
    ))
    hold = runtime.bundle(asset="futures", symbol="A016C000")
    assert hold["readiness"]["state"] == "HOLD"
    assert hold["generation"] == 3
    assert hold["snapshot_generation"] == 2
    assert hold["snapshot"]["quote"]["last"] == 100.0
    assert hold["constraints"]["execution_enabled"] is False


@pytest.mark.asyncio
async def test_bundle_websocket_topic_receives_quality_only_change() -> None:
    runtime = ConsumerRuntime()
    await runtime.ingest_event(_trade())
    await runtime.ingest_event(_book())
    queue = await runtime.hub.subscribe(
        runtime.bundle_topic("futures", "A016C000")
    )

    await runtime.ingest_event(_trade(
        seq=3,
        gate="BLOCK",
        quality="INVALID",
    ))
    message = await queue.get()
    assert message["generation"] == 3
    assert message["snapshot_generation"] == 2
    assert message["readiness"]["state"] == "HOLD"
