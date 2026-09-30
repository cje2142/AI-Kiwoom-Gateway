from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "10_Ops" / "scripts" / "operation_checklist.ps1"


def _source() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def test_checklist_has_four_explicit_phases() -> None:
    source = _source()
    for phase in ("START_PRE", "START_POST", "STOP_PRE", "STOP_POST"):
        assert phase in source


def test_checklist_preserves_manual_control_boundary() -> None:
    source = _source()
    assert "action_performed = $false" in source
    assert "process_control_performed = $false" in source
    assert "login_performed = $false" in source
    assert "network_changed = $false" in source
    assert "execution_used = $false" in source
    assert "orders_used = $false" in source
    assert "Start-Process" not in source
    assert "Stop-Process" not in source


def test_start_pre_requires_clean_safe_stopped_baseline() -> None:
    source = _source()
    for token in (
        "repo_clean",
        "gateway_stopped",
        "adapter_not_started",
        "consumer_not_started",
        "adapter_port_closed",
        "consumer_port_closed",
        "adapter_executable_present",
        "consumer_runner_present",
        "READY_FOR_MANUAL_START",
    ):
        assert token in source


def test_start_post_accepts_waiting_or_ready_only() -> None:
    source = _source()
    assert "WAITING_FOR_OPENAPI_LOGIN" in source
    assert '"READY"' in source
    assert "if_ready_server_production" in source
    assert "if_ready_realtime_registered" in source
    assert "START_SEQUENCE_VALID" in source


def test_stop_phases_require_active_then_stopped() -> None:
    source = _source()
    assert "READY_FOR_MANUAL_STOP" in source
    assert "SAFE_TO_LEAVE_STOPPED" in source
    assert "adapter_port_closed" in source
    assert "consumer_port_closed" in source


def test_checklist_fail_closes() -> None:
    source = _source()
    assert '$failed.Count -eq 0' in source
    assert '"REVIEW_REQUIRED"' in source
