"""Isolated tests for the read-only SCM/Activation deployment-binding inspector."""
from __future__ import annotations

import hashlib
import json
import re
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


def case(tmp_path: Path, *, scm_entry: str = ENTRYPOINT,
         scm_root: str = CANDIDATE, activation_root: str = CANDIDATE,
         activation_path_override: str | None = None,
         pin_match: bool = True, entry_hash_match: bool = True,
         service_count: int = 1, git_accept: bool = True,
         activation_mode: str = "valid", argument_mode: str = "normal",
         entry_mode: str = "normal", python_exists: bool = True) -> subprocess.CompletedProcess[str]:
    activation_file = tmp_path / "activation.json"
    entry_file = tmp_path / "entrypoint.py"
    entry_file.write_bytes(b"isolated candidate entrypoint")
    entry_hash = hashlib.sha256(entry_file.read_bytes()).hexdigest()
    activation_obj = {
        "repository_root": activation_root,
        "entrypoint_sha256": entry_hash if entry_hash_match else "0" * 64,
    }
    base_bytes = json.dumps(activation_obj, separators=(",", ":")).encode("utf-8")
    actual_activation_hash = hashlib.sha256(base_bytes).hexdigest()
    activation_file.write_bytes(base_bytes)
    if activation_mode == "missing":
        activation_file.unlink()
    elif activation_mode == "malformed":
        activation_file.write_text("{bad", encoding="utf-8")
    elif activation_mode == "missing_fields":
        activation_file.write_text('{"repository_root":"x"}', encoding="utf-8")

    pin = actual_activation_hash if pin_match else "f" * 64
    activation_arg = activation_path_override or str(activation_file)
    if entry_mode == "missing":
        entries = []
    elif entry_mode == "duplicate":
        entries = [f'"{scm_entry}"', f'"{scm_entry}"']
    else:
        entries = [f'"{scm_entry}"']
    args = [
        f'--activation-file "{activation_arg}"',
        f'--activation-sha256 "{pin}"',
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

    source = SCRIPT.read_text(encoding="utf-8")
    # Replace the external Git-only child invocation by a deterministic result.
    start = '$gitOut=@(& powershell.exe'
    end = '$gitExit=$LASTEXITCODE'
    start_index, end_index = source.find(start), source.find(end)
    assert start_index >= 0 and end_index > start_index
    git_json = (
        '{"decision":"ACCEPTED","head_match":true,"clean":true,"git_checks_passed":true}'
        if git_accept else
        '{"decision":"REJECTED","head_match":false,"clean":false,"git_checks_passed":false}'
    )
    source = source[:start_index] + f"$gitOutput=@('{git_json}')\n  $gitExit=0" + source[end_index + len(end):]

    # Redirect only the candidate EntryPoint file hash read to a tmp_path fixture.
    source = source.replace(
        '$entrypointBytes=[IO.File]::ReadAllBytes($entrypointPath)',
        "$entrypointBytes=[IO.File]::ReadAllBytes('__ENTRY_FIXTURE__')",
    ).replace("__ENTRY_FIXTURE__", str(entry_file).replace("'", "''"))

    harness = f"""
$ErrorActionPreference='Stop'
function global:Get-CimInstance {{
  if ({service_count} -ne 1) {{ return @() }}
  return [pscustomobject]@{{ PathName = '{image_path.replace("'", "''")}' }}
}}
function global:Test-Path {{
  param([string]$LiteralPath,[string]$PathType)
  if ($LiteralPath -eq '{PYTHON}') {{ return {'$true' if python_exists else '$false'} }}
  if ($LiteralPath -eq '{str(activation_file).replace("'", "''")}') {{ return {'$true' if activation_mode != 'missing' else '$false'} }}
  return $true
}}
"""
    # Locate the closing parenthesis of the script-level param(...) block.
    # Parentheses are counted outside single/double quoted strings; this avoids
    # depending on the exact newline or whitespace after the block.
    param_match = re.search(r"(?m)^\s*param\s*\(", source)
    if not source.startswith("#requires -Version 5.1") or "[CmdletBinding()]" not in source:
        raise AssertionError("Inspector script header not found.")
    if param_match is None:
        raise AssertionError("Inspector param block not found.")
    depth = 0
    quote = None
    escaped = False
    param_end = None
    for index in range(param_match.end() - 1, len(source)):
        char = source[index]
        if quote == '"':
            if char == "`" and not escaped:
                escaped = True
                continue
            if char == '"' and not escaped:
                quote = None
            escaped = False
            continue
        if quote == "'":
            if char == "'" and index + 1 < len(source) and source[index + 1] == "'":
                continue
            if char == "'":
                quote = None
            continue
        if char in ("'", '"'):
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                param_end = index + 1
                break
    if param_end is None:
        raise AssertionError("Inspector param block is unbalanced.")
    source = source[:param_end] + "\\n" + harness + source[param_end:]

    ps_file = tmp_path / "deployment-binding-test.ps1"
    ps_file.write_text(source, encoding="utf-8")
    return subprocess.run(
        [
            powershell(), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
            "-File", str(ps_file),
            "-RepositoryRoot", CANDIDATE,
            "-ExpectedHead", HEAD,
            "-ExpectedBranch", BRANCH,
            "-GitInspectorPath", str(tmp_path / "fake-git-inspector.ps1"),
            "-ServiceName", "AIKiwoomStorageHost",
            "-ActivationPath", str(activation_file),
        ],
        text=True, capture_output=True, check=False,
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
