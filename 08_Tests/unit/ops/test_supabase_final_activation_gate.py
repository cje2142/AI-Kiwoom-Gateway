from __future__ import annotations
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
POLICY=ROOT/"10_Ops"/"config"/"supabase_final_activation_gate_v0.1.json"
DOC=ROOT/"01_Docs"/"SUPABASE_FINAL_ACTIVATION_GATE_v0.1.md"
def _p(): return json.loads(POLICY.read_text(encoding="utf-8-sig"))
def test_operator_decisions_are_complete_but_activation_not_authorized() -> None:
 p=_p(); assert p["status"]=="READY_FOR_EXPLICIT_PROVISIONING_APPROVAL"; assert p["activation_authorized"] is False; assert p["operating_mode"]=="FREE_ACCEPT_PAUSE_RISK"; assert p["project_owner"]=="PERSONAL_EMAIL_ACCOUNT"; assert p["monthly_cost_ceiling_krw"]==0; assert p["paid_upgrade_policy"]=="REVIEW_ONLY_IF_NEEDED"; assert p["publisher_secret_storage"]=="LOCAL_DOTENV_GIT_IGNORED"; assert p["mobile_auth_model"]=="OWNER_ONLY_INITIAL_THEN_OPTIONAL_3_TO_5_USERS"; assert p["kill_switch_owner"]=="PRIMARY_OPERATOR_ONLY"; assert p["rollback_procedure_approved"] is True
def test_provisioning_and_network_still_remain_disabled() -> None:
 p=_p(); assert p["project_created"] is False; assert p["endpoint"] is None; assert p["publisher_secret_reference"] is None; assert p["mobile_publishable_key_reference"] is None; assert p["network_egress_allowed"] is False; assert p["sql_execution_allowed"] is False; assert p["explicit_operator_approval_required_before_provisioning"] is True
def test_core_safety_invariants_remain_required() -> None:
 p=_p(); assert p["gateway_localhost_only_required"] is True; assert p["inbound_control_allowed"] is False; assert p["remote_safe_snapshot_only"] is True; assert p["raw_market_payload_export_allowed"] is False; assert p["account_data_export_allowed"] is False; assert p["broker_credential_reuse_allowed"] is False; assert p["mobile_select_only_required"] is True; assert p["execution_allowed"] is False; assert p["orders_allowed"] is False
def test_rollback_is_explicit_and_returns_transport_none() -> None:
 p=_p(); assert p["rollback_to_none_required"] is True; assert "TRANSPORT_NONE" in p["rollback_action"]
def test_document_states_no_provisioning_yet() -> None:
 d=DOC.read_text(encoding="utf-8-sig"); assert "READY FOR EXPLICIT PROVISIONING APPROVAL" in d; assert "No Supabase project, endpoint, key, credential" in d; assert "local `.env`, excluded from Git" in d
