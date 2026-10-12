import pytest

from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime


def _program(source_time, row_index, total=10, gate="DEGRADED", quality="PARTIAL"):
    return {
        "event_type": "PROGRAM_FLOW",
        "symbol": None,
        "market": "KOSPI",
        "source_time": source_time,
        "received_at": "2026-09-24T10:10:00+09:00",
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
    runtime = ConsumerRuntime()
    assert await runtime.ingest_event(_program(
        "2026-09-24T10:05:00+09:00", 0, total=100
    ))
    assert not await runtime.ingest_event(_program(
        "2026-09-24T10:04:00+09:00", 1, total=999
    ))
    snapshot = runtime.market_snapshot("KOSPI")
    assert snapshot["program_flow"]["total_net_buy"] == 100


@pytest.mark.asyncio
async def test_stale_market_accept_updates_observed_quality_not_snapshot_or_readiness() -> None:
    runtime = ConsumerRuntime()
    assert await runtime.ingest_event(_program(
        "2026-09-24T10:05:00+09:00", 0, total=100
    ))
    snapshot_before = runtime.market_snapshot("KOSPI")
    bundle_before = runtime.bundle(asset="market", symbol="KOSPI")
    assert bundle_before["readiness"]["state"] == "DEGRADED"

    accepted = await runtime.ingest_event(_program(
        "2026-09-24T10:04:00+09:00",
        1,
        total=999,
        gate="ACCEPT",
        quality="VERIFIED",
    ))

    assert accepted is False
    assert runtime.market_snapshot("KOSPI") == snapshot_before
    bundle_after = runtime.bundle(asset="market", symbol="KOSPI")
    assert bundle_after["generation"] == bundle_before["generation"] + 1
    assert bundle_after["snapshot_generation"] == bundle_before["snapshot_generation"]
    assert bundle_after["readiness"]["state"] != "READY"
    observed = next(
        row for row in bundle_after["quality"]["events"]
        if row["event_type"] == "PROGRAM_FLOW"
    )
    assert observed["gate_action"] == "ACCEPT"
    assert observed["source_time"] == "2026-09-24T10:04:00+09:00"
    assert bundle_after["snapshot"]["program_flow"]["total_net_buy"] == 100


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


@pytest.mark.asyncio
async def test_stale_sector_accept_updates_observed_quality_not_sector_snapshot() -> None:
    runtime = ConsumerRuntime()

    def sector_index(source_time, value, gate="DEGRADED", quality="PARTIAL"):
        return {
            "event_type": "SECTOR_INDEX",
            "symbol": "013",
            "market": "KOSPI",
            "source_time": source_time,
            "received_at": "2026-09-24T10:10:00+09:00",
            "data_quality": quality,
            "quality_report": {
                "gate_action": gate,
                "continuity_status": "NOT_APPLICABLE",
            },
            "lineage": {"store_sequence": 5},
            "payload": {
                "scope": {"sector_code": "013", "is_market_aggregate": False},
                "index": {
                    "name": "013",
                    "value": str(value),
                    "change": "1",
                    "change_pct": "1.25",
                    "volume_native": 10,
                    "turnover_native": 20,
                },
                "breadth": {
                    "advancers": 30,
                    "decliners": 18,
                    "unchanged": 2,
                    "upper_limit": 0,
                    "lower_limit": 0,
                    "formed_stocks": 50,
                },
            },
        }

    assert await runtime.ingest_event(
        sector_index("2026-09-24T10:05:00+09:00", 11820785)
    )
    snapshot_before = runtime.sector_snapshot("KOSPI", "013")
    bundle_before = runtime.bundle(asset="sector", symbol="KOSPI-013")
    assert snapshot_before["index"]["value"] == 11820785.0

    accepted = await runtime.ingest_event(
        sector_index(
            "2026-09-24T10:04:00+09:00",
            99999999,
            gate="ACCEPT",
            quality="VERIFIED",
        )
    )

    assert accepted is False
    assert runtime.sector_snapshot("KOSPI", "013") == snapshot_before
    bundle_after = runtime.bundle(asset="sector", symbol="KOSPI-013")
    assert bundle_after["generation"] == bundle_before["generation"] + 1
    assert bundle_after["snapshot_generation"] == bundle_before["snapshot_generation"]
    assert bundle_after["readiness"]["state"] != "READY"
    observed = next(
        row for row in bundle_after["quality"]["events"]
        if row["event_type"] == "SECTOR_INDEX"
    )
    assert observed["gate_action"] == "ACCEPT"
    assert observed["source_time"] == "2026-09-24T10:04:00+09:00"
    assert bundle_after["snapshot"]["index"]["value"] == 11820785.0


@pytest.mark.asyncio
async def test_market_duplicate_timestamp_with_decreasing_store_sequence_is_rejected() -> None:
    runtime = ConsumerRuntime()
    timestamp = "2026-09-24T10:05:00+09:00"
    first = _program(timestamp, 0, total=100)
    first["lineage"]["store_sequence"] = 8
    assert await runtime.ingest_event(first)
    snapshot_before = runtime.market_snapshot("KOSPI")
    bundle_before = runtime.bundle(asset="market", symbol="KOSPI")

    duplicate = _program(
        timestamp, 1, total=999, gate="ACCEPT", quality="VERIFIED"
    )
    duplicate["lineage"]["store_sequence"] = 7
    assert await runtime.ingest_event(duplicate) is False

    assert runtime.market_snapshot("KOSPI") == snapshot_before
    bundle_after = runtime.bundle(asset="market", symbol="KOSPI")
    assert bundle_after["generation"] == bundle_before["generation"] + 1
    assert bundle_after["snapshot_generation"] == bundle_before["snapshot_generation"]
    assert bundle_after["readiness"]["state"] != "READY"
    observed = next(
        row for row in bundle_after["quality"]["events"]
        if row["event_type"] == "PROGRAM_FLOW"
    )
    assert observed["gate_action"] == "ACCEPT"
    assert observed["store_sequence"] == 7
    assert bundle_after["snapshot"]["program_flow"]["total_net_buy"] == 100


@pytest.mark.asyncio
async def test_sector_duplicate_timestamp_with_decreasing_store_sequence_is_rejected() -> None:
    runtime = ConsumerRuntime()
    timestamp = "2026-09-24T10:05:00+09:00"

    def event(value, sequence, gate="DEGRADED", quality="PARTIAL"):
        return {
            "event_type": "SECTOR_INDEX",
            "symbol": "013",
            "market": "KOSPI",
            "source_time": timestamp,
            "received_at": "2026-09-24T10:10:00+09:00",
            "data_quality": quality,
            "quality_report": {
                "gate_action": gate,
                "continuity_status": "NOT_APPLICABLE",
            },
            "lineage": {"store_sequence": sequence},
            "payload": {
                "scope": {"sector_code": "013", "is_market_aggregate": False},
                "index": {
                    "name": "013",
                    "value": str(value),
                    "change": "1",
                    "change_pct": "1.25",
                    "volume_native": 10,
                    "turnover_native": 20,
                },
                "breadth": {
                    "advancers": 30,
                    "decliners": 18,
                    "unchanged": 2,
                    "upper_limit": 0,
                    "lower_limit": 0,
                    "formed_stocks": 50,
                },
            },
        }

    assert await runtime.ingest_event(event(11820785, 8))
    snapshot_before = runtime.sector_snapshot("KOSPI", "013")
    bundle_before = runtime.bundle(asset="sector", symbol="KOSPI-013")

    assert await runtime.ingest_event(
        event(99999999, 7, gate="ACCEPT", quality="VERIFIED")
    ) is False

    assert runtime.sector_snapshot("KOSPI", "013") == snapshot_before
    bundle_after = runtime.bundle(asset="sector", symbol="KOSPI-013")
    assert bundle_after["generation"] == bundle_before["generation"] + 1
    assert bundle_after["snapshot_generation"] == bundle_before["snapshot_generation"]
    assert bundle_after["readiness"]["state"] != "READY"
    observed = next(
        row for row in bundle_after["quality"]["events"]
        if row["event_type"] == "SECTOR_INDEX"
    )
    assert observed["gate_action"] == "ACCEPT"
    assert observed["store_sequence"] == 7
    assert bundle_after["snapshot"]["index"]["value"] == 11820785.0


@pytest.mark.asyncio
async def test_stale_market_block_records_block_without_replacing_snapshot() -> None:
    runtime = ConsumerRuntime()
    assert await runtime.ingest_event(_program(
        "2026-09-24T10:05:00+09:00", 0, total=100
    ))
    snapshot_before = runtime.market_snapshot("KOSPI")
    bundle_before = runtime.bundle(asset="market", symbol="KOSPI")

    assert await runtime.ingest_event(_program(
        "2026-09-24T10:04:00+09:00",
        1,
        total=999,
        gate="BLOCK",
        quality="INVALID",
    )) is False

    assert runtime.market_snapshot("KOSPI") == snapshot_before
    bundle_after = runtime.bundle(asset="market", symbol="KOSPI")
    assert bundle_after["generation"] == bundle_before["generation"] + 1
    assert bundle_after["snapshot_generation"] == bundle_before["snapshot_generation"]
    assert bundle_after["readiness"]["state"] == "HOLD"
    observed = next(
        row for row in bundle_after["quality"]["events"]
        if row["event_type"] == "PROGRAM_FLOW"
    )
    assert observed["gate_action"] == "BLOCK"
    assert observed["source_time"] == "2026-09-24T10:04:00+09:00"
    assert bundle_after["snapshot"]["program_flow"]["total_net_buy"] == 100


@pytest.mark.asyncio
async def test_stale_sector_block_records_block_without_replacing_snapshot() -> None:
    runtime = ConsumerRuntime()

    def event(source_time, value, gate="DEGRADED", quality="PARTIAL"):
        return {
            "event_type": "SECTOR_INDEX",
            "symbol": "013",
            "market": "KOSPI",
            "source_time": source_time,
            "received_at": "2026-09-24T10:10:00+09:00",
            "data_quality": quality,
            "quality_report": {
                "gate_action": gate,
                "continuity_status": "NOT_APPLICABLE",
            },
            "lineage": {"store_sequence": 5},
            "payload": {
                "scope": {"sector_code": "013", "is_market_aggregate": False},
                "index": {
                    "name": "013",
                    "value": str(value),
                    "change": "1",
                    "change_pct": "1.25",
                    "volume_native": 10,
                    "turnover_native": 20,
                },
                "breadth": {
                    "advancers": 30,
                    "decliners": 18,
                    "unchanged": 2,
                    "upper_limit": 0,
                    "lower_limit": 0,
                    "formed_stocks": 50,
                },
            },
        }

    assert await runtime.ingest_event(event("2026-09-24T10:05:00+09:00", 11820785))
    snapshot_before = runtime.sector_snapshot("KOSPI", "013")
    bundle_before = runtime.bundle(asset="sector", symbol="KOSPI-013")

    assert await runtime.ingest_event(event(
        "2026-09-24T10:04:00+09:00",
        99999999,
        gate="BLOCK",
        quality="INVALID",
    )) is False

    assert runtime.sector_snapshot("KOSPI", "013") == snapshot_before
    bundle_after = runtime.bundle(asset="sector", symbol="KOSPI-013")
    assert bundle_after["generation"] == bundle_before["generation"] + 1
    assert bundle_after["snapshot_generation"] == bundle_before["snapshot_generation"]
    assert bundle_after["readiness"]["state"] == "HOLD"
    observed = next(
        row for row in bundle_after["quality"]["events"]
        if row["event_type"] == "SECTOR_INDEX"
    )
    assert observed["gate_action"] == "BLOCK"
    assert observed["source_time"] == "2026-09-24T10:04:00+09:00"
    assert bundle_after["snapshot"]["index"]["value"] == 11820785.0
