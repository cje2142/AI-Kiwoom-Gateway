import os
import sys

from ai_kiwoom_gateway.runtime.master_process import (
    MasterProcessConfig,
    build_master_request,
    invoke_master_process,
)


def _bundle():
    return {
        "bundle_schema_version":"0.1",
        "asset":"market","symbol":"KOSPI","generation":1,"snapshot_generation":1,
        "readiness":{"state":"DEGRADED"},
        "constraints":{
            "read_only":True,"execution_enabled":False,
            "broker_native_fields_exposed":False,
            "raw_market_stream_exposed":False,
        },
    }


def test_sensitive_parent_environment_is_not_forwarded(tmp_path,monkeypatch) -> None:
    monkeypatch.setenv("KIWOOM_APP_SECRET","TOP_SECRET")
    script=tmp_path/"env_adapter.py"
    script.write_text(
        "import json,os,sys\n"
        "req=json.load(sys.stdin)\n"
        "print(json.dumps({"
        "'master_response_schema_version':'0.1',"
        "'master':'AI_MARKET_MASTER',"
        "'adapter_version':'env-test',"
        "'status':'ENGINE_INPUT_READY',"
        "'master_execution_performed':False,"
        "'execution_enabled':False,"
        "'decision_payload':{'secret_seen':bool(os.getenv('KIWOOM_APP_SECRET'))}"
        "}))\n",
        encoding="utf-8",
    )
    response=invoke_master_process(
        config=MasterProcessConfig(
            master="AI_MARKET_MASTER",
            argv=(sys.executable,str(script)),
            cwd=tmp_path,
        ),
        request=build_master_request(
            master="AI_MARKET_MASTER",bundle=_bundle()
        ),
    )
    assert response["decision_payload"]["secret_seen"] is False
