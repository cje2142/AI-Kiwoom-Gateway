from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

import pytest


ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "10_Ops" / "scripts"
START = SCRIPTS / "start_storage_ingestion_host.ps1"
STATUS = SCRIPTS / "status_storage_ingestion_host.ps1"
STOP = SCRIPTS / "stop_storage_ingestion_host.ps1"
MODULE = SCRIPTS / "storage_host_scm_contract.ps1"
SERVICE_NAME = "AIKiwoomStorageHost"
SERVICE_ACCOUNT = r"NT AUTHORITY\LocalService"
REPOSITORY = Path(r"D:\Gateway")
PYTHON = Path(r"D:\chatgpr\GatewayRuntime\AI-Kiwoom-Gateway\v0.1\python313\python.exe")
ENTRYPOINT = REPOSITORY / "04_Core" / "src" / "ai_kiwoom_gateway" / "runtime" / "storage_host_service_entrypoint.py"


def _powershell() -> str | None:
    return shutil.which("pwsh") or shutil.which("powershell")


def _q(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _activation() -> dict[str, object]:
    return {
        "enabled": True, "activation_authorized": True,
        "mode": "OPENAPI_FUTURES_READ_ONLY",
        "repository_root": str(REPOSITORY), "service_name": SERVICE_NAME,
        "service_identity": "NT AUTHORITY\\LOCAL SERVICE",
        "source_identity": "install/epoch", "read_only": True,
        "network_start_allowed": True, "live_subscription_allowed": True,
        "execution_enabled": False, "orders_authorized": False,
        "market_capture_enabled": False, "auto_start": False,
    }


def _harness(tmp_path: Path, *, state: str = "Stopped", account: str = SERVICE_ACCOUNT,
             activation: dict[str, object] | None = None, missing: bool = False,
             start_error: str | None = None, wait_error: str | None = None,
             stop_error: str | None = None, cim_error: str | None = None) -> str:
    pd = tmp_path / "ProgramData"
    activation_path = pd / "AIKG-StorageHost-v0.1" / "activation.json"
    activation_path.parent.mkdir(parents=True)
    activation_path.write_text(json.dumps(activation or _activation()), encoding="utf-8")
    digest = hashlib.sha256(activation_path.read_bytes()).hexdigest()
    image = (f'"{PYTHON}" "{ENTRYPOINT}" --activation-file "{activation_path}" '
             f'--activation-sha256 {digest} --repository-root "{REPOSITORY}"')
    lines = [
        "$global:MockCalls = [System.Collections.Generic.List[string]]::new()",
        "$env:ProgramData = " + _q(str(pd)),
        "function Get-Service { param($Name,$ErrorAction) $global:MockCalls.Add('Get-Service'); if (" + ('$true' if missing else '$false') + ") { return $null }; return $global:MockService }",
        "function Get-CimInstance { param($ClassName,$Filter,$ErrorAction) $global:MockCalls.Add('Get-CimInstance'); " + (f"throw {_q(cim_error)}; " if cim_error else "") + "return $global:MockDetails }",
        "function Start-Service { param($InputObject) $global:MockCalls.Add('Start-Service'); " + (f"throw {_q(start_error)}; " if start_error else "") + "$global:MockService.Status = [System.ServiceProcess.ServiceControllerStatus]::Running }",
        "function Stop-Service { param($InputObject,$ErrorAction) $global:MockCalls.Add('Stop-Service'); " + (f"throw {_q(stop_error)}; " if stop_error else "") + "$global:MockService.Status = [System.ServiceProcess.ServiceControllerStatus]::Stopped }",
        "function Get-Content { param($LiteralPath,$Raw,$Encoding) if ($LiteralPath -like '*storage_ingestion_host_v0.1.json') { return '{\"enabled\":false,\"activation_authorized\":false}' }; return [IO.File]::ReadAllText($LiteralPath) }",
        "function Get-Item { param($LiteralPath,$Force,$ErrorAction) if (-not [IO.File]::Exists($LiteralPath)) { throw 'mock file missing' }; return [PSCustomObject]@{PSIsContainer=$false;Attributes=[IO.FileAttributes]::Normal} }",
        "function Test-Path { param($LiteralPath,$PathType) return [IO.File]::Exists($LiteralPath) }",
        "function Get-FileHash { param($LiteralPath,$Algorithm,$ErrorAction) $sha=[Security.Cryptography.SHA256]::Create(); try { $b=[IO.File]::ReadAllBytes($LiteralPath); return [PSCustomObject]@{Hash=([Convert]::ToHexString($sha.ComputeHash($b)))} } finally {$sha.Dispose()} }",
        "$global:MockService = [PSCustomObject]@{Status=[System.ServiceProcess.ServiceControllerStatus]::" + state + "}",
        "Add-Member -InputObject $global:MockService -MemberType ScriptMethod -Name WaitForStatus -Value { param($Expected,$Timeout) $global:MockCalls.Add('WaitForStatus'); " + (f"throw {_q(wait_error)}; " if wait_error else "") + "$this.Status=$Expected }",
        "$global:MockDetails = [PSCustomObject]@{StartName=" + _q(account) + ";PathName=" + _q(image) + ";State='" + state + "';ProcessId=1234}",
        ". " + _q(str(MODULE)),
    ]
    return "\n".join(lines)


def _invoke(script: Path, harness: str, extra: str = "") -> subprocess.CompletedProcess[str]:
    exe = _powershell()
    if exe is None:
        pytest.skip("PowerShell is not installed on this test host")
    command = ("$ErrorActionPreference='Stop'; " + harness + "; try { & " + _q(str(script))
               + " -RepositoryRoot " + _q(str(REPOSITORY)) + (" " + extra if extra else "")
               + " } catch { [Console]::Error.WriteLine($_.Exception.Message); exit 23 }")
    return subprocess.run([exe, "-NoProfile", "-NonInteractive", "-Command", command],
                          capture_output=True, text=True, check=False, timeout=20)


def _payload(result: subprocess.CompletedProcess[str]) -> dict[str, object]:
    assert result.returncode == 0, result.stderr
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    assert lines, result.stdout
    return json.loads(lines[-1])


def test_start_mock_success_and_already_running(tmp_path: Path) -> None:
    started = _payload(_invoke(START, _harness(tmp_path / "started")))
    assert started["decision"] == "STARTED_READY"
    already = _payload(_invoke(START, _harness(tmp_path / "already", state="Running")))
    assert already["decision"] == "ALREADY_RUNNING"


def test_start_mock_rejects_wrong_account_and_invalid_activation(tmp_path: Path) -> None:
    wrong_account = _invoke(START, _harness(tmp_path / "account", account="LocalSystem"))
    assert wrong_account.returncode == 23 and "LocalService" in wrong_account.stderr
    bad_activation = _activation()
    bad_activation["source_identity"] = ""
    invalid = _invoke(START, _harness(tmp_path / "activation", activation=bad_activation))
    assert invalid.returncode == 23 and "Activation" in invalid.stderr


def test_start_mock_start_failure_and_wait_timeout_propagate(tmp_path: Path) -> None:
    start_failure = _invoke(START, _harness(tmp_path / "start-failure", start_error="mock start denied"))
    assert start_failure.returncode == 23 and "mock start denied" in start_failure.stderr
    wait_timeout = _invoke(START, _harness(tmp_path / "wait-timeout", wait_error="mock wait timeout"))
    assert wait_timeout.returncode == 23 and "mock wait timeout" in wait_timeout.stderr


def test_status_mock_ready_not_installed_and_invalid_activation(tmp_path: Path) -> None:
    ready = _payload(_invoke(STATUS, _harness(tmp_path / "ready", state="Running")))
    assert ready["reported_state"] == "READY"
    absent = _payload(_invoke(STATUS, _harness(tmp_path / "absent", missing=True)))
    assert absent["reported_state"] == "NOT_INSTALLED"
    invalid = _payload(_invoke(STATUS, _harness(tmp_path / "invalid", account="LocalSystem")))
    assert invalid["reported_state"] == "ACTIVATION_INVALID"


def test_status_mock_cim_failure_never_reports_ready(tmp_path: Path) -> None:
    result = _invoke(STATUS, _harness(tmp_path / "cim", cim_error="mock CIM unavailable"))
    assert result.returncode != 0 or '"reported_state":"READY"' not in result.stdout


def test_stop_describe_only_and_stop_failure_are_mocked(tmp_path: Path) -> None:
    described = _payload(_invoke(STOP, _harness(tmp_path / "describe"), "-DescribeOnly"))
    assert described["decision"] == "DESCRIBE_ONLY"
    # Stop-Service is only a PowerShell function in this process; no native SCM cmdlet is reachable.
    failed = _invoke(STOP, _harness(tmp_path / "stop-failure", stop_error="mock stop denied"))
    assert failed.returncode == 23 and "mock stop denied" in failed.stderr


def test_stop_refuses_wrong_image_path_before_mock_stop(tmp_path: Path) -> None:
    bad = '"C:\\Other\\python.exe" "D:\\Other\\entry.py" --activation-file "D:\\bad.json" --activation-sha256 ' + 'a' * 64 + ' --repository-root "D:\\Wrong"'
    # The deliberately bad ImagePath is injected after creating a fully isolated harness.
    harness = _harness(tmp_path / "bad-image")
    harness = harness.replace("$global:MockDetails = [PSCustomObject]@{StartName=" + _q(SERVICE_ACCOUNT),
                              "$global:MockDetails = [PSCustomObject]@{StartName=" + _q(SERVICE_ACCOUNT))
    harness = harness.replace("PathName=" + _q(str(PYTHON)), "PathName=" + _q(bad))
    refused = _invoke(STOP, harness, "-DescribeOnly")
    assert refused.returncode == 23


def test_scripts_and_module_parse_without_invoking_them(tmp_path: Path) -> None:
    exe = _powershell()
    if exe is None:
        pytest.skip("PowerShell is not installed on this test host")
    for script in (START, STATUS, STOP, MODULE):
        command = ("$tokens=$null;$errors=$null;[System.Management.Automation.Language.Parser]::ParseFile("
                   + _q(str(script)) + ",[ref]$tokens,[ref]$errors)|Out-Null;if($errors.Count){exit 17}")
        result = subprocess.run([exe, "-NoProfile", "-NonInteractive", "-Command", command],
                                capture_output=True, text=True, check=False, timeout=15)
        assert result.returncode == 0, result.stderr
