from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "10_Ops" / "scripts" / "daily_open_report.ps1"


def _source() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def test_daily_open_is_observation_only() -> None:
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


def test_daily_open_integrates_readiness_start_pre_remote_and_retention() -> None:
    source = _source()
    for script in (
        "stable_ops_readiness.ps1",
        "operation_checklist.ps1",
        "remote_status_snapshot.ps1",
        "cleanup_runtime_data.ps1",
    ):
        assert script in source
    assert '"START_PRE"' in source


def test_daily_open_requires_clean_safe_preconditions() -> None:
    source = _source()
    assert '"CORE_STABLE_OPERATIONS_READY"' in source
    assert '"READY_FOR_MANUAL_START"' in source
    assert '"READY_FOR_DAILY_OPERATION"' in source
    assert '"REVIEW_REQUIRED"' in source


def test_daily_open_blocks_transport_and_retention_changes() -> None:
    source = _source()
    for flag in (
        "REMOTE_TRANSPORT_ENABLED",
        "EXTERNAL_LISTENER_ENABLED",
        "RETENTION_APPLY_ENABLED",
        "RETENTION_REMOVAL_OBSERVED",
    ):
        assert flag in source


def test_daily_open_only_recommends_manual_start() -> None:
    source = _source()
    assert '"RUN_START_GATEWAY_MANUALLY"' in source
    assert '"REVIEW_FAILED_CHECKS"' in source
