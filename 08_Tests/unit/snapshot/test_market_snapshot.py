from ai_kiwoom_gateway.snapshot.market import build_market_snapshot


def _event(market="KOSPI", quality="PARTIAL", gate="DEGRADED"):
    return {
        "event_type": "PROGRAM_FLOW",
        "market": market,
        "source_time": "2026-09-24T10:00:00+09:00",
        "received_at": "2026-09-24T10:00:01+09:00",
        "data_quality": quality,
        "quality_report": {
            "gate_action": gate,
            "continuity_status": "NOT_APPLICABLE",
        },
        "payload": {
            "arbitrage": {"net_buy_amount": 100_000_000},
            "non_arbitrage": {"net_buy_amount": -50_000_000},
            "total": {"net_buy_amount": 50_000_000},
            "context": {
                "kospi200_index_point": "1126.12",
                "basis": "0.15",
            },
        },
    }


def test_market_snapshot_uses_only_verified_market_wide_input() -> None:
    snapshot = build_market_snapshot(_event())
    assert snapshot["market"] == "KOSPI"
    assert snapshot["program_flow"]["total_net_buy"] == 50_000_000
    assert snapshot["program_flow"]["unit"] == "KRW"
    assert snapshot["index"]["name"] == "KOSPI200"
    assert snapshot["index"]["value"] == 1126.12
    assert snapshot["breadth"]["advancers"] is None
    assert snapshot["investor_flow"]["foreign_net_buy"] is None
    assert snapshot["component_status"]["breadth"]["status"] == "MISSING"
    assert snapshot["component_status"]["investor_flow"]["status"] == "MISSING"


def test_kosdaq_does_not_mislabel_kospi200_as_primary_index() -> None:
    snapshot = build_market_snapshot(_event(market="KOSDAQ"))
    assert snapshot["index"]["name"] is None
    assert snapshot["index"]["value"] is None
    assert snapshot["component_status"]["primary_market_index"]["status"] == "MISSING"
