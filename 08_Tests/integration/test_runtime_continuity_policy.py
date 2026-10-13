"""ConsumerRuntime continuity and blocked-event policy characterization.

These tests intentionally document current semantics without changing them.
"""

import asyncio

from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime


def _trade(*, seq: int, continuity: str, gate: str = "ACCEPT", quantity: int = 5):
    return {
        "event_type": "TRADE_PRINT",
        "symbol": "005930",
        "source_time": "2026-09-24T16:52:08+09:00",
        "received_at": "2026-09-24T16:52:09+09:00",
        "data_quality": "VERIFIED" if gate == "ACCEPT" else "INVALID",
        "quality_report": {
            "gate_action": gate,
            "continuity_status": continuity,
        },
        "payload": {
            "trade": {"signed_trade_quantity_share": quantity},
            "price_sign_semantics": "VERIFIED_DIRECTION_PREFIX",
        },
        "lineage": {"store_sequence": seq},
    }


def test_runtime_accepts_contiguous_after_reset_and_feature_engine_clears_latch():
    """Current behavior only; require policy approval before changing expected result."""
    runtime = ConsumerRuntime()
    assert asyncio.run(runtime.ingest_event(_trade(seq=1, continuity="CONTIGUOUS")))
    assert runtime.feature_snapshot(asset="stock", symbol="005930")[
        "absolute_trade_quantity_since_reset"
    ] == 5

    # A RESET_REQUIRED event reaches the feature engine under current DEGRADED-like
    # gate semantics only if the gate is not BLOCK. This fixture uses ACCEPT to
    # isolate the current feature-engine response to the continuity marker.
    assert asyncio.run(
        runtime.ingest_event(
            _trade(seq=2, continuity="RESET_REQUIRED", quantity=80)
        )
    )
    after_reset = runtime.feature_snapshot(asset="stock", symbol="005930")
    assert after_reset["continuity_status"] == "RESET_REQUIRED"
    assert after_reset["absolute_trade_quantity_since_reset"] == 0

    assert asyncio.run(
        runtime.ingest_event(
            _trade(seq=3, continuity="CONTIGUOUS", quantity=3)
        )
    )
    after_contiguous = runtime.feature_snapshot(asset="stock", symbol="005930")
    assert after_contiguous["continuity_status"] == "CONTIGUOUS"
    assert after_contiguous["absolute_trade_quantity_since_reset"] == 3


def test_blocked_reset_required_records_quality_without_advancing_snapshot_generation():
    runtime = ConsumerRuntime()
    assert asyncio.run(runtime.ingest_event(_trade(seq=1, continuity="CONTIGUOUS")))
    key = ("stock", "005930")
    prior_snapshot = runtime.stock_snapshot("005930")
    prior_feature = runtime.feature_snapshot(asset="stock", symbol="005930")
    prior_generation = runtime._generation[key]
    prior_snapshot_generation = runtime._snapshot_generation[key]

    assert not asyncio.run(
        runtime.ingest_event(
            _trade(
                seq=2,
                continuity="RESET_REQUIRED",
                gate="BLOCK",
                quantity=99,
            )
        )
    )

    assert runtime._generation[key] == prior_generation + 1
    assert runtime._snapshot_generation[key] == prior_snapshot_generation
    assert runtime.stock_snapshot("005930") == prior_snapshot
    assert runtime.feature_snapshot(asset="stock", symbol="005930") == prior_feature
    rows = runtime.quality_state(asset="stock", symbol="005930")["events"]
    trade_row = next(row for row in rows if row["event_type"] == "TRADE_PRINT")
    assert trade_row["gate_action"] == "BLOCK"
    assert trade_row["continuity_status"] == "RESET_REQUIRED"
