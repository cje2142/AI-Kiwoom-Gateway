import pytest

from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime


def _event(*, event_type, seq, price="+100", gate="ACCEPT", quality="VERIFIED"):
    if event_type == "FUTURES_TRADE_PRINT":
        payload = {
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
        }
    else:
        payload = {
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
        }
    return {
        "event_type": event_type,
        "symbol": "A016C000",
        "market": "KRX",
        "source_time": f"2026-09-24T10:00:0{seq}+09:00",
        "received_at": f"2026-09-24T10:00:0{seq}+09:00",
        "payload": payload,
        "data_quality": quality,
        "quality_report": {
            "gate_action": gate,
            "continuity_status": "CONTIGUOUS",
        },
        "lineage": {"store_sequence": seq},
    }


@pytest.mark.asyncio
async def test_blocked_event_updates_quality_but_not_snapshot() -> None:
    runtime = ConsumerRuntime()
    await runtime.ingest_event(_event(
        event_type="FUTURES_TRADE_PRINT",
        seq=1,
        price="+100",
    ))
    assert runtime.futures_context("A016C000")["quote"]["last"] == 100.0

    accepted = await runtime.ingest_event(_event(
        event_type="FUTURES_TRADE_PRINT",
        seq=2,
        price="+999",
        gate="BLOCK",
        quality="INVALID",
    ))
    assert accepted is False
    assert runtime.futures_context("A016C000")["quote"]["last"] == 100.0

    quality = runtime.quality_state(
        asset="futures",
        symbol="A016C000",
    )
    assert quality["events"][0]["data_quality"] == "INVALID"
    assert quality["events"][0]["gate_action"] == "BLOCK"


@pytest.mark.asyncio
async def test_runtime_builds_futures_context_after_trade_and_book() -> None:
    runtime = ConsumerRuntime()
    await runtime.ingest_event(_event(
        event_type="FUTURES_TRADE_PRINT",
        seq=1,
    ))
    await runtime.ingest_event(_event(
        event_type="FUTURES_ORDERBOOK_SNAPSHOT",
        seq=2,
    ))
    snapshot = runtime.futures_context("a016c000")
    assert snapshot["quote"]["last"] == 100.0
    assert snapshot["quote"]["best_bid"] == 99.0
    assert snapshot["quote"]["best_ask"] == 101.0
    assert snapshot["microstructure"]["microprice"] == 100.5
