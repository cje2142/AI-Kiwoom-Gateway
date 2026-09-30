from __future__ import annotations
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
POLICY=ROOT/"10_Ops"/"config"/"tls_relay_pre_activation_v0.1.json"
SCRIPT=ROOT/"10_Ops"/"scripts"/"validate_tls_relay_pre_activation.ps1"
DOC=ROOT/"01_Docs"/"TLS_RELAY_PRE_ACTIVATION_CONTRACT_v0.1.md"
def _p(): return json.loads(POLICY.read_text(encoding="utf-8-sig"))
def test_pre_activation_keeps_provider_and_network_unset() -> None:
 p=_p(); assert p["provider_selected"] is False; assert p["provider_name"] is None; assert p["transport_enabled"] is False; assert p["network_egress_allowed"] is False; assert p["endpoint"] is None; assert p["endpoint_allowlist"]==[]; assert p["credential_reference"] is None
def test_endpoint_auth_tls_rules_fail_closed() -> None:
 p=_p(); assert p["exact_https_hostname_required"] is True; assert p["wildcard_endpoint_allowed"] is False; assert p["redirects_allowed"] is False; assert p["broker_credential_reuse_allowed"] is False; assert p["credential_revocation_required"] is True; assert p["credential_rotation_required"] is True; assert p["tls_hostname_verification_required"] is True; assert p["tls_certificate_verification_required"] is True
def test_runtime_limits_and_retention_are_required() -> None:
 p=_p()
 for k in ("payload_size_limit_required","publish_frequency_limit_required","timeout_limit_required","retry_limit_required","backoff_required","queue_depth_limit_required","relay_ttl_required","history_if_enabled_must_be_bounded"): assert p[k] is True
def test_mobile_cost_and_rollback_gates_are_required() -> None:
 p=_p(); assert p["mobile_read_only_required"] is True; assert p["remote_commands_allowed"] is False; assert p["execution_allowed"] is False; assert p["orders_allowed"] is False; assert p["audit_payload_body_allowed"] is False
 for k in ("cost_ceiling_required","operations_complexity_review_required","kill_switch_required","rollback_to_none_required","operator_approval_required_before_activation"): assert p[k] is True
def test_validator_is_non_networking() -> None:
 s=SCRIPT.read_text(encoding="utf-8-sig").replace(" ","")
 for m in ("network_attempted=$false","credential_loaded=$false","endpoint_resolved=$false","payload_transmitted=$false"): assert m in s
 for f in ("Invoke-WebRequest","Invoke-RestMethod","HttpClient","TcpClient","New-NetFirewallRule"): assert f not in s
def test_contract_is_provider_neutral_and_pre_activation_only() -> None:
 d=DOC.read_text(encoding="utf-8-sig"); assert "PROVIDER-NEUTRAL" in d; assert "Provider not selected" in d; assert "cost ceiling" in d.lower(); assert "kill switch" in d.lower(); assert "Network egress OFF" in d
