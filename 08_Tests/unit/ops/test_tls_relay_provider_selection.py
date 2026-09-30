from __future__ import annotations
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
POLICY=ROOT/"10_Ops"/"config"/"tls_relay_provider_selection_v0.1.json"
SCRIPT=ROOT/"10_Ops"/"scripts"/"validate_tls_relay_provider_selection.ps1"
DOC=ROOT/"01_Docs"/"TLS_RELAY_PROVIDER_SELECTION_v0.1.md"
def _p(): return json.loads(POLICY.read_text(encoding="utf-8-sig"))
def test_supabase_seoul_is_design_candidate_only() -> None:
 p=_p(); assert p["preferred_provider"]=="SUPABASE"; assert p["preferred_region"]=="ap-northeast-2"; assert p["provider_account_created"] is False; assert p["provider_project_created"] is False; assert p["endpoint"] is None; assert p["network_egress_allowed"] is False; assert p["transport_enabled"] is False
def test_mobile_and_publisher_privileges_are_separated() -> None:
 p=_p(); assert p["publisher_backend_secret_required"] is True; assert p["broker_credential_reuse_allowed"] is False; assert p["mobile_auth_required"] is True; assert p["mobile_rls_select_only_required"] is True; assert p["mobile_write_allowed"] is False; assert p["remote_commands_allowed"] is False; assert p["execution_allowed"] is False; assert p["orders_allowed"] is False
def test_pause_cost_and_activation_decisions_remain_required() -> None:
 p=_p()
 for k in ("free_plan_pause_risk_requires_decision","paid_non_pausing_plan_or_risk_acceptance_required","cost_mode_approval_required","exact_endpoint_approval_required","secret_storage_approval_required","rls_policy_validation_required","rollback_and_revoke_required","operator_approval_required_before_project_creation"): assert p[k] is True
def test_validator_does_not_activate_provider() -> None:
 s=SCRIPT.read_text(encoding="utf-8-sig").replace(" ","")
 for m in ("network_attempted=$false","credential_loaded=$false","endpoint_resolved=$false","payload_transmitted=$false"): assert m in s
 for f in ("Invoke-WebRequest","Invoke-RestMethod","supabase.com","New-NetFirewallRule"): assert f not in s
def test_selection_doc_keeps_activation_closed() -> None:
 d=DOC.read_text(encoding="utf-8-sig"); assert "SUPABASE_SEOUL" in d; assert "ap-northeast-2" in d; assert "Free-plan projects can be paused" in d; assert "No account, project, endpoint" in d
