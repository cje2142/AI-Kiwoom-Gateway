"""Isolated regression tests for the read-only deployment-binding inspector."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "10_Ops" / "scripts" / "inspect_storage_host_deployment_binding.ps1"
GIT_INSPECTOR = ROOT / "10_Ops" / "scripts" / "inspect_storage_host_git_candidate.ps1"
EXPECTED_HEAD = "a" * 40
EXPECTED_BRANCH = "feat/g1-scm-storage-host-20261208"
CANDIDATE_ROOT = r"C:\candidate\repo"
ENTRYPOINT = CANDIDATE_ROOT + r"\04_Core\src\ai_kiwoom_gateway\runtime\storage_host_service_entrypoint.py"


def powershell() -> str:
    found = shutil.which("powershell") or shutil.which("pwsh")
    if not found:
        pytest.skip("PowerShell unavailable")
    return found


def run_case(tmp_path: Path, *, scm_entry: str = ENTRYPOINT,
             scm_root: str = CANDIDATE_ROOT, activation_root: str = CANDIDATE_ROOT,
             pin_ok: bool = True, service_count: int = 1, git_ok: bool = True,
             image_mode: str = "quoted", arg_mode: str = "normal",
             activation_mode: str = "valid") -> subprocess.CompletedProcess[str]:
    # The PowerShell harness shadows only the read-only boundaries; the
    # production script logic and decision aggregation are executed unchanged.
    activation = {
        "repository_root": activation_root,
        "activation_sha256": "0" * 64,
        "entrypoint_sha256": "synthetic-entrypoint-pin",
    }
    activation_bytes = json.dumps(activation, separators=(",", ":")).encode()
    activation_digest = hashlib.sha256(activation_bytes).hexdigest()
    activation["activation_sha256"] = activation_digest if pin_ok else "f" * 64
    activation_path = tmp_path / "activation.json"
    activation_path.write_text(json.dumps(activation, separators=(",", ":")), encoding="utf-8")
    if activation_mode == "missing":
        activation_path.unlink()
    elif activation_mode == "malformed":
        activation_path.write_text("{broken", encoding="utf-8")
    elif activation_mode == "missing_fields":
        activation_path.write_text('{"repository_root":"x"}', encoding="utf-8")

    if image_mode == "quoted":
        image = f'"C:\\Python\\python.exe" "{scm_entry}" --repository-root "{scm_root}"'
    elif image_mode == "unquoted":
        image = f'C:\\Python\\python.exe "{scm_entry}" --repository-root "{scm_root}"'
    elif image_mode == "missing_entry":
        image = f'"C:\\Python\\python.exe" --repository-root "{scm_root}"'
    elif image_mode == "duplicate_entry":
        image = f'"C:\\Python\\python.exe" "{scm_entry}" "{scm_entry}" --repository-root "{scm_root}"'
    else:
        raise ValueError(image_mode)
    if arg_mode == "missing":
        image = f'"C:\\Python\\python.exe" "{scm_entry}"'
    elif arg_mode == "duplicate":
        image += f' --repository-root "{scm_root}"'
    elif arg_mode == "empty":
        image += ' --repository-root ""'

    script = SCRIPT.read_text(encoding="utf-8")
    script = script.replace(
        "$gitOutput = @(& powershell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $GitInspectorPath -RepositoryRoot $candidate -ExpectedHead $ExpectedHead -ExpectedBranch $ExpectedBranch 2>$null)",
        "$gitOutput = @('{""decision"":""ACCEPTED"",""head_match"":true,""clean"":true,""git_checks_passed"":true}')",
    )
    script = script.replace("$gitExit = $LASTEXITCODE", "$gitExit = 0")
    script = script.replace(
        "Get-CimInstance -ClassName Win32_Service -Filter (\"Name='{0}'\" -f $escapedServiceName) -ErrorAction Stop",
        "Get-CimInstance -ClassName Win32_Service -Filter (\"Name='{0}'\" -f $escapedServiceName) -ErrorAction Stop",
    )
    harness = f"""
$ErrorActionPreference='Stop'
function global:Get-CimInstance {{
  if ({service_count} -ne 1) {{ return @() }}
  return [pscustomobject]@{{ PathName = '{image.replace("'", "''")}' }}
}}
"""
    test_script = tmp_path / "binding-test.ps1"
    test_script.write_text(harness + script, encoding="utf-8")
    args = [
        powershell(), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
        "-File", str(test_script),
        "-RepositoryRoot", CANDIDATE_ROOT,
        "-ExpectedHead", EXPECTED_HEAD,
        "-ExpectedBranch", EXPECTED_BRANCH,
        "-GitInspectorPath", str(GIT_INSPECTOR),
        "-ServiceName", "TestService",
        "-ActivationPath", str(activation_path),
    ]
    return subprocess.run(args, text=True, capture_output=True, check=False)


def payload(result: subprocess.CompletedProcess[str]) -> dict:
    rows = [row for row in result.stdout.splitlines() if row.strip().startswith("{")]
    assert rows, result.stdout + result.stderr
    return json.loads(rows[-1])


def expect(result: subprocess.CompletedProcess[str], decision: str) -> dict:
    data = payload(result)
    assert data["decision"] == decision, result.stdout + result.stderr
    rendered = json.dumps(data).lower()
    assert "repository_root" not in rendered
    assert "activation_sha256" not in rendered
    assert "sourceidentity" not in rendered
    return data


def test_all_bindings_match_accept(tmp_path: Path) -> None:
    assert expect(run_case(tmp_path), "ACCEPTED")["binding_match"] is True


def test_scm_entrypoint_mismatch_reject(tmp_path: Path) -> None:
    expect(run_case(tmp_path, scm_entry=r"C:\old\storage_host_service_entrypoint.py"), "REJECTED")


def test_scm_repository_root_mismatch_reject(tmp_path: Path) -> None:
    expect(run_case(tmp_path, scm_root=r"C:\old\repo"), "REJECTED")


def test_activation_root_mismatch_reject(tmp_path: Path) -> None:
    expect(run_case(tmp_path, activation_root=r"C:\old\repo"), "REJECTED")


def test_activation_pin_mismatch_reject(tmp_path: Path) -> None:
    expect(run_case(tmp_path, pin_ok=False), "REJECTED")


@pytest.mark.parametrize("mode", ["missing", "malformed", "missing_fields"])
def test_activation_missing_or_malformed_reject(tmp_path: Path, mode: str) -> None:
    expect(run_case(tmp_path, activation_mode=mode), "REJECTED")


@pytest.mark.parametrize("mode", ["missing_entry", "duplicate_entry"])
def test_scm_entrypoint_missing_or_duplicate_reject(tmp_path: Path, mode: str) -> None:
    expect(run_case(tmp_path, image_mode=mode), "REJECTED")


@pytest.mark.parametrize("mode", ["missing", "duplicate", "empty"])
def test_repository_root_argument_invalid_reject(tmp_path: Path, mode: str) -> None:
    expect(run_case(tmp_path, arg_mode=mode), "REJECTED")


def test_missing_service_reject(tmp_path: Path) -> None:
    expect(run_case(tmp_path, service_count=0), "REJECTED")
