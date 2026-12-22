from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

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
PYTHON = Path(
    r"D:\chatgpr\GatewayRuntime\AI-Kiwoom-Gateway\v0.1\python313\python.exe"
)
ENTRYPOINT = (
    REPOSITORY
    / "04_Core"
    / "src"
    / "ai_kiwoom_gateway"
    / "runtime"
    / "storage_host_service_entrypoint.py"
)


def _powershell() -> str | None:
    return shutil.which("pwsh") or shutil.which("powershell")


def _ps_quote(value: str) -> str:
    """Quote one value as a PowerShell single-quoted literal."""
    return "'" + value.replace("'", "''") + "'"


def _activation() -> dict[str, object]:
    return {
        "enabled": True,
        "activation_authorized": True,
        "mode": "OPENAPI_FUTURES_READ_ONLY",
        "repository_root": str(REPOSITORY),
        "service_name": SERVICE_NAME,
        "service_identity": "NT AUTHORITY\\LOCAL SERVICE",
        "source_identity": "install/epoch",
        "read_only": True,
        "network_start_allowed": True,
        "live_subscription_allowed": True,
        "execution_enabled": False,
        "orders_authorized": False,
        "market_capture_enabled": False,
        "auto_start": False,
    }


def _harness(
    tmp_path: Path,
    *,
    state: str = "Stopped",
    account: str = SERVICE_ACCOUNT,
    activation: dict[str, object] | None = None,
    missing: bool = False,
    start_error: str | None = None,
    wait_error: str | None = None,
    stop_error: str | None = None,
    cim_error: str | None = None,
    image_override: str | None = None,
) -> str:
    """Create a PowerShell harness whose SCM commands are shadowed by mocks."""
    program_data = tmp_path / "ProgramData"
    activation_path = (
        program_data / "AIKG-StorageHost-v0.1" / "activation.json"
    )
    activation_path.parent.mkdir(parents=True, exist_ok=True)
    activation_path.write_text(
        json.dumps(activation if activation is not None else _activation()),
        encoding="utf-8",
    )
    activation_hash = hashlib.sha256(activation_path.read_bytes()).hexdigest()

    image_path = (
        f'"{PYTHON}" "{ENTRYPOINT}" '
        f'--activation-file "{activation_path}" '
        f'--activation-sha256 {activation_hash} '
        f'--repository-root "{REPOSITORY}"'
    )
    if image_override is not None:
        image_path = image_override

    config_path_pattern = "*storage_ingestion_host_v0.1.json"
    config_json = json.dumps(
        {"enabled": False, "activation_authorized": False},
        separators=(",", ":"),
    )

    lines = [
        "Add-Type -AssemblyName System.ServiceProcess",
        "$global:MockCalls = [System.Collections.Generic.List[string]]::new()",
        "$env:ProgramData = " + _ps_quote(str(program_data)),
        (
            "function Get-Service { param($Name,$ErrorAction) "
            "$global:MockCalls.Add('Get-Service'); "
            + ("return $null; " if missing else "return $global:MockService; ")
            + "}"
        ),
        (
            "function Get-CimInstance { [CmdletBinding()] param($ClassName,$Filter) "
            "$global:MockCalls.Add('Get-CimInstance'); "
            + ("return $null; " if missing else "")
            + (
                f"Write-Error -Message {_ps_quote(cim_error)}; return $null; "
                if cim_error
                else ""
            )
            + "return $global:MockDetails }"
        ),
        (
            "function Start-Service { param($InputObject,$ErrorAction) "
            "$global:MockCalls.Add('Start-Service'); "
            + (f"throw {_ps_quote(start_error)}; " if start_error else "")
            + "$global:MockService.Status = "
            "[System.ServiceProcess.ServiceControllerStatus]::Running }"
        ),
        (
            "function Stop-Service { param($InputObject,$ErrorAction) "
            "$global:MockCalls.Add('Stop-Service'); "
            + (f"throw {_ps_quote(stop_error)}; " if stop_error else "")
            + "$global:MockService.Status = "
            "[System.ServiceProcess.ServiceControllerStatus]::Stopped }"
        ),
        (
            "function Get-Content { param($LiteralPath,[switch]$Raw,$Encoding) "
            f"if ($LiteralPath -like {_ps_quote(config_path_pattern)}) "
            f"{{ return {_ps_quote(config_json)} }} "
            "return [IO.File]::ReadAllText($LiteralPath) }"
        ),
        (
            "function Test-Path { param($LiteralPath,$PathType) "
            f"if ($LiteralPath -like {_ps_quote(config_path_pattern)}) "
            "{ return $true }; "
            "return [IO.File]::Exists($LiteralPath) }"
        ),
        (
            "function Get-Item { param($LiteralPath,[switch]$Force,$ErrorAction) "
            "if (-not [IO.File]::Exists($LiteralPath)) { "
            "if ($LiteralPath -like '*python.exe' -or "
            "$LiteralPath -like '*storage_host_service_entrypoint.py') { "
            "return [PSCustomObject]@{PSIsContainer=$false;"
            "Attributes=[IO.FileAttributes]::Normal} }; "
            "throw 'mock file missing' }; "
            "return [PSCustomObject]@{PSIsContainer=$false;"
            "Attributes=[IO.FileAttributes]::Normal} }"
        ),
        (
            "function Get-FileHash { param($LiteralPath,$Algorithm,$ErrorAction) "
            "$sha=[Security.Cryptography.SHA256]::Create(); "
            "try { $bytes=[IO.File]::ReadAllBytes($LiteralPath); "
            "$hash=[BitConverter]::ToString($sha.ComputeHash($bytes))"
            ".Replace('-', '').ToLowerInvariant(); "
            "return [PSCustomObject]@{Hash=$hash} } "
            "finally { $sha.Dispose() } }"
        ),
        (
            "$global:MockService = [PSCustomObject]@{Status="
            "[System.ServiceProcess.ServiceControllerStatus]::"
            + state
            + "}"
        ),
        (
            "Add-Member -InputObject $global:MockService "
            "-MemberType ScriptMethod -Name WaitForStatus -Value { "
            "param($Expected,$Timeout); "
            "$global:MockCalls.Add('WaitForStatus'); "
            + (f"throw {_ps_quote(wait_error)}; " if wait_error else "")
            + "$this.Status=$Expected }"
        ),
        (
            "$global:MockDetails = [PSCustomObject]@{StartName="
            + _ps_quote(account)
            + ";PathName="
            + _ps_quote(image_path)
            + ";State="
            + _ps_quote(state)
            + ";ProcessId=1234}"
        ),
        ". " + _ps_quote(str(MODULE)),
    ]
    return "\n".join(lines)


def _invoke(
    script: Path,
    harness: str,
    tmp_path: Path,
    extra: str = "",
) -> subprocess.CompletedProcess[str]:
    """Run an isolated .ps1 wrapper, not a concatenated PowerShell -Command."""
    executable = _powershell()
    if executable is None:
        pytest.skip("PowerShell is not installed on this test host")

    tmp_path.mkdir(parents=True, exist_ok=True)
    wrapper = tmp_path / "mock_scm_invocation.ps1"
    invocation = (
        "$ErrorActionPreference = 'Stop'\n"
        + harness
        + "\ntry {\n"
        + "& "
        + _ps_quote(str(script))
        + " -RepositoryRoot "
        + _ps_quote(str(REPOSITORY))
        + (" " + extra if extra else "")
        + "\nWrite-Output ('MOCK_CALLS=' + ($global:MockCalls -join ','))\n"
        + "} catch {\n"
        + "Write-Output ('MOCK_CALLS=' + ($global:MockCalls -join ','))\n"
        + "[Console]::Error.WriteLine($_.Exception.Message)\n"
        + "exit 23\n"
        + "}\n"
    )
    wrapper.write_text(invocation, encoding="utf-8-sig")

    return subprocess.run(
        [
            executable,
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(wrapper),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=20,
    )


def _payload(result: subprocess.CompletedProcess[str]) -> dict[str, object]:
    assert result.returncode == 0, result.stderr
    payload_lines = [
        line
        for line in result.stdout.splitlines()
        if line.strip() and not line.startswith("MOCK_CALLS=")
    ]
    assert payload_lines, result.stdout
    return json.loads("\n".join(payload_lines))


def _calls(result: subprocess.CompletedProcess[str]) -> list[str]:
    line = next(
        (
            value
            for value in result.stdout.splitlines()
            if value.startswith("MOCK_CALLS=")
        ),
        "",
    )
    value = line.removeprefix("MOCK_CALLS=")
    return value.split(",") if value else []


def test_python_source_parses() -> None:
    source = Path(__file__).read_text(encoding="utf-8")
    ast.parse(source, filename=str(__file__))


def test_start_success_and_already_running_are_mocked(tmp_path: Path) -> None:
    started = _invoke(
        START, _harness(tmp_path / "started"), tmp_path / "start-success"
    )
    assert _payload(started)["decision"] == "STARTED_READY"
    assert "Start-Service" in _calls(started)

    already = _invoke(
        START,
        _harness(tmp_path / "already", state="Running"),
        tmp_path / "start-already",
    )
    assert _payload(already)["decision"] == "ALREADY_RUNNING"
    assert "Start-Service" not in _calls(already)


def test_start_rejects_wrong_account_and_invalid_activation(
    tmp_path: Path,
) -> None:
    wrong_account = _invoke(
        START,
        _harness(tmp_path / "wrong-account", account="LocalSystem"),
        tmp_path / "start-wrong-account",
    )
    assert wrong_account.returncode == 23
    assert "LocalService" in wrong_account.stderr
    assert "Start-Service" not in _calls(wrong_account)

    bad_activation = _activation()
    bad_activation["source_identity"] = ""
    invalid = _invoke(
        START,
        _harness(
            tmp_path / "bad-activation",
            activation=bad_activation,
        ),
        tmp_path / "start-bad-activation",
    )
    assert invalid.returncode == 23
    assert "Activation" in invalid.stderr
    assert "Start-Service" not in _calls(invalid)


def test_start_and_wait_failures_propagate_from_mocks(tmp_path: Path) -> None:
    start_failure = _invoke(
        START,
        _harness(tmp_path / "start-failure", start_error="mock start denied"),
        tmp_path / "start-error",
    )
    assert start_failure.returncode == 23
    assert "mock start denied" in start_failure.stderr
    assert "Start-Service" in _calls(start_failure)

    wait_failure = _invoke(
        START,
        _harness(tmp_path / "wait-failure", wait_error="mock wait timeout"),
        tmp_path / "wait-error",
    )
    assert wait_failure.returncode == 23
    assert "mock wait timeout" in wait_failure.stderr
    assert "WaitForStatus" in _calls(wait_failure)


def test_status_ready_missing_and_invalid_are_mocked(tmp_path: Path) -> None:
    ready = _invoke(
        STATUS,
        _harness(tmp_path / "status-ready", state="Running"),
        tmp_path / "status-ready-run",
    )
    assert _payload(ready)["reported_state"] == "READY"

    absent = _invoke(
        STATUS,
        _harness(tmp_path / "status-absent", missing=True),
        tmp_path / "status-absent-run",
    )
    assert _payload(absent)["reported_state"] == "NOT_INSTALLED"

    invalid = _invoke(
        STATUS,
        _harness(tmp_path / "status-invalid", account="LocalSystem"),
        tmp_path / "status-invalid-run",
    )
    assert _payload(invalid)["reported_state"] == "ACTIVATION_INVALID"


def test_status_cim_failure_never_reports_ready(tmp_path: Path) -> None:
    failed = _invoke(
        STATUS,
        _harness(tmp_path / "status-cim", cim_error="mock CIM unavailable"),
        tmp_path / "status-cim-run",
    )
    assert failed.returncode == 0, failed.stderr
    assert _payload(failed)["reported_state"] != "READY"


def test_stop_describe_only_and_stop_failure_are_mocked(
    tmp_path: Path,
) -> None:
    described = _invoke(
        STOP,
        _harness(tmp_path / "stop-describe"),
        tmp_path / "stop-describe-run",
        "-DescribeOnly",
    )
    assert _payload(described)["decision"] == "DESCRIBE_ONLY"
    assert "Stop-Service" not in _calls(described)

    failed = _invoke(
        STOP,
        _harness(
            tmp_path / "stop-failure",
            state="Running",
            stop_error="mock stop denied",
        ),
        tmp_path / "stop-failure-run",
    )
    assert failed.returncode == 23
    assert "mock stop denied" in failed.stderr
    assert "Stop-Service" in _calls(failed)


def test_stop_rejects_wrong_image_path_before_mock_stop(
    tmp_path: Path,
) -> None:
    invalid_image_path = (
        '"C:\\Other\\python.exe" "D:\\Other\\entry.py" '
        '--activation-file "D:\\bad.json" '
        "--activation-sha256 "
        + "a" * 64
        + ' --repository-root "D:\\Wrong"'
    )
    result = _invoke(
        STOP,
        _harness(
            tmp_path / "stop-wrong-image",
            image_override=invalid_image_path,
        ),
        tmp_path / "stop-wrong-image-run",
        "-DescribeOnly",
    )
    assert result.returncode == 23
    assert "Stop-Service" not in _calls(result)


def test_scripts_and_contract_module_parse_without_execution() -> None:
    executable = _powershell()
    if executable is None:
        pytest.skip("PowerShell is not installed on this test host")

    for script in (START, STATUS, STOP, MODULE):
        command = (
            "$tokens=$null;$errors=$null;"
            "[System.Management.Automation.Language.Parser]::ParseFile("
            + _ps_quote(str(script))
            + ",[ref]$tokens,[ref]$errors)|Out-Null;"
            "if($errors.Count){exit 17}"
        )
        result = subprocess.run(
            [
                executable,
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                command,
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )
        assert result.returncode == 0, result.stderr
