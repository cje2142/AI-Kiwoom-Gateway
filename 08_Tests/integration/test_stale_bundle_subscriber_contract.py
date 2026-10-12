"""Synthetic baseline for stale market/sector bundle subscriber notifications.

These tests characterize the current runtime before the notification contract is
approved. They intentionally do not change runtime behavior or assert the
proposed future contract.
"""

import asyncio

import pytest

from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime


def _market_program(*, source_time, seq, gate="ACCEPT", total=100):
    return {
        "event_type": "PROGRAM_FLOW",
        "symbol": None,
        "market": "KOSPI",
        "source_time": source_time,
        "received_at": source_time,
        "data_quality": "INVALID" if gate == "BLOCK" else "PARTIAL",
        "quality_report": {
            "gate_action": gate,
            "continuity_status": "NOT_APPLICABLE",
        },
        "lineage": {"store_sequence": seq, "row_index": seq},
        "payload": {
            "arbitrage": {"net_buy_amount": 10},
            "non_arbitrage": {"net_buy_amount": 20},
            "total": {"net_buy_amount": total},
            "context": {"kospi200_index_point": "1126.12", "basis": "0.15"},
        },
    }


def _sector_index(*, source_time, seq, gate="ACCEPT", value="100"):
    return {
        "event_type": "SECTOR_INDEX",
        "symbol": "013",
        "market": "KOSPI",
        "source_time": source_time,
        "received_at": source_time,
        "data_quality": "INVALID" if gate == "BLOCK" else "PARTIAL",
        "quality_report": {
            "gate_action": gate,
            "continuity_status": "NOT_APPLICABLE",
        },
        "lineage": {"store_sequence": seq},
        "payload": {
            "scope": {"sector_code": "013", "is_market_aggregate": False},
            "index": {
                "name": "013",
                "value": value,
                "change": "1",
                "change_pct": "2.0",
                "volume_native": 1,
                "turnover_native": 1,
            },
            "breadth": {
                "advancers": 2,
                "decliners": 1,
                "unchanged": 0,
                "upper_limit": 0,
                "lower_limit": 0,
                "formed_stocks": 3,
            },
        },
    }


@pytest.mark.parametrize(
    ("asset", "symbol", "event_factory"),
    [
        ("market", "KOSPI", _market_program),
        ("sector", "KOSPI-013", _sector_index),
    ],
    ids=["market-program-flow", "sector-index"],
)
@pytest.mark.parametrize("stale_gate", ["ACCEPT", "BLOCK"], ids=str.lower)
@pytest.mark.parametrize(
    "stale_order",
    ["older-source-time-higher-sequence", "equal-time-decreasing-sequence"],
    ids=["older-source-time", "equal-time-lower-sequence"],
)
def test_stale_observation_subscriber_notification_baseline(
    asset, symbol, event_factory, stale_gate, stale_order
):
    async def scenario():
        runtime = ConsumerRuntime()
        bundle_topic = runtime.bundle_topic(asset, symbol)
        queue = await runtime.hub.subscribe(bundle_topic)

        accepted_time = "2026-09-24T10:05:00+09:00"
        stale_time = (
            accepted_time
            if stale_order == "equal-time-decreasing-sequence"
            else "2026-09-24T10:04:00+09:00"
        )
        stale_sequence = 4 if stale_order == "equal-time-decreasing-sequence" else 6

        accepted = await runtime.ingest_event(
            event_factory(source_time=accepted_time, seq=5, total=100)
            if asset == "market"
            else event_factory(source_time=accepted_time, seq=5, value="100")
        )
        assert accepted is True
        initial_notification = queue.get_nowait()
        assert initial_notification["generation"] == 1
        assert initial_notification["snapshot_generation"] == 1
        accepted_snapshot = runtime.current_payload(asset=asset, symbol=symbol)

        stale = await runtime.ingest_event(
            event_factory(
                source_time=stale_time,
                seq=stale_sequence,
                gate=stale_gate,
                total=999,
            )
            if asset == "market"
            else event_factory(
                source_time=stale_time,
                seq=stale_sequence,
                gate=stale_gate,
                value="999",
            )
        )
        assert stale is False

        current = runtime.bundle(asset=asset, symbol=symbol)
        assert current["generation"] == 2
        assert current["snapshot_generation"] == 1
        assert current["snapshot"] == accepted_snapshot
        assert current["quality"]["events"][0]["gate_action"] == stale_gate
        assert current["constraints"]["read_only"] is True
        assert current["constraints"]["execution_enabled"] is False

        # Baseline characterization: stale ACCEPT changes observable diagnostics
        # but currently emits no bundle notification; stale BLOCK does emit one.
        if stale_gate == "ACCEPT":
            assert queue.empty()
        else:
            notification = queue.get_nowait()
            assert notification == current
            assert notification["snapshot_generation"] == 1
        assert queue.empty()
        await runtime.hub.unsubscribe(bundle_topic, queue)

    asyncio.run(scenario())
