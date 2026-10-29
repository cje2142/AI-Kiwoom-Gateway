from datetime import datetime, timedelta

import pytest

from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime


_TEST_NOW = datetime.fromisoformat("2026-09-24T10:07:00+09:00")


def _runtime() -> ConsumerRuntime:
    return ConsumerRuntime(clock=lambda: _TEST_NOW)


def _program(source_time, row_index, total=10, gate="DEGRADED", quality="PARTIAL"):
    return {
        "event_type": "PROGRAM_FLOW",
        "symbol": None,
        "market": "KOSPI",
        "source_time": source_time,
        "received_at": (datetime.fromisoformat(source_time) + timedelta(seconds=1)).isoformat(),
        "data_quality": quality,
        "quality_report": {
            "gate_action": gate,
            "continuity_status": "NOT_APPLICABLE",
        },
        "lineage": {
            "store_sequence": 5,
            "row_index": row_index,
        },
        "payload": {
            "arbitrage": {"net_buy_amount": 1},
            "non_arbitrage": {"net_buy_amount": 2},
            "total": {"net_buy_amount": total},
            "context": {
                "kospi200_index_point": "1126.12",
                "basis": "0.15",
            },
        },
    }


@pytest.mark.asyncio
async def test_market_runtime_keeps_latest_source_time_not_largest_row_index() -> None:
    runtime = _runtime()
    assert await runtime.ingest_event(_program(
        "2026-09-24T10:05:00+09:00", 0, total=100
    ))
    assert not await runtime.ingest_event(_program(
        "2026-09-24T10:04:00+09:00", 1, total=999
    ))
    snapshot = runtime.market_snapshot("KOSPI")
    assert snapshot["program_flow"]["total_net_buy"] == 100


@pytest.mark.asyncio
async def test_market_bundle_is_degraded_when_market_components_missing() -> None:
    runtime = ConsumerRuntime()
    await runtime.ingest_event(_program(
        "2026-09-24T10:05:00+09:00", 0
    ))
    bundle = runtime.bundle(asset="market", symbol="KOSPI")
    assert bundle["readiness"]["state"] == "DEGRADED"
    assert any(
        reason.startswith("MARKET_COMPONENT_BREADTH_")
        for reason in bundle["readiness"]["reasons"]
    )
    assert bundle["features"]["usage_class"] == "NONE"


@pytest.mark.asyncio
async def test_blocked_market_event_does_not_replace_last_snapshot() -> None:
    runtime = ConsumerRuntime()
    await runtime.ingest_event(_program(
        "2026-09-24T10:05:00+09:00", 0, total=100
    ))
    accepted = await runtime.ingest_event(_program(
        "2026-09-24T10:06:00+09:00",
        0,
        total=999,
        gate="BLOCK",
        quality="INVALID",
    ))
    assert accepted is False
    assert runtime.market_snapshot("KOSPI")["program_flow"]["total_net_buy"] == 100
    bundle = runtime.bundle(asset="market", symbol="KOSPI")
    assert bundle["readiness"]["state"] == "HOLD"
