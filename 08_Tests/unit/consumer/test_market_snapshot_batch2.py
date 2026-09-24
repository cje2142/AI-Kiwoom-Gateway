import pytest

from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime


def _event(kind, seq, payload):
    return {
        "event_type":kind,"symbol":None,"market":"KOSPI",
        "source_time":None,
        "received_at":f"2026-09-24T10:00:0{seq}+09:00",
        "data_quality":"PARTIAL",
        "quality_report":{"gate_action":"DEGRADED","continuity_status":"NOT_APPLICABLE"},
        "lineage":{"store_sequence":seq},
        "payload":payload,
    }


@pytest.mark.asyncio
async def test_composite_market_snapshot_fills_all_three_components() -> None:
    r=ConsumerRuntime()
    await r.ingest_event(_event("PROGRAM_FLOW",1,{
        "arbitrage":{"net_buy_amount":1},
        "non_arbitrage":{"net_buy_amount":2},
        "total":{"net_buy_amount":3},
        "context":{"kospi200_index_point":"1126.12","basis":"0.1"},
    }))
    await r.ingest_event(_event("MARKET_INDEX_BREADTH",2,{
        "index":{"name":"KOSPI","value":"7080.92","change":"63.01","change_pct":"0.90","volume_native":1,"turnover_native":2},
        "breadth":{"advancers":311,"decliners":548,"unchanged":55,"upper_limit":0,"lower_limit":0,"formed_stocks":912},
    }))
    await r.ingest_event(_event("MARKET_INVESTOR_FLOW",3,{
        "flow":{"foreign":-100,"institution":200,"individual":-100},
        "unit":"KRW",
    }))
    s=r.market_snapshot("KOSPI")
    assert s["index"]["value"] == 7080.92
    assert s["breadth"]["advancers"] == 311
    assert s["investor_flow"]["foreign_net_buy"] == -100
    b=r.bundle(asset="market",symbol="KOSPI")
    assert b["readiness"]["state"] == "DEGRADED"
    assert b["readiness"]["latest_event_gates"]["MARKET_INDEX_BREADTH"] == "DEGRADED"
