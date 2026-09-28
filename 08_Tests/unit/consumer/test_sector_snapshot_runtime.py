import pytest

from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime


def _event(event_type, symbol, seq, payload, market="KOSPI"):
    return {
        "event_type":event_type,"symbol":symbol,"market":market,
        "source_time":None,
        "received_at":f"2026-09-24T10:00:0{seq}+09:00",
        "data_quality":"PARTIAL",
        "quality_report":{"gate_action":"DEGRADED","continuity_status":"NOT_APPLICABLE"},
        "lineage":{"store_sequence":seq},
        "payload":payload,
    }


@pytest.mark.asyncio
async def test_sector_snapshot_combines_index_flow_and_market_relative_strength() -> None:
    r=ConsumerRuntime()
    await r.ingest_event(_event("MARKET_INDEX_BREADTH",None,1,{
        "index":{"name":"KOSPI","value":"7080.92","change":"63.01","change_pct":"0.90",
                 "volume_native":1,"turnover_native":2},
        "breadth":{"advancers":311,"decliners":548,"unchanged":55,
                   "upper_limit":0,"lower_limit":0,"formed_stocks":912},
    }))
    await r.ingest_event(_event("SECTOR_INDEX","013",2,{
        "scope":{"sector_code":"013","is_market_aggregate":False},
        "index":{"name":"013","value":"11820785","change":"226085","change_pct":"1.95",
                 "volume_native":10,"turnover_native":20},
        "breadth":{"advancers":30,"decliners":18,"unchanged":2,
                   "upper_limit":0,"lower_limit":0,"formed_stocks":50},
    }))
    await r.ingest_event(_event("SECTOR_INVESTOR_FLOW","013",3,{
        "scope":{"sector_code":"013","sector_name":"전기/전자","is_market_aggregate":False},
        "flow":{"foreign":500_000_000,"institution":6_300_000_000,"individual":-23_000_000_000},
        "unit":"KRW",
    }))
    s=r.sector_snapshot("KOSPI","013")
    assert s["sector_name"]=="전기/전자"
    assert s["relative_strength"]["value_pct_point"]==pytest.approx(1.05)
    assert s["investor_flow"]["foreign_net_buy"]==500_000_000
    b=r.bundle(asset="sector",symbol="KOSPI-013")
    assert b["readiness"]["state"]=="DEGRADED"


@pytest.mark.asyncio
async def test_market_update_refreshes_sector_relative_strength() -> None:
    r=ConsumerRuntime()
    await r.ingest_event(_event("MARKET_INDEX_BREADTH",None,1,{
        "index":{"name":"KOSPI","value":"7000","change":"0","change_pct":"1.00",
                 "volume_native":1,"turnover_native":2},
        "breadth":{"advancers":1,"decliners":1,"unchanged":0,
                   "upper_limit":0,"lower_limit":0,"formed_stocks":2},
    }))
    await r.ingest_event(_event("SECTOR_INDEX","013",2,{
        "scope":{"sector_code":"013","is_market_aggregate":False},
        "index":{"name":"013","value":"100","change":"0","change_pct":"2.00",
                 "volume_native":1,"turnover_native":2},
        "breadth":{"advancers":1,"decliners":0,"unchanged":0,
                   "upper_limit":0,"lower_limit":0,"formed_stocks":1},
    }))
    assert r.sector_snapshot("KOSPI","013")["relative_strength"]["value_pct_point"]==1.0
    await r.ingest_event(_event("MARKET_INDEX_BREADTH",None,4,{
        "index":{"name":"KOSPI","value":"7100","change":"0","change_pct":"1.50",
                 "volume_native":1,"turnover_native":2},
        "breadth":{"advancers":1,"decliners":1,"unchanged":0,
                   "upper_limit":0,"lower_limit":0,"formed_stocks":2},
    }))
    assert r.sector_snapshot("KOSPI","013")["relative_strength"]["value_pct_point"]==0.5


@pytest.mark.asyncio
async def test_sector_snapshot_uses_timezone_aware_latest_event_and_decimal_relative_strength() -> None:
    r=ConsumerRuntime()
    await r.ingest_event(_event("MARKET_INDEX_BREADTH",None,1,{
        "index":{"name":"KOSPI","value":"7000","change":"0","change_pct":"-2.70",
                 "volume_native":1,"turnover_native":2},
        "breadth":{"advancers":1,"decliners":1,"unchanged":0,
                   "upper_limit":0,"lower_limit":0,"formed_stocks":2},
    }))
    sector_index=_event("SECTOR_INDEX","013",2,{
        "scope":{"sector_code":"013","is_market_aggregate":False},
        "index":{"name":"013","value":"100","change":"0","change_pct":"-4.46",
                 "volume_native":1,"turnover_native":2},
        "breadth":{"advancers":1,"decliners":0,"unchanged":0,
                   "upper_limit":0,"lower_limit":0,"formed_stocks":1},
    })
    sector_index["received_at"]="2026-09-28T15:32:51+09:00"
    sector_flow=_event("SECTOR_INVESTOR_FLOW","013",3,{
        "scope":{"sector_code":"013","sector_name":"전기/전자","is_market_aggregate":False},
        "flow":{"foreign":1,"institution":2,"individual":-3},
        "unit":"KRW",
    })
    sector_flow["received_at"]="2026-09-28T06:33:02+00:00"
    await r.ingest_event(sector_index)
    await r.ingest_event(sector_flow)
    s=r.sector_snapshot("KOSPI","013")
    assert s["relative_strength"]["value_pct_point"] == -1.76
    assert s["snapshot_time"] == "2026-09-28T06:33:02+00:00"
