"""Synthetic tests for observed diagnostics vs accepted market/sector snapshots.

A rejected stale observation may update the latest-observed quality row and
observable generation, but must not replace the accepted snapshot or advance
snapshot_generation. Bundle subscribers receive the observable diagnostic change.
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



def _market_index_breadth(*, source_time, seq, change_pct="1.5"):
    return {
        "event_type": "MARKET_INDEX_BREADTH",
        "symbol": None,
        "market": "KOSPI",
        "source_time": source_time,
        "received_at": source_time,
        "data_quality": "PARTIAL",
        "quality_report": {
            "gate_action": "ACCEPT",
            "continuity_status": "NOT_APPLICABLE",
        },
        "lineage": {"store_sequence": seq},
        "payload": {
            "index": {
                "name": "KOSPI",
                "value": "2700",
                "change": "40",
                "change_pct": change_pct,
                "volume_native": 100,
                "turnover_native": 200,
            },
            "breadth": {
                "advancers": 400,
                "decliners": 300,
                "unchanged": 50,
                "upper_limit": 0,
                "lower_limit": 0,
                "formed_stocks": 750,
            },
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
def test_stale_observation_separates_observed_quality_from_accepted_snapshot(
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
        observed_quality = current["quality"]["events"][0]
        assert observed_quality["gate_action"] == stale_gate
        # Quality is currently a latest-observed diagnostic, not the provenance
        # of the accepted snapshot. This distinction is the subject of the as-of
        # contract; the two components may intentionally refer to different events.
        assert observed_quality["source_time"] == stale_time
        assert observed_quality["store_sequence"] == stale_sequence
        assert current["constraints"]["read_only"] is True
        assert current["constraints"]["execution_enabled"] is False

        # Contract: every observable diagnostic/generation change is published,
        # regardless of stale gate action, without promoting the stale snapshot.
        notification = queue.get_nowait()
        assert notification == current
        assert notification["generation"] == 2
        assert notification["snapshot_generation"] == 1
        assert queue.empty()
        await runtime.hub.unsubscribe(bundle_topic, queue)

    asyncio.run(scenario())



def test_market_reference_refresh_advances_sector_snapshot_without_sector_event():
    async def scenario():
        runtime = ConsumerRuntime()
        sector_topic = runtime.bundle_topic("sector", "KOSPI-013")
        queue = await runtime.hub.subscribe(sector_topic)

        sector_accepted = await runtime.ingest_event(
            _sector_index(
                source_time="2026-09-24T10:05:00+09:00",
                seq=5,
                value="100",
            )
        )
        assert sector_accepted is True
        initial = queue.get_nowait()
        assert initial["generation"] == 1
        assert initial["snapshot_generation"] == 1
        initial_snapshot = initial["snapshot"]
        assert initial_snapshot is not None
        # No primary market-index event has arrived yet, so relative strength
        # cannot be calculated from a market change percentage.
        assert initial_snapshot["relative_strength"]["value_pct_point"] is None
        assert initial_snapshot["relative_strength"]["market_change_pct"] is None

        # A market-index event causes the runtime to rebuild the existing
        # sector snapshot, even though no new sector event was ingested.
        market_accepted = await runtime.ingest_event(
            _market_index_breadth(
                source_time="2026-09-24T10:06:00+09:00",
                seq=6,
                change_pct="1.5",
            )
        )
        assert market_accepted is True

        current = runtime.bundle(asset="sector", symbol="KOSPI-013")
        assert current is not None
        assert current["generation"] == 2
        assert current["snapshot_generation"] == 2
        assert current["snapshot"] is not None
        # The derived refresh must change market-reference-dependent content,
        # not only increment counters or republish an identical snapshot.
        assert current["snapshot"]["relative_strength"]["value_pct_point"] == 0.5
        assert current["snapshot"]["relative_strength"]["market_change_pct"] == 1.5
        assert current["snapshot"]["component_status"]["market_reference"]["status"] == "AVAILABLE"
        assert current["quality"]["events"][0]["event_type"] == "SECTOR_INDEX"
        assert current["quality"]["events"][0]["store_sequence"] == 5
        # The notification reports a derived snapshot refresh, not a new sector
        # observation. Its sector quality provenance therefore stays at sequence 5.
        notification = queue.get_nowait()
        assert notification == current
        assert notification["generation"] == 2
        assert notification["snapshot_generation"] == 2
        assert queue.empty()
        await runtime.hub.unsubscribe(sector_topic, queue)

    asyncio.run(scenario())
