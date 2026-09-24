from datetime import datetime, timezone
import json

import pytest

from ai_kiwoom_gateway.runtime.shadow import (
    ShadowRunRecorder,
    ShadowRuntimeError,
    audit_shadow_run,
    bundle_sha256,
)


def _bundle(state="DEGRADED"):
    return {
        "bundle_schema_version":"0.1",
        "asset":"futures",
        "symbol":"A016C000",
        "generation":3,
        "snapshot_generation":2,
        "readiness":{
            "state":state,
            "meaning":"DATA_READINESS_ONLY_NOT_TRADING_ACTION",
            "reasons":[],
            "required_event_types":[],
            "latest_event_gates":{},
            "continuity_status":"CONTIGUOUS",
        },
        "snapshot":{"quote":{"last":100.0}},
        "features":{"usage_class":"RESEARCH"},
        "quality":{"events":[]},
        "constraints":{
            "read_only":True,
            "execution_enabled":False,
            "broker_native_fields_exposed":False,
            "raw_market_stream_exposed":False,
            "feature_usage_class":"RESEARCH",
        },
    }


def _clock():
    return datetime(2026,9,24,13,30,tzinfo=timezone.utc)


def test_shadow_bundle_hash_is_deterministic_and_audit_passes(tmp_path) -> None:
    bundle=_bundle()
    assert bundle_sha256(bundle)==bundle_sha256(json.loads(json.dumps(bundle)))
    recorder=ShadowRunRecorder(root=tmp_path,run_id="run-1",now_fn=_clock)
    locked=recorder.record_bundle(bundle)
    decision=recorder.record_decision(
        master="AI_TRADING_MASTER",
        input_bundle_sha256=locked["bundle_sha256"],
        decision_payload={
            "action":"WATCH",
            "reason":"shadow-only test",
            "entry_candidate":101.0,
        },
    )
    assert decision["execution_boundary"]["execution_enabled"] is False
    summary=recorder.close()
    assert summary["execution_attempt_count"]==0

    audit=audit_shadow_run(recorder.run_dir)
    assert audit["status"]=="SHADOW_AUDIT_PASS"
    assert audit["bundle_count"]==1
    assert audit["decision_count"]==1
    assert audit["execution_attempt_count"]==0


def test_decision_must_reference_prior_bundle(tmp_path) -> None:
    recorder=ShadowRunRecorder(root=tmp_path,run_id="run-2",now_fn=_clock)
    with pytest.raises(ShadowRuntimeError):
        recorder.record_decision(
            master="AI_MARKET_MASTER",
            input_bundle_sha256="0"*64,
            decision_payload={"judgment":"HOLD"},
        )


def test_sensitive_keys_are_rejected(tmp_path) -> None:
    recorder=ShadowRunRecorder(root=tmp_path,run_id="run-3",now_fn=_clock)
    locked=recorder.record_bundle(_bundle())
    with pytest.raises(ShadowRuntimeError):
        recorder.record_decision(
            master="AI_TRADING_MASTER",
            input_bundle_sha256=locked["bundle_sha256"],
            decision_payload={"api_key":"must-not-log"},
        )


def test_audit_detects_tampering(tmp_path) -> None:
    recorder=ShadowRunRecorder(root=tmp_path,run_id="run-4",now_fn=_clock)
    recorder.record_bundle(_bundle())
    recorder.close()
    lines=recorder.events_path.read_text(encoding="utf-8").splitlines()
    row=json.loads(lines[0])
    row["readiness_state"]="READY"
    recorder.events_path.write_text(
        json.dumps(row,ensure_ascii=False)+"\n",
        encoding="utf-8",
    )
    with pytest.raises(ShadowRuntimeError):
        audit_shadow_run(recorder.run_dir)
