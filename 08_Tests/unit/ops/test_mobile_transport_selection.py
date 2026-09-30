from __future__ import annotations
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
POLICY = ROOT / "10_Ops" / "config" / "mobile_transport_selection_v0.1.json"
SCRIPT = ROOT / "10_Ops" / "scripts" / "validate_mobile_transport_selection.ps1"
DOC = ROOT / "01_Docs" / "MOBILE_TRANSPORT_SELECTION_v0.1.md"
def _policy() -> dict: return json.loads(POLICY.read_text(encoding="utf-8-sig"))
def test_relay_is_preferred_but_transport_remains_disabled() -> None:
 p=_policy(); assert p["preferred_candidate"]=="TLS_AUTHENTICATED_RELAY"; assert p["fallback_candidate"]=="TAILSCALE_PRIVATE"; assert p["transport_enabled"] is False; assert p["endpoint"] is None; assert p["credential_reference"] is None; assert p["network_egress_allowed"] is False
def test_selection_preserves_gateway_boundary() -> None:
 p=_policy(); assert p["local_remote_listener_allowed"] is False; assert p["public_listener_allowed"] is False; assert p["inbound_control_channel_allowed"] is False; assert p["gateway_localhost_only_required"] is True; assert p["remote_safe_snapshot_only"] is True; assert p["raw_market_payload_export_allowed"] is False; assert p["broker_credential_reuse_allowed"] is False; assert p["execution_allowed"] is False; assert p["orders_allowed"] is False
def test_selection_keeps_all_pre_network_gates() -> None:
 p=_policy()
 for key in ("operator_approval_required_before_network","threat_review_required_before_network","auth_validation_required_before_network","tls_validation_required_before_network","failure_isolation_test_required_before_network","rollback_test_required_before_network"): assert p[key] is True
def test_selection_validator_is_non_networking() -> None:
 source=SCRIPT.read_text(encoding="utf-8-sig")
 for marker in ("network_attempted=$false","listener_created=$false","credential_loaded=$false","payload_transmitted=$false"): assert marker in source.replace(" ","")
 for forbidden in ("Invoke-WebRequest","Invoke-RestMethod","TcpListener","HttpListener","New-NetFirewallRule"): assert forbidden not in source
def test_selection_doc_explains_candidate_order_without_enabling() -> None:
 doc=DOC.read_text(encoding="utf-8-sig"); assert "TLS_AUTHENTICATED_RELAY" in doc; assert "TAILSCALE_PRIVATE" in doc; assert "outbound-only" in doc; assert "transport remains NONE" in doc
