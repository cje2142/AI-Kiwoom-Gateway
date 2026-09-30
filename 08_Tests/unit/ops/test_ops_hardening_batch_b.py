from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "10_Ops" / "scripts"


def _read(name: str) -> str:
    return (SCRIPTS / name).read_text(encoding="utf-8-sig")


def test_status_process_fault_precedes_login_waiting() -> None:
    source = _read("status_gateway.ps1")
    process_fault = 'elseif ($adapterProcess.State -ne "RUNNING" -or $consumerProcess.State -ne "RUNNING")'
    waiting = 'elseif (-not $connected)'
    assert process_fault in source
    assert waiting in source
    assert source.index(process_fault) < source.index(waiting)


def test_monitor_observes_expected_nonzero_status_states() -> None:
    source = _read("monitor_gateway.ps1")
    assert "$statusExitCode = $LASTEXITCODE" in source
    assert "$statusExitCode -notin @(0, 1, 2)" in source
    assert "status_exit_code = [int]$statusExitCode" in source
    assert "status_reason_codes = @($status.reason_codes)" in source
    assert 'throw "status_gateway JSON collection failed"' not in source


def test_status_exposes_component_reason_codes() -> None:
    source = _read("status_gateway.ps1")
    for token in (
        "ADAPTER_PROCESS_",
        "CONSUMER_PROCESS_",
        "ADAPTER_HEALTH_UNREACHABLE",
        "CONSUMER_HEALTH_UNREACHABLE",
        "OPENAPI_NOT_CONNECTED",
        "REALTIME_NOT_REGISTERED",
        "PARTIAL_PROCESS_SET",
    ):
        assert token in source
    assert "reason_codes = @($reasonCodes | Select-Object -Unique)" in source


def test_retention_remains_dry_run_and_fail_closed() -> None:
    source = _read("cleanup_runtime_data.ps1")
    common = _read("Retention.Common.ps1")
    assert "retention_apply_enabled -ne $true" in source
    assert 'throw "Retention deletion is disabled' in source
    assert 'throw "Retention apply requires Gateway overall=STOPPED"' in source
    assert '"OPS_IDENTITY_STATE"' in common
    assert '"VALIDATION_EVIDENCE_LONG_TERM"' in common
    assert '"UNAPPROVED_RETENTION_ROOT"' in common
    assert "apply_requires_stopped = $true" in source
    assert "protected_count" in source
    assert "candidate_bytes" in source


def test_start_stop_scripts_preserve_manual_recovery_model() -> None:
    start = _read("start_gateway.ps1")
    stop = _read("stop_gateway.ps1")
    assert "Get-ManagedProcessState" in start
    assert "PID_MISMATCH" in start
    assert "STALE_PID" in start
    assert "Test-TcpPortOpen" in start
    assert "Get-ManagedProcessState" in stop
    assert "refusing to terminate PID" in stop
    assert "Stop-Process" in stop
