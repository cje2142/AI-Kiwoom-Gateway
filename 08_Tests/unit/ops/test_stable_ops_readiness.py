from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "10_Ops" / "scripts" / "stable_ops_readiness.ps1"


def _source() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def test_readiness_requires_clean_main_and_safety_invariants() -> None:
    source = _source()
    for token in (
        "repo_clean",
        "branch_main",
        "read_only_mode",
        "auto_start_disabled",
        "manual_openapi_login",
        "execution_disabled",
        "orders_unauthorized",
        "auto_recovery_disabled",
        "retention_apply_disabled",
        "gateway_stopped",
        "rest_credentials_absent",
    ):
        assert token in source


def test_readiness_integrates_security_remote_and_archive_policy() -> None:
    source = _source()
    for token in (
        "security_audit_pass",
        "remote_transport_policy_pass",
        "ops_integrity_pass",
        "remote_transport_disabled",
        "external_listener_disabled",
        "validation_auto_delete_blocked",
        "archive_inventory_only",
        "archive_transport_unconfigured",
        "archive_destination_unconfigured",
    ):
        assert token in source


def test_external_event_evidence_does_not_fake_core_failure() -> None:
    source = _source()
    assert '"PENDING_ACTIVE_MARKET"' in source
    assert '"PENDING_REAL_OR_CONTROLLED_EVENT"' in source
    assert '"PENDING_SUPPORTED_SOURCE_EVENT"' in source
    assert "external_evidence_blocks_core_ready = $false" in source


def test_readiness_fail_closes_on_any_core_failure() -> None:
    source = _source()
    assert "$failedCore.Count -eq 0" in source
    assert '"CORE_STABLE_OPERATIONS_READY"' in source
    assert '"REVIEW_REQUIRED"' in source


def test_readiness_has_no_control_or_execution_actions() -> None:
    source = _source()
    assert "Start-Process" not in source
    assert "Stop-Process" not in source
    assert "Restart-Computer" not in source
    assert "retention_apply_enabled = $false" in source
    assert "remote_transport_enabled = $false" in source
    assert "execution_enabled = $false" in source
    assert "orders_authorized = $false" in source


def test_readiness_requires_current_ops_evidence_documents() -> None:
    source = _source()
    for name in (
        "OPS_STABLE_OPERATIONS_READINESS_2026-09-30.md",
        "OPS_OPERATION_CHECKLIST_2026-09-30.md",
        "OPS_DAILY_OPEN_REPORT_2026-09-30.md",
        "OPS_DAILY_CLOSE_REPORT_2026-09-30.md",
        "OPS_INTEGRITY_BASELINE_2026-09-30.md",
    ):
        assert name in source
