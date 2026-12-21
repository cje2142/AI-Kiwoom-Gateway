"""Isolated tests for the read-only SCM/Activation deployment-binding inspector."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "10_Ops/scripts/inspect_storage_host_deployment_binding.ps1"
CANDIDATE = r"C:\candidate\repo"
ENTRYPOINT = CANDIDATE + r"\04_Core\src\ai_kiwoom_gateway\runtime\storage_host_service_entrypoint.py"
HEAD = "a" * 40
BRANCH = "feat/g1-scm-storage-host-20261208"
PYTHON = r"C:\Python313\python.exe"


def powershell() -> str:
    exe = shutil.which("powershell") or shutil.which("pwsh")
    if not exe:
        pytest.skip("PowerShell is unavailable")
    return exe


def _ps_quote(value: str | Path) -> str:
    """Return a single-quoted PowerShell string literal."""
    return "'" + str(value).replace("'", "''") + "'"


def _parse_powershell(path: Path, executable: str) -> None:
    """Parse one generated PowerShell file without executing it."""
    command = (
        "$tokens=$null; $errors=$null; "
        "[System.Management.Automation.Language.Parser]::ParseFile("
        + _ps_quote(path)
        + ",[ref]$tokens,[ref]$errors) | Out-Null; "
        "if ($errors.Count -gt 0) { "
        "$errors | Format-List | Out-String | Write-Output; exit 1 }"
    )
    result = subprocess.run(
        [executable, "-NoProfile", "-NonInteractive", "-Command", command],
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        raise AssertionError(
            f"PowerShell syntax error in {path.name}:\n"
            f"{result.stdout}\n{result.stderr}"
        )


def case(
    tmp_path: Path,
    *,
    scm_entry: str = ENTRYPOINT,
    scm_root: str = CANDIDATE,
    activation_root: str = CANDIDATE,
    activation_path_override: str | None = None,
    pin_match: bool = True,
    entry_hash_match: bool = True,
    service_count: int = 1,
    git_accept: bool = True,
    activation_mode: str = "valid",
    argument_mode: str = "normal",
    entry_mode: str = "normal",
    python_exists: bool = True,
) -> subprocess.CompletedProcess[str]:
    """Run an instrumented Inspector copy with child-process-only fakes.

    The checked-in Inspector is never edited. The temporary copy uses a canned
    Git-only result and a synthetic EntryPoint file. CIM and Test-Path fakes
    exist only inside the child PowerShell process; no host SCM query or
    production Activation path can be reached by this harness.
    """
    activation_file = tmp_path / "activation.json"
    entry_file = tmp_path / "entrypoint.py"
    fake_git_file = tmp_path / "fake-git-inspector.ps1"

    entry_file.write_bytes(b"isolated candidate entrypoint")
    entry_hash = hashlib.sha256(entry_file.read_bytes()).hexdigest()
    activation_obj = {
        "repository_root": activation_root,
        "entrypoint_sha256": entry_hash if entry_hash_match else "0" * 64,
    }
    activation_bytes = json.dumps(
        activation_obj, separators=(",", ":")
    ).encode("utf-8")
    activation_file.write_bytes(activation_bytes)
    if activation_mode == "missing":
        activation_file.unlink()
    elif activation_mode == "malformed":
        activation_file.write_text("{bad", encoding="utf-8")
    elif activation_mode == "missing_fields":
        activation_file.write_text('{"repository_root":"x"}', encoding="utf-8")

    activation_pin = (
        hashlib.sha256(activation_bytes).hexdigest()
        if pin_match
        else "f" * 64
    )
    activation_arg = activation_path_override or str(activation_file)

    if entry_mode == "missing":
        entries: list[str] = []
    elif entry_mode == "duplicate":
        entries = [f'"{scm_entry}"', f'"{scm_entry}"']
    else:
        entries = [f'"{scm_entry}"']

    args = [
        f'--activation-file "{activation_arg}"',
        f'--activation-sha256 "{activation_pin}"',
        f'--repository-root "{scm_root}"',
    ]
    if argument_mode == "missing":
        args = args[:-1]
    elif argument_mode == "duplicate":
        args.append(f'--repository-root "{scm_root}"')
    elif argument_mode == "empty":
        args[-1] = '--repository-root ""'
    elif argument_mode == "duplicate_activation":
        args.append(f'--activation-file "{activation_arg}"')
    image_path = f'"{PYTHON}" ' + " ".join(entries + args)

    # Instrument a temporary copy only. Each production anchor must be unique.
    source = SCRIPT.read_text(encoding="utf-8")
    git_start = "$gitOut=@(& powershell.exe"
    git_end = "$gitExit=$LASTEXITCODE"

    git_json = (
        '{"decision":"ACCEPTED","head_match":true,"clean":true,"git_checks_passed":true}'
        if git_accept
        else '{"decision":"REJECTED","head_match":false,"clean":false,"git_checks_passed":false}'
    )
    source_lines = source.splitlines()
    git_call_indexes = [
        index for index, line in enumerate(source_lines) if git_start in line
    ]
    git_exit_indexes = [
        index for index, line in enumerate(source_lines) if line.strip() == git_end
    ]
    if len(git_call_indexes) != 1 or len(git_exit_indexes) != 1:
        raise AssertionError("Inspector Git invocation boundary is missing or ambiguous.")
    git_call_index = git_call_indexes[0]
    git_exit_index = git_exit_indexes[0]
    if git_exit_index != git_call_index + 1:
        raise AssertionError("Inspector Git call and exit-code read are no longer adjacent.")
    call_indent = source_lines[git_call_index][:len(source_lines[git_call_index]) - len(source_lines[git_call_index].lstrip())]
    exit_indent = source_lines[git_exit_index][:len(source_lines[git_exit_index]) - len(source_lines[git_exit_index].lstrip())]
    source_lines[git_call_index] = call_indent + f"$gitOut=@('{git_json}')"
    source_lines[git_exit_index] = exit_indent + "$gitExit=0"
    source = "\n".join(source_lines) + "\n"

    entry_hash_anchor = "$entryBytes=[IO.File]::ReadAllBytes($entrypoint)"
    if source.count(entry_hash_anchor) != 1:
        raise AssertionError("Inspector EntryPoint hash-read anchor is missing or ambiguous.")
    entry_hash_replacement = (
        "$entryBytes=[IO.File]::ReadAllBytes("
        + _ps_quote(entry_file)
        + ")"
    )
    source = source.replace(entry_hash_anchor, entry_hash_replacement, 1)

    isolated_script = tmp_path / "inspector-isolated.ps1"
    isolated_script.write_text(source, encoding="utf-8")
    fake_git_file.write_text("# synthetic placeholder; never executed\n", encoding="utf-8")

    # All fakes live in a child PowerShell process. The Test-Path override
    # rejects every path except the explicitly enumerated synthetic fixtures.
    python_exists_literal = "$true" if python_exists else "$false"
    activation_exists_literal = "$true" if activation_mode != "missing" else "$false"
    harness = f"""$ErrorActionPreference = 'Stop'

function Get-CimInstance {{
    [CmdletBinding()]
    param([string]$ClassName, [string]$Filter)
    if ($ClassName -cne 'Win32_Service') {{ throw 'UNEXPECTED_CIM_CLASS' }}
    if ($Filter -cne "Name='AIKiwoomStorageHost'") {{ throw 'UNEXPECTED_CIM_FILTER' }}
    if ({service_count} -eq 0) {{ return @() }}
    if ({service_count} -eq 2) {{
        return @(
            [pscustomobject]@{{ PathName = {_ps_quote(image_path)} }},
            [pscustomobject]@{{ PathName = {_ps_quote(image_path)} }}
        )
    }}
    return [pscustomobject]@{{ PathName = {_ps_quote(image_path)} }}
}}

function Test-Path {{
    [CmdletBinding()]
    param([string]$LiteralPath, [string]$PathType)
    if ($LiteralPath -ceq {_ps_quote(fake_git_file)}) {{ return $true }}
    if ($LiteralPath -ceq {_ps_quote(PYTHON)}) {{ return {python_exists_literal} }}
    if ($LiteralPath -ceq {_ps_quote(activation_file)}) {{
        return {activation_exists_literal}
    }}
    throw 'UNEXPECTED_PATH_CHECK'
}}

& {_ps_quote(isolated_script)} -RepositoryRoot {_ps_quote(CANDIDATE)} -ExpectedHead {_ps_quote(HEAD)} -ExpectedBranch {_ps_quote(BRANCH)} -GitInspectorPath {_ps_quote(fake_git_file)} -ServiceName 'AIKiwoomStorageHost' -ActivationPath {_ps_quote(activation_file)}
"""
    harness_path = tmp_path / "deployment-binding-test.ps1"
    harness_path.write_text(harness, encoding="utf-8")

    ps_exe = powershell()
    # Syntax-check the copied Inspector and wrapper before executing either.
    _parse_powershell(isolated_script, ps_exe)
    _parse_powershell(harness_path, ps_exe)

    return subprocess.run(
        [
            ps_exe,
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(harness_path),
        ],
        text=True,
        capture_output=True,
        check=False,
    )

def output(result: subprocess.CompletedProcess[str]) -> dict:
    lines = [line for line in result.stdout.splitlines() if line.strip().startswith("{")]
    assert lines, result.stdout + result.stderr
    return json.loads(lines[-1])


def expect(result: subprocess.CompletedProcess[str], decision: str) -> dict:
    payload = output(result)
    assert payload["decision"] == decision, result.stdout + result.stderr
    encoded = json.dumps(payload).lower()
    for forbidden in ("repository_root", "activation_sha256", "sourceidentity", "installation_id"):
        assert forbidden not in encoded
    return payload


def test_exact_all_bindings_accept(tmp_path: Path) -> None:
    assert expect(case(tmp_path), "ACCEPTED")["binding_match"] is True


def test_scm_entrypoint_mismatch_reject(tmp_path: Path) -> None:
    expect(case(tmp_path, scm_entry=r"C:\old\storage_host_service_entrypoint.py"), "REJECTED")


def test_scm_repository_root_mismatch_reject(tmp_path: Path) -> None:
    expect(case(tmp_path, scm_root=r"C:\old\repo"), "REJECTED")


def test_activation_root_mismatch_reject(tmp_path: Path) -> None:
    expect(case(tmp_path, activation_root=r"C:\old\repo"), "REJECTED")


def test_activation_path_mismatch_reject(tmp_path: Path) -> None:
    expect(case(tmp_path, activation_path_override=r"C:\old\activation.json"), "REJECTED")


def test_activation_file_pin_mismatch_reject(tmp_path: Path) -> None:
    expect(case(tmp_path, pin_match=False), "REJECTED")


def test_entrypoint_digest_mismatch_reject(tmp_path: Path) -> None:
    expect(case(tmp_path, entry_hash_match=False), "REJECTED")


@pytest.mark.parametrize("mode", ["missing", "malformed", "missing_fields"])
def test_activation_missing_or_invalid_reject(tmp_path: Path, mode: str) -> None:
    expect(case(tmp_path, activation_mode=mode), "REJECTED")


@pytest.mark.parametrize("mode", ["missing", "duplicate"])
def test_scm_entrypoint_missing_or_duplicate_reject(tmp_path: Path, mode: str) -> None:
    expect(case(tmp_path, entry_mode=mode), "REJECTED")


@pytest.mark.parametrize("mode", ["missing", "duplicate", "empty", "duplicate_activation"])
def test_scm_required_arguments_invalid_reject(tmp_path: Path, mode: str) -> None:
    expect(case(tmp_path, argument_mode=mode), "REJECTED")


def test_scm_service_missing_or_ambiguous_reject(tmp_path: Path) -> None:
    expect(case(tmp_path, service_count=0), "REJECTED")
    expect(case(tmp_path, service_count=2), "REJECTED")


def test_git_candidate_rejected_fail_closed(tmp_path: Path) -> None:
    expect(case(tmp_path, git_accept=False), "REJECTED")


def test_python_executable_missing_reject(tmp_path: Path) -> None:
    expect(case(tmp_path, python_exists=False), "REJECTED")
