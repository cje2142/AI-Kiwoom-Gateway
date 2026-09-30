from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
POLICY = ROOT / "10_Ops" / "config" / "remote_transport_policy_v0.1.json"
SCRIPT = ROOT / "10_Ops" / "scripts" / "validate_remote_transport_policy.ps1"
DOC = ROOT / "01_Docs" / "REMOTE_TRANSPORT_SECURITY_v0.1.md"


def _policy() -> dict:
    return json.loads(POLICY.read_text(encoding="utf-8-sig"))


def test_remote_transport_disabled_by_default() -> None:
    policy = _policy()
    assert policy["enabled"] is False
    assert policy["transport"] == "NONE"
    assert policy["external_listener_enabled"] is False
    assert policy["bind_scope"] == "NO_LISTENER"


def test_remote_transport_is_observation_only() -> None:
    policy = _policy()
    assert policy["read_only"] is True
    assert policy["remote_commands_allowed"] is False
    assert policy["broker_login_allowed"] is False
    assert policy["process_control_allowed"] is False
    assert policy["execution_allowed"] is False
    assert policy["orders_allowed"] is False
    assert policy["retention_control_allowed"] is False


def test_remote_transport_blocks_sensitive_exports() -> None:
    policy = _policy()
    assert policy["credential_export_allowed"] is False
    assert policy["raw_market_payload_export_allowed"] is False
    assert policy["account_identifier_export_allowed"] is False
    assert policy["secret_storage_allowed"] is False


def test_remote_transport_requires_security_gates_before_enable() -> None:
    policy = _policy()
    assert policy["authentication_required"] is True
    assert policy["encryption_required"] is True
    assert policy["audit_required_before_enable"] is True
    assert policy["operator_approval_required_before_enable"] is True


def test_policy_validator_is_non_mutating() -> None:
    source = SCRIPT.read_text(encoding="utf-8-sig")
    assert "network_changed = $false" in source
    assert "firewall_changed = $false" in source
    assert "routes_changed = $false" in source
    assert "listener_created = $false" in source
    assert "Start-Process" not in source
    assert "New-NetFirewallRule" not in source


def test_security_doc_requires_outbound_only_and_no_control_channel() -> None:
    doc = DOC.read_text(encoding="utf-8-sig")
    assert "Preferred architecture is outbound-only" in doc
    assert "No direct public listener" in doc
    assert "Remote monitoring is observation-only." in doc
    assert "Do not enable external transport yet." in doc
