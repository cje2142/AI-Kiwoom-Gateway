from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
POLICY = ROOT / "10_Ops" / "config" / "mobile_transport_poc_v0.1.json"
SCRIPT = ROOT / "10_Ops" / "scripts" / "validate_mobile_transport_poc.ps1"
DOC = ROOT / "01_Docs" / "MOBILE_TRANSPORT_POC_v0.1.md"

def _policy() -> dict:
    return json.loads(POLICY.read_text(encoding="utf-8-sig"))

def test_mobile_transport_poc_is_design_only_and_disabled() -> None:
    p = _policy()
    assert p["status"] == "DESIGN_ONLY"
    assert p["enabled"] is False
    assert p["mode"] == "DRY_RUN_SERIALIZE_ONLY"
    assert p["endpoint"] is None
    assert p["credential_reference"] is None
    assert p["network_egress_allowed"] is False
    assert p["external_listener_enabled"] is False

def test_mobile_transport_poc_has_no_control_or_sensitive_export() -> None:
    p = _policy()
    for key in ("inbound_control_channel_allowed", "broker_credential_reuse_allowed", "raw_market_payload_export_allowed", "account_identifier_export_allowed", "process_identifier_export_allowed", "local_path_export_allowed", "machine_identifier_export_allowed", "remote_commands_allowed", "execution_allowed", "orders_allowed", "gateway_blocking_allowed", "audit_payload_body_allowed"):
        assert p[key] is False

def test_mobile_transport_poc_source_is_remote_safe_snapshot_only() -> None:
    p = _policy()
    assert p["source"] == "runtime_data/ops/state/remote_status_snapshot.json"
    assert p["payload_contract"] == "REMOTE_MONITORING_CONTRACT_v0.1"

def test_mobile_transport_poc_validator_is_non_networking() -> None:
    source = SCRIPT.read_text(encoding="utf-8-sig")
    for marker in ("network_attempted = $false", "listener_created = $false", "firewall_changed = $false", "routes_changed = $false", "credential_loaded = $false", "payload_transmitted = $false"):
        assert marker in source
    for forbidden in ("Invoke-WebRequest", "Invoke-RestMethod", "New-NetFirewallRule", "Start-Process", "TcpListener", "HttpListener"):
        assert forbidden not in source

def test_mobile_transport_poc_doc_preserves_fail_closed_boundary() -> None:
    doc = DOC.read_text(encoding="utf-8-sig")
    assert "DRY-RUN ONLY / NETWORK DISABLED" in doc
    assert "There is no inbound control channel." in doc
    assert "Failure means remote delivery is skipped." in doc
    assert "Until then, external transport remains OFF." in doc
