from __future__ import annotations
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
POLICY=ROOT/"10_Ops"/"config"/"tls_relay_pre_network_gate_v0.1.json"
SCRIPT=ROOT/"10_Ops"/"scripts"/"validate_tls_relay_pre_network_gate.ps1"
DOC=ROOT/"01_Docs"/"TLS_RELAY_THREAT_MODEL_v0.1.md"
def _p()->dict:return json.loads(POLICY.read_text(encoding="utf-8-sig"))
def test_pre_network_gate_is_offline() -> None:
 p=_p();assert p["status"]=="PRE_NETWORK_DESIGN_ONLY";assert p["transport"]=="TLS_AUTHENTICATED_RELAY";assert p["transport_enabled"] is False;assert p["network_egress_allowed"] is False;assert p["endpoint"] is None;assert p["endpoint_allowlist"]==[];assert p["credential_reference"] is None
def test_endpoint_and_tls_fail_closed_rules() -> None:
 p=_p();assert p["wildcard_endpoint_allowed"] is False;assert p["redirects_allowed"] is False;assert p["tls_required"] is True;assert p["tls_hostname_verification_required"] is True;assert p["tls_certificate_verification_required"] is True;assert p["tls_verification_bypass_allowed"] is False
def test_gateway_and_payload_boundary_is_preserved() -> None:
 p=_p();assert p["gateway_localhost_only_required"] is True;assert p["local_remote_listener_allowed"] is False;assert p["inbound_control_channel_allowed"] is False;assert p["remote_safe_snapshot_only"] is True;assert p["raw_market_payload_export_allowed"] is False;assert p["mobile_read_only_required"] is True;assert p["remote_commands_allowed"] is False;assert p["execution_allowed"] is False;assert p["orders_allowed"] is False
def test_reliability_privacy_and_rollback_gates_required() -> None:
 p=_p()
 for k in ("audit_payload_body_allowed","broker_credential_reuse_allowed"):assert p[k] is False
 for k in ("payload_sha256_required","freshness_timestamp_required","bounded_retry_required","publish_timeout_required","bounded_queue_required","relay_ttl_required","failure_isolation_required","rollback_and_revoke_required","operator_approval_required_before_network"):assert p[k] is True
def test_validator_never_networks() -> None:
 s=SCRIPT.read_text(encoding="utf-8-sig").replace(" ","")
 for m in ("network_attempted=$false","endpoint_resolved=$false","credential_loaded=$false","tls_session_created=$false","payload_transmitted=$false"):assert m in s
 for f in ("Invoke-WebRequest","Invoke-RestMethod","TcpClient","HttpClient","New-NetFirewallRule"):assert f not in s
def test_threat_model_covers_required_failure_classes() -> None:
 d=DOC.read_text(encoding="utf-8-sig")
 for t in ("Payload expansion","Credential crossover","Endpoint substitution","TLS interception","Replay / duplicate","Retry storm","Relay retention","Audit leakage","Mobile privilege escalation","Relay compromise"):assert t in d
 assert "PRE_NETWORK gate may PASS while transport itself remains OFF" in d
