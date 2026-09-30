from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "10_Ops" / "scripts" / "daily_close_report.ps1"


def _source() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def test_daily_close_is_observation_only() -> None:
    source = _source()
    for token in (
        "action_performed = $false",
        "process_control_performed = $false",
        "login_performed = $false",
        "network_changed = $false",
        "deletion_performed = $false",
        "execution_used = $false",
        "orders_used = $false",
    ):
        assert token in source
    assert "Start-Process" not in source
    assert "Stop-Process" not in source


def test_daily_close_integrates_core_ops_sources() -> None:
    source = _source()
    for script in (
        "status_gateway.ps1",
        "audit_security.ps1",
        "cleanup_runtime_data.ps1",
        "inventory_validation_evidence.ps1",
        "remote_status_snapshot.ps1",
        "summarize_ops_day.ps1",
    ):
        assert script in source


def test_no_monitor_metrics_is_not_a_failure() -> None:
    source = _source()
    assert '"NO_MONITOR_METRICS"' in source
    assert '"SUMMARY_ERROR"' in source
    assert '"DAILY_SUMMARY_ERROR"' in source


def test_daily_close_blocks_unsafe_close_conditions() -> None:
    source = _source()
    for flag in (
        "GATEWAY_NOT_STOPPED",
        "REST_CREDENTIAL_ENV_PRESENT",
        "SECURITY_AUDIT_NOT_PASS",
        "RETENTION_APPLY_ENABLED",
        "RETENTION_REMOVAL_OBSERVED",
        "VALIDATION_EVIDENCE_MODIFIED",
        "REMOTE_TRANSPORT_ENABLED",
        "EXTERNAL_LISTENER_ENABLED",
    ):
        assert flag in source


def test_daily_close_surfaces_noncritical_runtime_review_flags() -> None:
    source = _source()
    for flag in (
        "SAFETY_BLOCK_SAMPLES_PRESENT",
        "PROCESS_DOWN_SAMPLES_PRESENT",
        "ENDPOINT_FAILURE_SAMPLES_PRESENT",
        "REST_FAILURE_DELTA_PRESENT",
        "SQLITE_FAILURE_DELTA_PRESENT",
        "STORAGE_FAILURE_DELTA_PRESENT",
        "METRICS_PERSISTENCE_FAILURE_DELTA_PRESENT",
    ):
        assert flag in source


def test_safe_verdict_is_fail_closed() -> None:
    source = _source()
    assert '"SAFE_DAILY_CLOSE"' in source
    assert '"REVIEW_REQUIRED"' in source
    assert "$criticalFound.Count -eq 0" in source
