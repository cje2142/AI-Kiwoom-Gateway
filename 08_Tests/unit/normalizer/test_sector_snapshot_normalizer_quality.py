from datetime import datetime, timezone
import json

from ai_kiwoom_gateway.normalizer.ka20001 import normalize_ka20001_capture
from ai_kiwoom_gateway.quality.market_rest import (
    evaluate_ka20001_sector_candidate,
    evaluate_ka10051_sector_candidate,
)


def test_ka20001_nonaggregate_becomes_sector_index() -> None:
    record={
        "capture_id":"cap","collector_id":"c","collector_sequence":1,
        "store_sequence":2,"request_id":"r","source_endpoint":"ka20001",
        "request_context_json":json.dumps({"mrkt_tp":"0","inds_cd":"013"}),
        "payload_raw":json.dumps({
            "cur_prc":"+11820785","pred_pre":"+226085","flu_rt":"+1.95",
            "trde_qty":"63375","trde_prica":"100","trde_frmatn_stk_num":"50",
            "upl":"0","rising":"30","stdns":"2","fall":"18","lst":"0",
            "return_code":0
        }).encode(),
        "received_at":"2026-09-24T07:00:00+00:00",
    }
    candidate=normalize_ka20001_capture(
        record, normalized_at=datetime(2026,9,24,tzinfo=timezone.utc)
    )[0]
    assert candidate["event_type"]=="SECTOR_INDEX"
    assert candidate["asset_class"]=="KOREAN_SECTOR"
    assert candidate["symbol"]=="013"
    assert candidate["payload"]["breadth"]["advancers"]==30
    q=evaluate_ka20001_sector_candidate(candidate)
    assert q.data_quality=="PARTIAL"
    assert q.quality_report["gate_action"]=="DEGRADED"


def test_sector_flow_quality_contract() -> None:
    candidate={
        "source_endpoint":"ka10051","event_type":"SECTOR_INVESTOR_FLOW",
        "source_time":None,"source_time_quality":"MISSING",
        "payload":{},"normalization":{"status":"OK"},
    }
    q=evaluate_ka10051_sector_candidate(candidate)
    assert q.data_quality=="PARTIAL"


def test_sector_quality_accepts_explicit_direct_runtime() -> None:
    index_candidate={
        "source_endpoint":"ka20001","event_type":"SECTOR_INDEX",
        "source_time":None,"source_time_quality":"MISSING",
        "payload":{},"normalization":{"status":"OK"},
    }
    flow_candidate={
        "source_endpoint":"ka10051","event_type":"SECTOR_INVESTOR_FLOW",
        "source_time":None,"source_time_quality":"MISSING",
        "payload":{},"normalization":{"status":"OK"},
    }
    a=evaluate_ka20001_sector_candidate(
        index_candidate,source_verification="DIRECT_RUNTIME"
    )
    b=evaluate_ka10051_sector_candidate(
        flow_candidate,source_verification="DIRECT_RUNTIME"
    )
    assert a.data_quality=="VERIFIED"
    assert a.quality_report["gate_action"]=="ACCEPT"
    assert b.data_quality=="VERIFIED"
    assert b.quality_report["gate_action"]=="ACCEPT"
