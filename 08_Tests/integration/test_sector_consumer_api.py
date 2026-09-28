import asyncio
from fastapi.testclient import TestClient

from ai_kiwoom_gateway.consumer.app import create_app
from ai_kiwoom_gateway.consumer.runtime import ConsumerRuntime


def _sector_event(event_type, payload, seq):
    return {
        "event_type":event_type,"symbol":"013","market":"KOSPI",
        "source_time":None,"received_at":f"2026-09-24T10:00:0{seq}+09:00",
        "data_quality":"PARTIAL",
        "quality_report":{"gate_action":"DEGRADED","continuity_status":"NOT_APPLICABLE"},
        "lineage":{"store_sequence":seq},"payload":payload,
    }


def test_sector_rest_capability_and_bundle() -> None:
    r=ConsumerRuntime()
    asyncio.run(r.ingest_event(_sector_event("SECTOR_INDEX",{
        "scope":{"sector_code":"013","is_market_aggregate":False},
        "index":{"name":"013","value":"100","change":"1","change_pct":"2.0",
                 "volume_native":1,"turnover_native":1},
        "breadth":{"advancers":2,"decliners":1,"unchanged":0,
                   "upper_limit":0,"lower_limit":0,"formed_stocks":3},
    },1)))
    asyncio.run(r.ingest_event(_sector_event("SECTOR_INVESTOR_FLOW",{
        "scope":{"sector_code":"013","sector_name":"전기/전자","is_market_aggregate":False},
        "flow":{"foreign":1,"institution":2,"individual":-3},"unit":"KRW",
    },2)))
    with TestClient(create_app(r)) as c:
        snap=c.get("/v1/sectors/KOSPI/013/snapshot")
        assert snap.status_code==200
        assert snap.json()["sector_name"]=="전기/전자"
        bundle=c.get("/v1/bundle/sector/KOSPI-013")
        assert bundle.status_code==200
        assert bundle.json()["readiness"]["state"]=="DEGRADED"
        caps=c.get("/v1/capabilities").json()
        assert caps["data_products"]["sector_snapshot"]=="AVAILABLE"
        assert caps["sector_snapshot_components"]["sector_index_breadth"]=="AVAILABLE_DIRECT_RUNTIME"
        assert caps["sector_snapshot_components"]["sector_investor_flow"]=="AVAILABLE_DIRECT_RUNTIME"
        assert caps["sector_snapshot_components"]["relative_strength"]=="RESEARCH"
        assert "sector_snapshot" in caps["consumer_profiles"]["AI_MARKET_MASTER"]["available_now"]
        assert caps["consumer_profiles"]["AI_MARKET_MASTER"]["pending"]==[]
