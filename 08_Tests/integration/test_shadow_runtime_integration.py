import json
from datetime import datetime, timezone

from ai_kiwoom_gateway.runtime.shadow import (
    ShadowRunRecorder,
    audit_shadow_run,
)


def test_hold_bundle_and_master_decision_preserve_snapshot_lock(tmp_path) -> None:
    bundle={
        "bundle_schema_version":"0.1",
        "asset":"market",
        "symbol":"KOSPI",
        "generation":10,
        "snapshot_generation":9,
        "readiness":{
            "state":"HOLD",
            "meaning":"DATA_READINESS_ONLY_NOT_TRADING_ACTION",
            "reasons":["PROGRAM_FLOW_BLOCKED"],
            "required_event_types":["PROGRAM_FLOW"],
            "latest_event_gates":{"PROGRAM_FLOW":"BLOCK"},
            "continuity_status":"NOT_APPLICABLE",
        },
        "snapshot":{"market":"KOSPI","program_flow":{"total_net_buy":123}},
        "features":{"usage_class":"NONE"},
        "quality":{"events":[{"event_type":"PROGRAM_FLOW","gate_action":"BLOCK"}]},
        "constraints":{
            "read_only":True,
            "execution_enabled":False,
            "broker_native_fields_exposed":False,
            "raw_market_stream_exposed":False,
            "feature_usage_class":"NONE",
        },
    }
    recorder=ShadowRunRecorder(
        root=tmp_path,
        run_id="integration",
        now_fn=lambda:datetime(2026,9,24,13,30,tzinfo=timezone.utc),
    )
    lock=recorder.record_bundle(bundle)
    recorder.record_decision(
        master="AI_MARKET_MASTER",
        input_bundle_sha256=lock["bundle_sha256"],
        decision_payload={
            "data_action":"HOLD",
            "observation":"latest program flow blocked",
        },
    )
    recorder.close()

    rows=[
        json.loads(line)
        for line in recorder.events_path.read_text(encoding="utf-8").splitlines()
    ]
    assert rows[0]["bundle"]["snapshot_generation"]==9
    assert rows[0]["bundle"]["readiness"]["state"]=="HOLD"
    assert rows[1]["input_bundle_sha256"]==rows[0]["bundle_sha256"]
    assert audit_shadow_run(recorder.run_dir)["status"]=="SHADOW_AUDIT_PASS"
