from __future__ import annotations

"""Isolated regression tests for G1 SCM status/activation boundary contracts.

These tests inspect source and, where available, use a child PowerShell process
with mocked SCM cmdlets. They must never call the real SCM or a live service.
"""

import shutil
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[3]
START = ROOT / "10_Ops" / "scripts" / "start_storage_ingestion_host.ps1"
STATUS = ROOT / "10_Ops" / "scripts" / "status_storage_ingestion_host.ps1"
ENTRYPOINT = ROOT / "04_Core" / "src" / "ai_kiwoom_gateway" / "runtime" / "storage_host_service_entrypoint.py"


def _powershell() -> str | None:
    return shutil.which("powershell.exe") or shutil.which("powershell")


def _source(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def _run_ps(tmp_path: Path, body: str) -> subprocess.CompletedProcess[str]:
    exe = _powershell()
    if exe is None:
        pytest.skip("Windows PowerShell is required for the isolated PowerShell mock harness")
    script = tmp_path / "isolated_scm_contract.ps1"
    script.write_text(body, encoding="utf-8-sig")
    return subprocess.run(
        [exe, "-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(script)],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )


def test_status_contract_reports_scoped_readiness_not_live_health() -> None:
    source = _source(STATUS)
    assert "'READY'" in source
    assert "SCM_RUNNING_AFTER_HOST_READINESS_HANDSHAKE" in source
    assert "database_inspection = $false" in source
    assert "adapter_network_query = $false" in source
    assert "Invoke-RestMethod" not in source
    assert "OpenApiWindowsClient" not in source


def test_status_contract_fails_closed_on_invalid_activation_and_non_running_service() -> None:
    source = _source(STATUS)
    assert "'ACTIVATION_INVALID'" in source
    assert "$service.State -eq 'Running'" in source
    assert "[string]$service.StartName -ne 'NT AUTHORITY\\LocalService'" in source
    assert "Pinned activation file SHA-256 mismatch." in source


def test_start_precheck_is_narrow_and_python_entrypoint_is_authoritative() -> None:
    start = _source(START)
    entrypoint = _source(ENTRYPOINT)
    assert start.index("Get-FileHash") < start.index("Start-Service")
    assert start.index("$contractOk") < start.index("Start-Service")
    # Start's cheap policy check must not be represented as the DB/Adapter validator.
    assert "_verify_adapter_status(record)" in entrypoint
    assert "_verify_database_metadata(record, target.database_path)" in entrypoint
    assert "validate_activation_record(record, current_identity=adapter_identity)" in entrypoint
    # The final host lifecycle gate is implemented in the service runtime, not by
    # the PowerShell precheck.
    assert "Host did not report healthy READY after startup" in _source(
        ROOT / "04_Core" / "src" / "ai_kiwoom_gateway" / "runtime" / "storage_host_service.py"
    )


def test_status_power_shell_mock_never_calls_real_scm_or_network(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    scripts = repo / "10_Ops" / "scripts"
    config = repo / "10_Ops" / "config"
    scripts.mkdir(parents=True)
    config.mkdir(parents=True)
    # Design template is disabled and never used as runtime activation.
    (config / "storage_ingestion_host_v0.1.json").write_text(
        '{"enabled":false,"activation_authorized":false}', encoding="utf-8"
    )
    status_script = scripts / "status_storage_ingestion_host.ps1"
    status_script.write_text(_source(STATUS), encoding="utf-8-sig")
    body = f'''
$ErrorActionPreference = 'Stop'
$global:Calls = [System.Collections.Generic.List[string]]::new()
function global:Get-CimInstance {{
    param([string]$ClassName,[string]$Filter,[string]$ErrorAction)
    $global:Calls.Add('Get-CimInstance')
    return $null
}}
function Get-Service {{ throw 'REAL_OR_UNEXPECTED_SERVICE_QUERY' }}
function Invoke-RestMethod {{ throw 'NETWORK_MUST_NOT_BE_USED' }}
$result = & '{status_script}' -RepositoryRoot '{repo}'
$value = $result | ConvertFrom-Json
if ($value.reported_state -ne 'NOT_INSTALLED') {{ throw 'BAD_NOT_INSTALLED_STATE' }}
if ($value.adapter_network_query -ne $false -or $value.database_inspection -ne $false) {{ throw 'BAD_SCOPE' }}
if ($global:Calls.Count -ne 1 -or $global:Calls[0] -ne 'Get-CimInstance') {{ throw 'UNEXPECTED_CALLS' }}
'ISOLATED_STATUS_MOCK=PASS'
'''
    result = _run_ps(tmp_path, body)
    assert result.returncode == 0, result.stdout + "\n" + result.stderr
    assert "ISOLATED_STATUS_MOCK=PASS" in result.stdout


def test_status_source_does_not_claim_fresh_health_probe() -> None:
    source = _source(STATUS)
    assert "SCM_RUNNING_AFTER_HOST_READINESS_HANDSHAKE" in source
    assert "fresh" not in source.lower()
    assert "live health" not in source.lower()


def test_no_test_harness_invokes_real_service_controls() -> None:
    # This source-level guard ensures the new suite remains test-only.
    source = Path(__file__).read_text(encoding="utf-8")
    # Check command-invocation tokens only; contract-source assertions elsewhere
    # legitimately mention Start-Service and Stop-Service as text.
    executable_tokens = [
        line.strip() for line in source.splitlines()
        if line.lstrip().startswith(("subprocess.run(", "os.system(", "Popen("))
    ]
    assert not any("Start-Service" in token or "Stop-Service" in token or "sc.exe" in token.lower() for token in executable_tokens)
    assert not any("WinDLL" in token for token in executable_tokens)
