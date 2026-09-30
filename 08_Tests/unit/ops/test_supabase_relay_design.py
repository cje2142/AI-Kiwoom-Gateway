from __future__ import annotations
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
POLICY=ROOT/"10_Ops"/"config"/"supabase_relay_design_v0.1.json"
SCRIPT=ROOT/"10_Ops"/"scripts"/"validate_supabase_relay_design.ps1"
DOC=ROOT/"01_Docs"/"SUPABASE_RELAY_SCHEMA_POLICY_v0.1.md"
def _p(): return json.loads(POLICY.read_text(encoding="utf-8-sig"))
def test_design_remains_pre_provision_and_offline() -> None:
 p=_p(); assert p["provider"]=="SUPABASE"; assert p["region"]=="ap-northeast-2"; assert p["project_created"] is False; assert p["endpoint"] is None; assert p["publisher_secret_reference"] is None; assert p["mobile_publishable_key_reference"] is None; assert p["network_egress_allowed"] is False
def test_latest_state_limits_are_fixed() -> None:
 p=_p(); assert p["table"]=="gateway_status"; assert p["primary_status_key"]=="primary"; assert p["latest_state_only"] is True; assert p["history_table_allowed"] is False; assert p["publish_interval_seconds"]==60; assert p["max_payload_bytes"]==32768; assert p["publisher_timeout_seconds"]==3; assert p["retry_count"]==2; assert p["queue_depth"]==1; assert p["freshness_limit_seconds"]==300; assert p["relay_ttl_seconds"]==600
def test_mobile_is_authenticated_select_only() -> None:
 p=_p(); assert p["rls_required"] is True; assert p["anonymous_access_allowed"] is False; assert p["mobile_auth_required"] is True; assert p["mobile_select_allowed"] is True; assert p["mobile_insert_allowed"] is False; assert p["mobile_update_allowed"] is False; assert p["mobile_delete_allowed"] is False; assert p["rpc_control_allowed"] is False
def test_secret_and_plan_gates_remain_closed() -> None:
 p=_p(); assert p["publisher_backend_secret_required"] is True; assert p["broker_credential_reuse_allowed"] is False; assert p["free_pause_risk_requires_acceptance"] is True; assert p["paid_mode_required_for_continuous_availability"] is True; assert p["operator_approval_required_before_provision"] is True
def test_validator_has_no_provision_or_network_actions() -> None:
 s=SCRIPT.read_text(encoding="utf-8-sig").replace(" ","")
 for m in ("network_attempted=$false","endpoint_resolved=$false","credential_loaded=$false","database_changed=$false","payload_transmitted=$false"): assert m in s
 for f in ("Invoke-WebRequest","Invoke-RestMethod","supabase.com","psql","createdb"): assert f not in s
def test_contract_names_table_rls_and_activation_boundary() -> None:
 d=DOC.read_text(encoding="utf-8-sig"); assert "gateway_status" in d; assert "RLS" in d; assert "60 seconds" in d; assert "32 KiB" in d; assert "10 minutes" in d; assert "No project, database table" in d
