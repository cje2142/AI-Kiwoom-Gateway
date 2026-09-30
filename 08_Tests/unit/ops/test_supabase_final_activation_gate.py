from __future__ import annotations
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
POLICY=ROOT/"10_Ops"/"config"/"supabase_final_activation_gate_v0.1.json"
SCRIPT=ROOT/"10_Ops"/"scripts"/"validate_supabase_final_activation_gate.ps1"
DOC=ROOT/"01_Docs"/"SUPABASE_FINAL_ACTIVATION_GATE_v0.1.md"
def _p(): return json.loads(POLICY.read_text(encoding="utf-8-sig"))
def test_gate_is_intentionally_blocked_pending_operator_decisions() -> None:
 p=_p(); assert p["status"]=="BLOCKED_PENDING_OPERATOR_DECISIONS"; assert p["activation_authorized"] is False; assert p["operating_mode"] is None; assert p["project_owner"] is None; assert p["monthly_cost_ceiling_krw"] is None; assert p["publisher_secret_storage"] is None; assert p["mobile_auth_model"] is None; assert p["kill_switch_owner"] is None; assert p["rollback_procedure_approved"] is False
def test_provisioning_and_network_remain_disabled() -> None:
 p=_p(); assert p["project_created"] is False; assert p["endpoint"] is None; assert p["publisher_secret_reference"] is None; assert p["mobile_publishable_key_reference"] is None; assert p["network_egress_allowed"] is False; assert p["sql_execution_allowed"] is False
def test_core_safety_invariants_remain_required() -> None:
 p=_p(); assert p["gateway_localhost_only_required"] is True; assert p["inbound_control_allowed"] is False; assert p["remote_safe_snapshot_only"] is True; assert p["raw_market_payload_export_allowed"] is False; assert p["account_data_export_allowed"] is False; assert p["broker_credential_reuse_allowed"] is False; assert p["mobile_select_only_required"] is True; assert p["execution_allowed"] is False; assert p["orders_allowed"] is False
def test_validator_reports_pending_decisions_without_side_effects() -> None:
 s=SCRIPT.read_text(encoding="utf-8-sig").replace(" ","")
 for m in ("network_attempted=$false","sql_executed=$false","credential_loaded=$false","payload_transmitted=$false"): assert m in s
 for f in ("Invoke-WebRequest","Invoke-RestMethod","psql","supabase.com"): assert f not in s
def test_document_defines_explicit_transition_only() -> None:
 d=DOC.read_text(encoding="utf-8-sig"); assert "BLOCKED PENDING OPERATOR DECISIONS" in d; assert "must not occur implicitly" in d; assert "FREE_ACCEPT_PAUSE_RISK" in d; assert "PAID_CONTINUOUS_AVAILABILITY" in d
