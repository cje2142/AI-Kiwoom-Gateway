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


def test_program_only_market_snapshot_remains_partial() -> None:
    snapshot = build_market_snapshot(
        market="KOSPI",
        program_event=_event(),
    )
    assert snapshot["market"] == "KOSPI"
    assert snapshot["program_flow"]["total_net_buy"] == 50_000_000
    assert snapshot["program_flow"]["unit"] == "KRW"
    assert snapshot["index"]["name"] is None
    assert snapshot["index"]["value"] is None
    assert snapshot["reference_index"]["name"] == "KOSPI200"
    assert snapshot["reference_index"]["value"] == 1126.12
    assert snapshot["breadth"]["advancers"] is None
    assert snapshot["investor_flow"]["foreign_net_buy"] is None
    assert snapshot["component_status"]["breadth"]["status"] == "MISSING"
    assert snapshot["component_status"]["investor_flow"]["status"] == "MISSING"


def test_kosdaq_program_only_does_not_mislabel_kospi200() -> None:
    snapshot = build_market_snapshot(
        market="KOSDAQ",
        program_event=_event(market="KOSDAQ"),
    )
    assert snapshot["index"]["name"] is None
    assert snapshot["index"]["value"] is None
    assert snapshot["reference_index"]["name"] is None
    assert snapshot["reference_index"]["value"] is None
    assert snapshot["component_status"]["primary_market_index"]["status"] == "MISSING"


def test_snapshot_time_compares_timezone_aware_instants_not_iso_text() -> None:
    program = _event()
    program["source_time"] = "2026-09-28T12:22:00+09:00"

    index_event = {
        "event_type": "MARKET_INDEX_BREADTH",
        "market": "KOSPI",
        "source_time": None,
        "received_at": "2026-09-28T03:23:02.575046+00:00",
        "data_quality": "VERIFIED",
        "quality_report": {"gate_action": "ACCEPT"},
        "payload": {"index": {}, "breadth": {}},
    }
    investor_event = {
        "event_type": "MARKET_INVESTOR_FLOW",
        "market": "KOSPI",
        "source_time": None,
        "received_at": "2026-09-28T03:23:02.687540+00:00",
        "data_quality": "VERIFIED",
        "quality_report": {"gate_action": "ACCEPT"},
        "payload": {"flow": {}, "unit": "KRW"},
    }

    snapshot = build_market_snapshot(
        market="KOSPI",
        program_event=program,
        index_breadth_event=index_event,
        investor_event=investor_event,
    )
    assert snapshot["snapshot_time"] == "2026-09-28T03:23:02.687540+00:00"
