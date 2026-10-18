"""Characterize current stale-event bundle notifications on the main baseline.

These tests document observed v0.1 behavior only. They do not approve the
notification asymmetry as the desired public contract or change runtime code.
"""

import pytest

from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime


def _event(
    asset: str,
    *,
    source_time: str,
    store_sequence: int,
    gate: str = "ACCEPT",
    value: int = 100,
) -> dict:
    common = {
        "market": "KOSPI",
        "source_time": source_time,
        "received_at": source_time,
        "data_quality": "INVALID" if gate == "BLOCK" else "VERIFIED",
        "quality_report": {
            "gate_action": gate,
            "continuity_status": "NOT_APPLICABLE",
        },
        "lineage": {"store_sequence": store_sequence},
    }

    if asset == "market":
        return {
            **common,
            "event_type": "PROGRAM_FLOW",
            "symbol": None,
            "payload": {
                "arbitrage": {"net_buy_amount": 1},
                "non_arbitrage": {"net_buy_amount": 2},
                "total": {"net_buy_amount": value},
                "context": {
                    "kospi200_index_point": "1126.12",
                    "basis": "0.15",
                },
            },
        }

    if asset == "sector":
        return {
            **common,
            "event_type": "SECTOR_INDEX",
            "symbol": "001",
            "payload": {
                "index": {
                    "name": "Synthetic Sector",
                    "value": str(value),
                    "change": "1",
                    "change_pct": "1.0",
                    "volume_native": 100,
                    "turnover_native": 200,
                },
                "breadth": {
                    "advancers": 4,
                    "decliners": 3,
                    "unchanged": 1,
                    "upper_limit": 0,
                    "lower_limit": 0,
                    "formed_stocks": 8,
                },
            },
        }

    raise ValueError(f"unsupported asset: {asset}")


@pytest.mark.parametrize("asset", ["market", "sector"])
@pytest.mark.parametrize(
    ("stale_gate", "expects_notification"),
    [("ACCEPT", False), ("BLOCK", True)],
)
@pytest.mark.asyncio
async def test_stale_observation_notification_baseline(
    asset: str,
    stale_gate: str,
    expects_notification: bool,
) -> None:
    runtime = ConsumerRuntime()
    symbol = "KOSPI" if asset == "market" else "KOSPI-001"
    queue = await runtime.hub.subscribe(runtime.bundle_topic(asset, symbol))

    assert await runtime.ingest_event(
        _event(
            asset,
            source_time="2026-10-16T10:05:00+09:00",
            store_sequence=2,
            value=100,
        )
    )
    initial_notice = queue.get_nowait()
    assert initial_notice["generation"] == 1
    assert initial_notice["snapshot_generation"] == 1

    accepted_snapshot = runtime.bundle(asset=asset, symbol=symbol)["snapshot"]

    # Older source time must remain stale even though its store sequence is higher.
    assert not await runtime.ingest_event(
        _event(
            asset,
            source_time="2026-10-16T10:04:00+09:00",
            store_sequence=3,
            gate=stale_gate,
            value=999,
        )
    )

    current = runtime.bundle(asset=asset, symbol=symbol)
    assert current is not None
    assert current["generation"] == 2
    assert current["snapshot_generation"] == 1
    assert current["snapshot"] == accepted_snapshot
    observed = current["quality"]["events"][0]
    assert observed["gate_action"] == stale_gate
    assert observed["source_time"] == "2026-10-16T10:04:00+09:00"
    assert observed["store_sequence"] == 3

    if expects_notification:
        notice = queue.get_nowait()
        assert notice["generation"] == 2
        assert notice["snapshot_generation"] == 1
        assert notice["quality"]["events"][0]["gate_action"] == stale_gate
        assert queue.empty()
    else:
        # Current main returns from the stale non-BLOCK ordering guard before publish.
        assert queue.empty()
