"""Isolated tests for the read-only SCM/Activation deployment-binding inspector."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "10_Ops" / "scripts" / "inspect_storage_host_deployment_binding.ps1"
EXPECTED_HEAD = "a" * 40
EXPECTED_BRANCH = "feat/g1-scm-storage-host-20261208"
CANDIDATE_ROOT = r"C:\candidate\repo"
ENTRYPOINT = CANDIDATE_ROOT + r"\04_Core\src\ai_kiwoom_gateway\runtime\storage_host_service_entrypoint.py"
RUNTIME = r"C:\Python313\python.exe"


def _powershell() -> str:
    exe = shutil.which("powershell") or shutil.which("pwsh")
    if not exe:
        pytest.skip("PowerShell is unavailable")
    return exe


def _case(tmp_path: Path, *, entrypoint: str = ENTRYPOINT,
          repository_root: str = CANDIDATE_ROOT, activation_root: str = CANDIDATE_ROOT,
          activation_path_override: str | None = None, activation_pin_ok: bool = True,
          entrypoint_hash_ok: bool = True, service_count: int = 1,
          git_ok: bool = True, activation_mode: str = "valid",
          missing_argument: str | None = None, duplicate_argument: str | None = None,
          missing_entrypoint: bool = False, duplicate_entrypoint: bool = False,
          runtime_exists: bool = True) -> subprocess.CompletedProcess[str]:
    activation_file = tmp_path / "activation.json"
    entry_file = tmp_path / "entrypoint.py"
    entry_file.write_bytes(b"candidate entrypoint source")
    entry_digest = hashlib.sha256(entry_file.read_bytes()).hexdigest()
    record = {
        "repository_root": activation_root,
        "entrypoint_sha256": entry_digest if entrypoint_hash_ok else "0" * 64,
    }
    raw = json.dumps(record, separators=(",", ":")).encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    record["activation_sha256"] = digest if activation_pin_ok else "f" * 64
    activation_file.write_text(json.dumps(record, separators=(",", ":")), encoding="utf-8")
    if activation_mode == "missing":
        activation_file.unlink()
    elif activation_mode == "malformed":
        activation_file.write_text("{bad json", encoding="utf-8")
    elif activation_mode == "missing_fields":
        activation_file.write_text('{"repository_root":"x"}', encoding="utf-8")

    act_arg = activation_path_override or str(activation_file)
    args = [
        f'--activation-file "{act_arg}"',
        f'--activation-sha256 "{"f" * 64 if not activation_pin_ok else digest}"',
        f'--repository-root "{repository_root}"',
    ]
    if missing_argument:
        args = [a for a in args if not a.startswith(missing_argument)]
    if duplicate_argument:
        args.append(next(a for a in args if a.startswith(duplicate_argument)))
    entries = [] if missing_entrypoint else [f'"{entrypoint}"']
    if duplicate_entrypoint:
        entries.append(f'"{entrypoint}"')
    image_path = f'"{RUNTIME}" ' + " ".join(entries + args)

    # The real Git inspector is deliberately replaced with a static accepted
    # or rejected payload. The SCM query is replaced with a fake CIM record.
    source = SCRIPT.read_text(encoding="utf-8")
    start = '  $gitOutput=@(& powershell.exe'
    end = '  $gitExit=$LASTEXITCODE'
    i, j = source.find(start), source.find(end)
    assert i >= 0 and j > i
    git_payload = (
        '{"decision":"ACCEPTED","head_match":true,"clean":true,"git_checks_passed":true}'
        if git_ok else
        '{"decision":"REJECTED","head_match":false,"clean":false,"git_checks_passed":false}'
    )
    replacement = f"  $gitOutput=@('{git_payload}')\n  $gitExit=0\n"
    source = source[:i] + replacement + source[j + len(end):]
    source = source.replace(
        "Get-CimInstance -ClassName Win32_Service -Filter",
        "Get-CimInstance -ClassName Win32_Service -Filter",
        1,
    )
    # Runtime entrypoint file reads point at the isolated fixture, never the
    # actual candidate worktree.
    source = source.replace(
        "$entrypointBytes=[IO.File]::ReadAllBytes($entrypointPath)",
        f"$entrypointBytes=[IO.File]::ReadAllBytes('{str(entry_file).replace(chr(39), chr(39)*2)}')",
    )
    script_file = tmp_path / "binding-test.ps1"
    harness = f"""
$ErrorActionPreference='Stop'
function global:Get-CimInstance {{
  if ({service_count} -ne 1) {{ return @() }}
  return [pscustomobject]@{{ PathName = '{image_path.replace("'", "''")}' }}
}}
function global:Test-Path {{
  param([string]$LiteralPath,[string]$PathType)
  if ($LiteralPath -eq '{RUNTIME}') {{ return {'$true' if runtime_exists else '$false'} }}
  if ($LiteralPath -eq '{str(activation_file).replace(chr(39), chr(39)*2)}') {{ return {'$true' if activation_mode != 'missing' else '$false'} }}
  return $true
}}
"""
    script_file.write_text(harness + source, encoding="utf-8")
    return subprocess.run([
        _powershell(), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
        "-File", str(script_file), "-RepositoryRoot", CANDIDATE_ROOT,
        "-ExpectedHead", EXPECTED_HEAD, "-ExpectedBranch", EXPECTED_BRANCH,
        "-GitInspectorPath", str(tmp_path / "fake-git-inspector.ps1"),
        "-ServiceName", "AIKiwoomStorageHost", "-ActivationPath", str(activation_file)
    ], text=True, capture_output=True, check=False)


def _payload(result: subprocess.CompletedProcess[str]) -> dict:
    rows = [line for line in result.stdout.splitlines() if line.strip().startswith("{")]
    assert rows, result.stdout + result.stderr
    return json.loads(rows[-1])


def _assert(result: subprocess.CompletedProcess[str], decision: str) -> dict:
    payload = _payload(result)
    assert payload["decision"] == decision, result.stdout + result.stderr
    encoded = json.dumps(payload).lower()
    for secret in ("repository_root", "activation_sha256", "sourceidentity", "installation_id", "c:\\"):
        assert secret not in encoded
    return payload


def test_exact_candidate_and_all_bindings_accept(tmp_path: Path) -> None:
    assert _assert(_case(tmp_path), "ACCEPTED")["binding_match"] is True


def test_scm_entrypoint_mismatch_rejected(tmp_path: Path) -> None:
    _assert(_case(tmp_path, entrypoint=r"C:\old\storage_host_service_entrypoint.py"), "REJECTED")


def test_scm_repository_root_mismatch_rejected(tmp_path: Path) -> None:
    _assert(_case(tmp_path, repository_root=r"C:\old\repo"), "REJECTED")


def test_activation_root_mismatch_rejected(tmp_path: Path) -> None:
    _assert(_case(tmp_path, activation_root=r"C:\old\repo"), "REJECTED")


def test_activation_path_mismatch_rejected(tmp_path: Path) -> None:
    _assert(_case(tmp_path, activation_path_override=r"C:\other\activation.json"), "REJECTED")


def test_activation_hash_pin_mismatch_rejected(tmp_path: Path) -> None:
    _assert(_case(tmp_path, activation_pin_ok=False), "REJECTED")


def test_entrypoint_hash_mismatch_rejected(tmp_path: Path) -> None:
    _assert(_case(tmp_path, entrypoint_hash_ok=False), "REJECTED")


@pytest.mark.parametrize("mode", ["missing", "malformed", "missing_fields"])
def test_activation_invalid_rejected(tmp_path: Path, mode: str) -> None:
    _assert(_case(tmp_path, activation_mode=mode), "REJECTED")


def test_entrypoint_missing_rejected(tmp_path: Path) -> None:
    _assert(_case(tmp_path, missing_entrypoint=True), "REJECTED")


def test_entrypoint_duplicate_rejected(tmp_path: Path) -> None:
    _assert(_case(tmp_path, duplicate_entrypoint=True), "REJECTED")


@pytest.mark.parametrize("arg", ["--activation-file", "--activation-sha256", "--repository-root"])
def test_required_scm_argument_missing_rejected(tmp_path: Path, arg: str) -> None:
    _assert(_case(tmp_path, missing_argument=arg), "REJECTED")


@pytest.mark.parametrize("arg", ["--activation-file", "--activation-sha256", "--repository-root"])
def test_required_scm_argument_duplicate_rejected(tmp_path: Path, arg: str) -> None:
    _assert(_case(tmp_path, duplicate_argument=arg), "REJECTED")


def test_missing_service_rejected(tmp_path: Path) -> None:
    _assert(_case(tmp_path, service_count=0), "REJECTED")


def test_ambiguous_service_rejected(tmp_path: Path) -> None:
    _assert(_case(tmp_path, service_count=2), "REJECTED")


def test_git_candidate_rejection_is_fail_closed(tmp_path: Path) -> None:
    _assert(_case(tmp_path, git_ok=False), "REJECTED")


def test_runtime_missing_rejected(tmp_path: Path) -> None:
    _assert(_case(tmp_path, runtime_exists=False), "REJECTED")
