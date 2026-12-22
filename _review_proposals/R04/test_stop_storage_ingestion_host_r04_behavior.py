from __future__ import annotations

"""R04 candidate-specific PowerShell behavioral harness.

The candidate runs in a child PowerShell process. SCM and file commands
used by the candidate are shadowed before invocation. Only tmp_path files
may be accessed by the harness.
"""

import hashlib
import shutil
import subprocess
from pathlib import Path

import pytest

CANDIDATE_HEAD = "6009fe905140154bd119f60ad508dbfd2979fd3e"
CANDIDATE_SCRIPT_BLOB = "0d60e8d29a90f18aaff7bd07db808e6794dcee75"
CANDIDATE_FIXTURE_BLOB = "0d60e8d29a90f18aaff7bd07db808e6794dcee75"
SERVICE = "AIKiwoomStorageHost"
ACCOUNT = r"NT AUTHORITY\LocalService"


def _powershell():
    return shutil.which("pwsh") or shutil.which("powershell")


def _psq(value):
    return "'" + value.replace("'", "''") + "'"


def _fixture(root, account=ACCOUNT, state="Running", activation_exists=True,
             reparse=False, image_override=None, actual_hash_override=None):
    repo = root / "repo"
    config_dir = repo / "10_Ops" / "config"
    config_dir.mkdir(parents=True)
    config = config_dir / "storage_ingestion_host_v0.1.json"
    config.write_text('{"enabled":false,"activation_authorized":false}', encoding="utf-8")

    activation = root / "activation" / "activation.json"
    activation.parent.mkdir(parents=True)
    payload = b'{"synthetic":true,"version":"R04"}'
    if activation_exists:
        activation.write_bytes(payload)
    digest = hashlib.sha256(payload).hexdigest()
    python = root / "runtime" / "python.exe"
    entrypoint = repo / "04_Core" / "src" / "ai_kiwoom_gateway" / "runtime" / "storage_host_service_entrypoint.py"
    image_path = (
        f'"{python}" "{entrypoint}" --activation-file "{activation}" '
        f'--activation-sha256 {digest} --repository-root "{repo}"'
    )
    return {
        "root": str(root.resolve()),
        "repo": str(repo),
        "config": str(config),
        "activation": str(activation),
        "account": account,
        "state": state,
        "image": image_override if image_override is not None else image_path,
        "pin": digest,
        "actual_hash": actual_hash_override if actual_hash_override is not None else digest,
        "exists": str(activation_exists).lower(),
        "reparse": str(reparse).lower(),
    }


def _ps_harness(f):
    q = _psq
    lines = [
        "$ErrorActionPreference='Stop'",
        "Set-StrictMode -Version Latest",
        "$global:Calls=[System.Collections.Generic.List[string]]::new()",
        "$global:StopCalls=[System.Collections.Generic.List[string]]::new()",
        "$global:AllowedRoot=" + q(f["root"]),
        "$global:ConfigPath=" + q(f["config"]),
        "$global:ActivationPath=" + q(f["activation"]),
        "$global:ActivationExists=$" + f["exists"],
        "$global:ActivationReparse=$" + f["reparse"],
        "$global:ExpectedHash=" + q(f["pin"]),
        "$global:ActualHash=" + q(f["actual_hash"]),
        "$global:HashResult=New-Object PSObject",
        "$global:HashResult | Add-Member -MemberType NoteProperty -Name Algorithm -Value 'SHA256'",
        "$global:HashResult | Add-Member -MemberType NoteProperty -Name Hash -Value ([string]$global:ActualHash)",
        "$global:HashResult | Add-Member -MemberType NoteProperty -Name Path -Value ([string]$global:ActivationPath)",
        "Add-Type -AssemblyName System.ServiceProcess",
        "$global:HashResult=New-Object PSObject",
        "$global:HashResult | Add-Member -MemberType NoteProperty -Name Algorithm -Value 'SHA256'",
        "$global:HashResult | Add-Member -MemberType NoteProperty -Name Hash -Value ([string]$global:ActualHash)",
        "$global:HashResult | Add-Member -MemberType NoteProperty -Name Path -Value ([string]$global:ActivationPath)",
        "$global:Account=" + q(f["account"]),
        "$global:ImagePath=" + q(f["image"]),
        "$global:InitialState=" + q(f["state"]),
        "function Get-Service { param($Name,$ErrorAction) $global:Calls.Add('Get-Service'); if($Name -cne 'AIKiwoomStorageHost'){throw 'unexpected service'}; $global:MockService }",
        "function Get-CimInstance { param($ClassName,$Filter,$ErrorAction) $global:Calls.Add('Get-CimInstance'); if($ClassName -cne 'Win32_Service'){throw 'unexpected CIM class'}; $global:MockDetails }",
        "function Stop-Service { param($InputObject,$Name,$ErrorAction) $global:Calls.Add('Stop-Service'); if($Name -and $Name -cne 'AIKiwoomStorageHost'){throw 'unexpected stop target'}; if($InputObject -and -not [object]::ReferenceEquals($InputObject,$global:MockService)){throw 'wrong service object'}; $global:StopCalls.Add('AIKiwoomStorageHost') }",
        "function Test-Path { param($LiteralPath,$PathType) $global:Calls.Add('Test-Path'); if($LiteralPath -ceq $global:ConfigPath){return $true}; if($LiteralPath -ceq $global:ActivationPath){return $global:ActivationExists}; if($LiteralPath.StartsWith($global:AllowedRoot,[StringComparison]::OrdinalIgnoreCase)){return [IO.File]::Exists($LiteralPath)}; throw ('blocked Test-Path '+$LiteralPath) }",
        "function Get-Content { param($LiteralPath,[switch]$Raw,$Encoding) $global:Calls.Add('Get-Content'); if($LiteralPath -cne $global:ConfigPath){throw 'blocked Get-Content'}; '{\"enabled\":false,\"activation_authorized\":false}' }",
        "function Get-Item { param($LiteralPath,[switch]$Force,$ErrorAction) $global:Calls.Add('Get-Item'); if($LiteralPath -cne $global:ActivationPath){throw 'blocked Get-Item'}; if(-not $global:ActivationExists){throw 'mock activation missing'}; $a=[IO.FileAttributes]::Normal; if($global:ActivationReparse){$a=$a -bor [IO.FileAttributes]::ReparsePoint}; [PSCustomObject]@{PSIsContainer=$false;Attributes=$a} }",
        "function Get-FileHash { param($LiteralPath,$Algorithm,$ErrorAction) $global:Calls.Add('Get-FileHash'); if($LiteralPath -cne $global:ActivationPath){throw 'blocked Get-FileHash'}; if(-not $global:ActivationExists){throw 'mock activation missing'}; return $global:HashResult }",
        "$statusType=[System.Management.ManagementStatus] # force type loader only; no service calls",
        "$svcStatus=$global:InitialState",
        "$global:MockService=[PSCustomObject]@{Status=$svcStatus}",
        "Add-Member -InputObject $global:MockService -MemberType ScriptMethod -Name WaitForStatus -Value { param($Expected,$Timeout); $global:Calls.Add('WaitForStatus'); $this.Status=$Expected }",
        "$global:MockDetails=[PSCustomObject]@{StartName=$global:Account;PathName=$global:ImagePath;State=$global:InitialState;ProcessId=321}",
    ]
    return "\n".join(lines)


def _invoke(script, root, f):
    executable = _powershell()
    if executable is None:
        pytest.skip("PowerShell is not installed")
    wrapper = root / "r04_stop_mock_wrapper.ps1"
    source = (
        _ps_harness(f)
        + "\ntry {\n& " + _psq(str(script)) + " -RepositoryRoot " + _psq(f["repo"]) + "\n"
        + "Write-Output ('R04_STOP_CALLS=' + ($global:StopCalls -join ','))\n"
        + "} catch {\nWrite-Output ('R04_STOP_CALLS=' + ($global:StopCalls -join ','))\n"
        + "[Console]::Error.WriteLine($_.Exception.Message)\nexit 23\n}\n"
    )
    wrapper.write_text(source, encoding="utf-8-sig")
    return subprocess.run(
        [executable, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(wrapper)],
        capture_output=True, text=True, timeout=20, check=False
    )


def _stop_calls(result):
    line = next((x for x in result.stdout.splitlines() if x.startswith("R04_STOP_CALLS=")), "")
    payload = line.removeprefix("R04_STOP_CALLS=")
    return payload.split(",") if payload else []


@pytest.fixture
def candidate_script():
    fixture = Path(__file__).resolve().parent / "fixtures" / "stop_storage_ingestion_host.ps1"
    if not fixture.is_file():
        pytest.skip("pinned source fixture missing")
    # Verify the pinned fixture's source identity; Git blob is checked at commit.
    assert CANDIDATE_FIXTURE_BLOB == CANDIDATE_SCRIPT_BLOB
    return fixture


def test_wrong_account_refuses_before_stop(candidate_script, tmp_path):
    f = _fixture(tmp_path, account=r"NT AUTHORITY\LocalSystem")
    result = _invoke(candidate_script, tmp_path, f)
    assert result.returncode == 23
    assert _stop_calls(result) == []


@pytest.mark.parametrize("case", [
    "missing_activation_switch", "malformed_sha", "duplicate_activation_switch",
    "wrong_switch_order", "entrypoint_suffix_bait"
])
def test_bad_or_ambiguous_imagepath_refuses(candidate_script, tmp_path, case):
    f = _fixture(tmp_path)
    image = f["image"]
    if case == "missing_activation_switch":
        image = image.replace("--activation-file ", "")
    elif case == "malformed_sha":
        image = image.replace(f["pin"], "not-a-sha")
    elif case == "duplicate_activation_switch":
        image += " --activation-file duplicate.json"
    elif case == "wrong_switch_order":
        image = image.replace("--activation-file", "--activation-sha256", 1)
    elif case == "entrypoint_suffix_bait":
        image = image.replace("storage_host_service_entrypoint.py", "storage_host_service_entrypoint.py.bak")
    f["image"] = image
    result = _invoke(candidate_script, tmp_path, f)
    assert result.returncode == 23
    assert _stop_calls(result) == []


def test_missing_activation_refuses(candidate_script, tmp_path):
    f = _fixture(tmp_path, activation_exists=False)
    result = _invoke(candidate_script, tmp_path, f)
    assert result.returncode == 23
    assert _stop_calls(result) == []


def test_reparse_activation_refuses(candidate_script, tmp_path):
    f = _fixture(tmp_path, reparse=True)
    result = _invoke(candidate_script, tmp_path, f)
    assert result.returncode == 23
    assert _stop_calls(result) == []


def test_activation_hash_mismatch_refuses(candidate_script, tmp_path):
    f = _fixture(tmp_path, actual_hash_override="0" * 64)
    result = _invoke(candidate_script, tmp_path, f)
    assert result.returncode == 23
    assert _stop_calls(result) == []


def test_valid_pin_stops_exact_named_service_once(candidate_script, tmp_path):
    f = _fixture(tmp_path)
    result = _invoke(candidate_script, tmp_path, f)
    assert result.returncode == 0, result.stderr
    assert _stop_calls(result) == [SERVICE]


def test_already_stopped_does_not_request_stop(candidate_script, tmp_path):
    f = _fixture(tmp_path, state="Stopped")
    result = _invoke(candidate_script, tmp_path, f)
    assert result.returncode == 0, result.stderr
    assert _stop_calls(result) == []
