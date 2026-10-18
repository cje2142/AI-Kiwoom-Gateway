import asyncio

from fastapi.testclient import TestClient

from ai_kiwoom_gateway.consumer.app import create_app
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime


def _stock_trade(*, seq: int = 1, gate: str = "ACCEPT", price: str = "-20800", continuity: str = "CONTIGUOUS"):
    return {
        "event_type": "TRADE_PRINT",
        "symbol": "005930",
        "market": "KRX",
        "source_time": "2026-09-24T16:52:08+09:00",
        "received_at": "2026-09-24T16:52:09+09:00",
        "payload": {
            "raw_symbol": "005930",
            "trade": {
                "current_price_native_signed_krw": price,
                "current_price_krw": 20800,
                "signed_trade_quantity_share": 82,
                "trade_quantity_share": 82,
                "trade_side": "BUY",
                "change_pct": "-0.24",
            },
            "market": {
                "cumulative_volume_share": 30379732,
                "cumulative_turnover_krw": 632640000000,
            },
            "price_sign_semantics": "VERIFIED_DIRECTION_PREFIX",
        },
        "data_quality": "VERIFIED" if gate == "ACCEPT" else "INVALID",
        "quality_report": {
            "gate_action": gate,
            "continuity_status": continuity,
        },
        "lineage": {"store_sequence": seq},
    }


def _stock_book(*, seq: int = 2, gate: str = "ACCEPT"):
    # Matches the 0D normalizer's actual payload shape: best bid/ask live in
    # payload.levels[0], while payload.summary has aggregate totals but no
    # best_bid_native_signed_krw / best_ask_native_signed_krw fields.
    return {
        "event_type": "ORDERBOOK_SNAPSHOT",
        "symbol": "005930",
        "market": "KRX",
        "source_time": "2026-09-24T16:52:07+09:00",
        "received_at": "2026-09-24T16:52:08+09:00",
        "payload": {
            "raw_symbol": "005930",
            "levels": [
                {
                    "level": 1,
                    "ask": {
                        "price_native_signed_krw": 20900,
                        "price_krw": 20900,
                        "quantity_share": 100,
                        "quantity_change_share": 1,
                    },
                    "bid": {
                        "price_native_signed_krw": -20700,
                        "price_krw": 20700,
                        "quantity_share": 200,
                        "quantity_change_share": -1,
                    },
                }
            ],
            "summary": {
                "total_ask_quantity_share": 12622527,
                "total_bid_quantity_share": 14453430,
                "cumulative_volume_share": 30379650,
            },
            "price_sign_semantics": "VERIFIED_DIRECTION_PREFIX",
            "level_order_policy": "NATIVE_FID_ORDER_NO_RESORT",
        },
        "data_quality": "VERIFIED" if gate == "ACCEPT" else "INVALID",
        "quality_report": {
            "gate_action": gate,
            "continuity_status": "CONTIGUOUS",
        },
        "lineage": {"store_sequence": seq},
    }


def test_stock_events_build_api_snapshot_from_normalized_level_one_book() -> None:
    runtime = ConsumerRuntime()
    app = create_app(runtime)

    with TestClient(app) as client:
        assert client.get("/v1/stocks/005930/snapshot").status_code == 404

        assert asyncio.run(runtime.ingest_event(_stock_trade())) is True
        assert asyncio.run(runtime.ingest_event(_stock_book())) is True

        response = client.get("/v1/stocks/005930/snapshot")
        assert response.status_code == 200
        snapshot = response.json()
        assert snapshot["symbol"] == "005930"
        assert snapshot["quote"]["last"] == 20800.0
        assert snapshot["quote"]["best_bid"] == 20700.0
        assert snapshot["quote"]["best_ask"] == 20900.0
        assert snapshot["quote"]["spread"] == 200.0
        assert snapshot["volume"]["cumulative_volume"] == 30379732
        assert snapshot["volume"]["cumulative_turnover"] == 632640000000
        assert client.get("/health").json()["read_only"] is True
        assert client.get("/health").json()["execution_enabled"] is False


def test_blocked_stock_trade_does_not_overwrite_existing_snapshot() -> None:
    runtime = ConsumerRuntime()
    assert asyncio.run(runtime.ingest_event(_stock_trade())) is True
    before = runtime.stock_snapshot("005930")

    accepted = asyncio.run(
        runtime.ingest_event(
            _stock_trade(seq=2, gate="BLOCK", price="-99999")
        )
    )

    assert accepted is False
    after = runtime.stock_snapshot("005930")
    assert before is not None
    assert after is not None
    assert after["quote"]["last"] == before["quote"]["last"] == 20800.0



def test_blocked_reset_required_trade_updates_diagnostics_not_feature_or_snapshot():
    runtime = ConsumerRuntime()
    assert asyncio.run(runtime.ingest_event(_stock_trade(seq=1))) is True
    assert asyncio.run(runtime.ingest_event(_stock_book(seq=2))) is True

    before_snapshot = runtime.stock_snapshot("005930")
    before_feature = runtime.feature_snapshot(asset="stock", symbol="005930")
    key = ("stock", "005930")
    before_generation = runtime._generation[key]
    before_snapshot_generation = runtime._snapshot_generation[key]

    accepted = asyncio.run(
        runtime.ingest_event(
            _stock_trade(
                seq=3,
                gate="BLOCK",
                price="-99999",
                continuity="RESET_REQUIRED",
            )
        )
    )

    assert accepted is False
    after_snapshot = runtime.stock_snapshot("005930")
    after_feature = runtime.feature_snapshot(asset="stock", symbol="005930")
    quality = runtime.quality_state(asset="stock", symbol="005930")

    assert before_snapshot is not None
    assert after_snapshot == before_snapshot
    assert after_snapshot["quote"]["last"] == 20800.0
    assert after_feature == before_feature
    assert after_feature["continuity_status"] == "CONTIGUOUS"
    assert runtime._generation[key] == before_generation + 1
    assert runtime._snapshot_generation[key] == before_snapshot_generation
    trade_quality = next(row for row in quality["events"] if row["event_type"] == "TRADE_PRINT")
    assert trade_quality["gate_action"] == "BLOCK"
    assert trade_quality["continuity_status"] == "RESET_REQUIRED"
