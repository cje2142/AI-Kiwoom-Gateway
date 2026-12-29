import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
LAUNCHER = ROOT / "10_Ops" / "scripts" / "start_futures_adapter_only.ps1"


def _source():
    assert LAUNCHER.is_file(), f"Missing launcher: {LAUNCHER}"
    return LAUNCHER.read_text(encoding="utf-8-sig")


def _powershell():
    exe = shutil.which("powershell.exe") or shutil.which("powershell")
    if not exe:
        pytest.skip("Windows PowerShell is unavailable")
    return exe


def _run_ps(tmp_path, expression, replacement=None):
    body = r'''
$ErrorActionPreference = "Stop"
try {
    . '__LAUNCHER__'
''' + expression + r'''
} catch {
    $detail = ($_ | Out-String).Trim()
    Write-Output ("@@RESULT@@" + "FAIL:" + $detail)
    exit 0
}
'''
    substitutions = {"__LAUNCHER__": LAUNCHER, **(replacement or {})}
    for token, value in substitutions.items():
        body = body.replace(token, str(value).replace("'", "''"))
    script = tmp_path / "handoff-test.ps1"
    script.write_text(body, encoding="utf-8-sig")
    result = subprocess.run(
        [_powershell(), "-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(script)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=False,
    )
    markers = [line[len("@@RESULT@@"):] for line in result.stdout.splitlines() if line.startswith("@@RESULT@@")]
    assert len(markers) == 1, (
        f"PowerShell result marker missing; exit={result.returncode}"
        f"\\nstdout={result.stdout}\\nstderr={result.stderr}"
    )
    assert result.returncode == 0, f"PowerShell exit={result.returncode}\\n{result.stderr}"
    return markers[0], result


def test_legacy_record_is_archived_byte_identically_and_never_modified(tmp_path):
    legacy = tmp_path / "legacy" / "adapter.json"
    archive_root = tmp_path / "archive"
    archive_root.mkdir()
    legacy.parent.mkdir()
    original = b'{"role":"adapter","pid":987654,"started_at_utc":"2026-12-17T06:14:41Z"}\r\n'
    legacy.write_bytes(original)
    marker, _ = _run_ps(tmp_path, r'''
$legacy = Get-LegacyAdapterPidRecord '__LEGACY__'
$archive = Save-LegacyAdapterArchive $legacy '__ARCHIVE__'
$after = [IO.File]::ReadAllBytes('__LEGACY__')
if([Convert]::ToBase64String($after) -cne [Convert]::ToBase64String($legacy.Bytes)){throw "Legacy bytes changed"}
$copy = [IO.File]::ReadAllBytes($archive)
if([Convert]::ToBase64String($copy) -cne [Convert]::ToBase64String($after)){throw "Archive bytes differ"}
Write-Output "@@RESULT@@PASS"
''', {"__LEGACY__": legacy, "__ARCHIVE__": archive_root})
    assert marker == "PASS"


def test_archive_collision_is_rejected_without_overwrite(tmp_path):
    legacy = tmp_path / "legacy" / "adapter.json"
    archive_root = tmp_path / "archive"
    archive_root.mkdir()
    legacy.parent.mkdir()
    legacy.write_text('{"role":"adapter","pid":12,"started_at_utc":"2026-12-17T06:14:41Z"}', encoding="utf-8")
    marker, _ = _run_ps(tmp_path, r'''
$legacy = Get-LegacyAdapterPidRecord '__LEGACY__'
$archive = Save-LegacyAdapterArchive $legacy '__ARCHIVE__'
$before = [IO.File]::ReadAllBytes($archive)
$collision = $false
try { Save-LegacyAdapterArchive $legacy '__ARCHIVE__' | Out-Null } catch { $collision = $true }
if(-not $collision){throw "archive collision was accepted"}
$after = [IO.File]::ReadAllBytes($archive)
if([Convert]::ToBase64String($before) -cne [Convert]::ToBase64String($after)){throw "existing archive changed"}
Write-Output "@@RESULT@@PASS"
''', {"__LEGACY__": legacy, "__ARCHIVE__": archive_root})
    assert marker == "PASS"


def test_versioned_owner_record_is_exclusive_and_versioned(tmp_path):
    owner = tmp_path / "state" / "adapter" / "owner.v1.json"
    marker, _ = _run_ps(tmp_path, r'''
Write-VersionedAdapterOwnerRecord '__OWNER__' 4321 'C:\Adapter.exe' '2026-12-20T00:00:00.0000000Z' '00000000-0000-0000-0000-000000000002'
$record = Get-VersionedAdapterOwnerRecord '__OWNER__'
if($record.schema_version -cne "1.0" -or $record.record_type -cne "VERSIONED_RUNTIME_OWNER"){throw "Versioned owner schema mismatch"}
Write-Output "@@RESULT@@PASS"
''', {"__OWNER__": owner})
    assert marker == "PASS"
    data = json.loads(owner.read_text(encoding="utf-8"))
    assert data["role"] == "adapter"
    assert data["record_type"] == "VERSIONED_RUNTIME_OWNER"


def test_existing_versioned_owner_record_rejects_overwrite(tmp_path):
    owner = tmp_path / "state" / "adapter" / "owner.v1.json"
    owner.parent.mkdir(parents=True)
    owner.write_text('{"schema_version":"1.0","record_type":"VERSIONED_RUNTIME_OWNER","role":"adapter"}', encoding="utf-8")
    marker, _ = _run_ps(tmp_path, r'''
Write-VersionedAdapterOwnerRecord '__OWNER__' 4321 'C:\Adapter.exe' '2026-12-20T00:00:00.0000000Z' '00000000-0000-0000-0000-000000000002'
Write-Output "@@RESULT@@PASS"
''', {"__OWNER__": owner})
    assert marker.startswith("FAIL:")


def test_explicit_state_and_archive_roots_are_required_and_outside_checkout(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    config = {"adapter_handoff": {"enabled": True, "state_root": "", "archive_root": str(tmp_path / "archive")}}
    marker, _ = _run_ps(tmp_path, r'''
Get-ValidatedHandoffPaths '__REPO__' (ConvertFrom-Json '__CONFIG__') | Out-Null
Write-Output "@@RESULT@@PASS"
''', {"__REPO__": repo, "__CONFIG__": json.dumps(config)})
    assert marker.startswith("FAIL:")
    config["adapter_handoff"]["state_root"] = str(repo / "state")
    marker, _ = _run_ps(tmp_path, r'''
Get-ValidatedHandoffPaths '__REPO__' (ConvertFrom-Json '__CONFIG__') | Out-Null
Write-Output "@@RESULT@@PASS"
''', {"__REPO__": repo, "__CONFIG__": json.dumps(config)})
    assert marker.startswith("FAIL:")


def test_operator_directory_write_access_is_required(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    state = tmp_path / "state"
    archive = tmp_path / "archive"
    state.mkdir()
    archive.mkdir()
    legacy_dir = repo / "runtime_data" / "ops" / "pids"
    legacy_dir.mkdir(parents=True)
    (legacy_dir / "adapter.json").write_text(
        '{"role":"adapter","pid":987654,"started_at_utc":"2026-12-17T06:14:41Z"}',
        encoding="utf-8",
    )
    cfg = {"adapter_handoff": {"enabled": True, "state_root": str(state), "archive_root": str(archive)}}
    marker, result = _run_ps(tmp_path, r'''
$ErrorActionPreference = "Stop"
$paths = Get-ValidatedHandoffPaths '__REPO__' (ConvertFrom-Json '__CONFIG__')
if(-not (Test-Path -LiteralPath $paths.CurrentOwnerFile -ErrorAction SilentlyContinue)){Write-Output "@@RESULT@@PASS"} else { throw "Owner record unexpectedly exists" }
''', {"__REPO__": repo, "__CONFIG__": json.dumps(cfg)})
    assert marker == "PASS", f"{marker}\\nstdout={result.stdout}\\nstderr={result.stderr}"


def test_process_creation_time_is_required_for_process_identity(tmp_path):
    marker, _ = _run_ps(tmp_path, r'''
function Get-CimInstance {
    param($ClassName, $Filter, $ErrorAction)
    return [pscustomobject]@{ ExecutablePath='C:\Adapter.exe'; CreationDate=$null }
}
Get-AdapterProcessInfo 1234 | Out-Null
Write-Output "@@RESULT@@PASS"
''')
    assert marker.startswith("FAIL:")


def test_legacy_pid_reuse_or_live_prior_process_is_rejected(tmp_path):
    marker, _ = _run_ps(tmp_path, r'''
$legacy = [pscustomobject]@{ Pid = 1234; StartedAtUtc = [datetimeoffset]::Parse("2026-12-17T06:14:41Z") }
function Get-CimInstance {
    param($ClassName, $Filter, $ErrorAction)
    return [pscustomobject]@{ Name='other.exe'; CreationDate=[datetime]'2026-12-20T00:00:00Z' }
}
Assert-LegacyProcessAbsent $legacy
Write-Output "@@RESULT@@PASS"
''')
    assert marker.startswith("FAIL:")


def test_config_disables_probe_and_keeps_handoff_fail_closed_by_default():
    config = json.loads((ROOT / "10_Ops" / "config" / "ops_config_v0.1.json").read_text(encoding="utf-8"))
    assert config["mode"] == "READ_ONLY"
    assert config["openapi_login"] == "MANUAL_INTERACTIVE"
    assert config["auto_start"] is False
    assert config["safety"]["execution_enabled"] is False
    assert config["safety"]["orders_authorized"] is False
    assert config["adapter"]["research_history_probe_enabled"] is False
    assert config["adapter_handoff"]["enabled"] is False
    assert config["adapter_handoff"]["state_root"] == ""
    assert config["adapter_handoff"]["archive_root"] == ""


def test_launcher_excludes_generic_process_management_and_out_of_scope_services():
    source = _source().lower()
    for forbidden in ("initialize-opsruntime", "remove-pidrecord", "stop-process", "taskkill",
                      "consumer", "storagehost", "market_capture", "research-history-probe",
                      "sqlite", "cursor", "activation"):
        assert forbidden not in source
    assert "get-validatedhandoffpaths" in source
    assert "save-legacyadapterarchive" in source
    assert "write-versionedadapterownerrecord" in source
    assert "filemode]::createnew" in source


def test_legacy_cim_query_error_fails_closed(tmp_path):
    marker, _ = _run_ps(tmp_path, r'''
function Get-CimInstance {
    param($ClassName, $Filter, $ErrorAction)
    throw "synthetic CIM unavailable"
}
$legacy = [pscustomobject]@{ Pid = 4321; StartedAtUtc = [datetimeoffset]::Parse("2026-12-17T06:14:41Z") }
Assert-LegacyProcessAbsent $legacy
Write-Output "@@RESULT@@PASS"
''')
    assert marker.startswith("FAIL:")


def test_any_existing_adapter_process_fails_closed(tmp_path):
    marker, _ = _run_ps(tmp_path, r'''
function Get-CimInstance {
    param($ClassName, $Filter, $ErrorAction)
    if($Filter -like "ProcessId*"){ return $null }
    return ,([pscustomobject]@{ Name='AI.Kiwoom.OpenApi.WindowsAdapter.exe'; ProcessId=9999 })
}
function Get-NetTCPConnection { param($LocalPort,$State,$ErrorAction); return @() }
$legacy = [pscustomobject]@{ Pid = 4321; StartedAtUtc = [datetimeoffset]::Parse("2026-12-17T06:14:41Z") }
Assert-LegacyProcessAbsent $legacy
Write-Output "@@RESULT@@PASS"
''')
    assert marker.startswith("FAIL:")


def test_listener_query_error_fails_closed(tmp_path):
    marker, _ = _run_ps(tmp_path, r'''
function Get-CimInstance {
    param($ClassName, $Filter, $ErrorAction)
    if($Filter -like "ProcessId*"){ return $null }
    return @()
}
function Get-NetTCPConnection { param($LocalPort,$State,$ErrorAction); throw "synthetic TCP query unavailable" }
$legacy = [pscustomobject]@{ Pid = 4321; StartedAtUtc = [datetimeoffset]::Parse("2026-12-17T06:14:41Z") }
Assert-LegacyProcessAbsent $legacy
Write-Output "@@RESULT@@PASS"
''')
    assert marker.startswith("FAIL:")


def test_adapter_listener_must_be_owned_by_exact_launched_pid(tmp_path):
    marker, _ = _run_ps(tmp_path, r'''
function Get-NetTCPConnection {
    param($State,$ErrorAction)
    return ,([pscustomobject]@{ LocalPort=18765; LocalAddress='127.0.0.1'; OwningProcess=4 })
}
Assert-AdapterListenerOwned 18765 4321
Write-Output "@@RESULT@@PASS"
''')
    assert marker.startswith("FAIL:")


def test_listener_owned_by_different_pid_is_rejected(tmp_path):
    marker, _ = _run_ps(tmp_path, r'''
function Get-NetTCPConnection {
    param($State,$ErrorAction)
    return ,([pscustomobject]@{ LocalPort=18765; LocalAddress='127.0.0.1'; OwningProcess=9999 })
}
Assert-AdapterListenerOwned 18765 4321
Write-Output "@@RESULT@@PASS"
''')
    assert marker.startswith("FAIL:")
