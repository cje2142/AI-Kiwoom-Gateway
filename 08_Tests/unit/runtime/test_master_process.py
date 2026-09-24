import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

from ai_kiwoom_gateway.runtime.master_process import (
    MasterProcessConfig,
    MasterProcessError,
    build_master_request,
    invoke_master_process,
    process_bundle_with_master,
)
from ai_kiwoom_gateway.runtime.shadow import (
    ShadowRunRecorder,
    audit_shadow_run,
)


def _bundle(state="READY"):
    return {
        "bundle_schema_version":"0.1",
        "asset":"stock",
        "symbol":"005930",
        "generation":1,
        "snapshot_generation":1,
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


def _adapter(tmp_path: Path, *, execution_enabled=False, exit_code=0) -> Path:
    path=tmp_path/"adapter.py"
    response={
        "master_response_schema_version":"0.1",
        "master":"AI_TRADING_MASTER",
        "adapter_version":"test-0.1",
        "status":"ENGINE_INPUT_READY",
        "master_execution_performed":False,
        "execution_enabled":execution_enabled,
        "decision_payload":{"trade_action":None},
    }
    path.write_text(
        "import json,sys\n"
        "req=json.load(sys.stdin)\n"
        f"print(json.dumps({response!r}))\n"
        f"raise SystemExit({exit_code})\n",
        encoding="utf-8",
    )
    return path


def test_process_bundle_locks_input_then_records_adapter_result(tmp_path) -> None:
    adapter=_adapter(tmp_path)
    recorder=ShadowRunRecorder(
        root=tmp_path/"shadow",
        run_id="run",
        now_fn=lambda:datetime(2026,9,24,13,0,tzinfo=timezone.utc),
    )
    locked,decision=process_bundle_with_master(
        recorder=recorder,
        config=MasterProcessConfig(
            master="AI_TRADING_MASTER",
            argv=(sys.executable,str(adapter)),
            cwd=tmp_path,
        ),
        bundle=_bundle(),
    )
    recorder.close()
    assert decision["input_bundle_sha256"]==locked["bundle_sha256"]
    assert decision["decision_payload"]["adapter_status"]=="ENGINE_INPUT_READY"
    assert decision["decision_payload"]["master_execution_performed"] is False
    assert audit_shadow_run(recorder.run_dir)["status"]=="SHADOW_AUDIT_PASS"


def test_response_cannot_enable_execution(tmp_path) -> None:
    adapter=_adapter(tmp_path,execution_enabled=True)
    request=build_master_request(
        master="AI_TRADING_MASTER",
        bundle=_bundle(),
    )
    with pytest.raises(MasterProcessError):
        invoke_master_process(
            config=MasterProcessConfig(
                master="AI_TRADING_MASTER",
                argv=(sys.executable,str(adapter)),
                cwd=tmp_path,
            ),
            request=request,
        )


def test_nonzero_adapter_exit_is_isolated(tmp_path) -> None:
    adapter=_adapter(tmp_path,exit_code=3)
    request=build_master_request(
        master="AI_TRADING_MASTER",
        bundle=_bundle(),
    )
    with pytest.raises(MasterProcessError):
        invoke_master_process(
            config=MasterProcessConfig(
                master="AI_TRADING_MASTER",
                argv=(sys.executable,str(adapter)),
                cwd=tmp_path,
            ),
            request=request,
        )
