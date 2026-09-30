from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "10_Ops" / "scripts"
REMOTE_DOC = ROOT / "01_Docs" / "REMOTE_MONITORING_CONTRACT_v0.1.md"
RUNBOOK = ROOT / "01_Docs" / "OPS_RUNBOOK_v0.1.md"


def _snapshot_source() -> str:
    return (SCRIPTS / "remote_status_snapshot.ps1").read_text(
        encoding="utf-8-sig"
    )


def test_remote_snapshot_is_local_and_transport_disabled() -> None:
    source = _snapshot_source()
    assert "remote_safe = $true" in source
    assert "transport_configured = $false" in source
    assert "external_listener_enabled = $false" in source
    assert "remote_status_snapshot.json" in source
    assert '$monitorPaths.State' in source


def test_remote_snapshot_excludes_sensitive_detail_classes() -> None:
    source = _snapshot_source()
    for token in (
        "secret_values_included = $false",
        "credential_presence_included = $false",
        "account_identifiers_included = $false",
        "process_ids_included = $false",
        "local_paths_included = $false",
        "machine_identifier_included = $false",
        "raw_market_payload_included = $false",
    ):
        assert token in source


def test_remote_snapshot_preserves_manual_safety_policy() -> None:
    source = _snapshot_source()
    assert "auto_start_enabled" in source
    assert "manual_openapi_login" in source
    assert "execution_enabled" in source
    assert "orders_authorized" in source
    assert "auto_recovery_enabled" in source
    assert "retention_apply_enabled" in source


def test_remote_monitoring_contract_requires_separate_transport_review() -> None:
    doc = REMOTE_DOC.read_text(encoding="utf-8-sig")
    assert "EXTERNAL TRANSPORT NOT CONFIGURED" in doc
    assert "public HTTP server" in doc
    assert "port forwarding" in doc
    assert "Any future transport requires a separate security review." in doc
    assert "must never be treated as an authorization channel" in doc


def test_runbook_covers_core_operational_states() -> None:
    doc = RUNBOOK.read_text(encoding="utf-8-sig")
    for heading in (
        "## STOPPED",
        "## WAITING_FOR_OPENAPI_LOGIN",
        "## READY",
        "## DEGRADED",
        "## SAFETY_BLOCK",
        "## Callback not observed",
        "## OpenAPI disconnect",
        "## Consumer failure",
        "## Adapter failure",
    ):
        assert heading in doc


def test_runbook_rejects_unsafe_automation_and_false_failure_inference() -> None:
    doc = RUNBOOK.read_text(encoding="utf-8-sig")
    assert "Automatic recovery remains disabled." in doc
    assert "Callback silence alone is not SYSTEM_FAILURE." in doc
    assert "do not bypass the invariant" in doc
    assert "Production login manually" in doc
