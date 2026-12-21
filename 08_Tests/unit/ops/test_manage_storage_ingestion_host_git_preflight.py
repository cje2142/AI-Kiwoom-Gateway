"""Static regression tests for the Storage Host manager's Git preflight guard.

These tests extract and execute the PowerShell guard with a mocked Git command.
They do not inspect or open the production database, invoke the Adapter, or
perform any SCM/service operation.
"""

from __future__ import annotations
import subprocess
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT = REPO_ROOT / "10_Ops" / "scripts" / "manage_storage_ingestion_host.ps1"


def _powershell_executable() -> str:
    import shutil

    executable = shutil.which("pwsh") or shutil.which("powershell")
    if not executable:
        pytest.skip("PowerShell is unavailable; run this test on the Windows owner host.")
    return executable


def _extract_guard() -> str:
    source = SCRIPT.read_text(encoding="utf-8")
    start = source.index("$gitArgs = @('-c',")
    end_marker = "foreach ($path in @($python, $database, $entrypoint, $metadataHelper, $schema))"
    end = source.index(end_marker, start)
    return source[start:end].rstrip()


def _run_guard(tmp_path: Path, *, mode: str, head: str, branch: str | None = None,
               branch_head: str | None = None, dirty: str = "",
               fail: str | None = None) -> subprocess.CompletedProcess[str]:
    guard = _extract_guard()
    # Replace only the Git argument vector with a local deterministic shim.
    prelude = r"""
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$repo = 'C:\synthetic\repo'
$ExpectedHead = '__EXPECTED_HEAD__'
function global:git {
    param(
        [Parameter(ValueFromRemainingArguments = $true)]
        [string[]]$GitArgs
    )
    $operationIndex = -1
    for ($i = 0; $i -lt $GitArgs.Count; $i++) {
        if (@('rev-parse', 'symbolic-ref', 'status') -ccontains [string]$GitArgs[$i]) {
            $operationIndex = $i
            break
        }
    }
    if ($operationIndex -lt 0) {
        $global:LASTEXITCODE = 128
        [Console]::Error.WriteLine('synthetic Git subcommand not found')
        return
    }

    $operation = [string]$GitArgs[$operationIndex]
    $global:LASTEXITCODE = 0
    switch ($operation) {
        'rev-parse' {
            if ($GitArgs -contains 'refs/heads/__BRANCH__') {
                if ('__BRANCH_FAIL__' -eq 'yes') {
                    $global:LASTEXITCODE = 128
                    [Console]::Error.WriteLine('synthetic branch ref error')
                    return
                }
                return '__BRANCH_HEAD__'
            }
            if ('__REV_FAIL__' -eq 'yes') {
                $global:LASTEXITCODE = 128
                [Console]::Error.WriteLine('synthetic rev-parse error')
                return
            }
            return '__HEAD__'
        }
        'symbolic-ref' {
            if ('__SYMBOLIC_FAIL__' -eq 'yes') {
                $global:LASTEXITCODE = 128
                [Console]::Error.WriteLine('synthetic symbolic-ref error')
                return
            }
            if ('__MODE__' -eq 'DETACHED') {
                $global:LASTEXITCODE = 1
                return
            }
            return '__BRANCH__'
        }
        'status' {
            if ('__STATUS_FAIL__' -eq 'yes') {
                $global:LASTEXITCODE = 128
                [Console]::Error.WriteLine('synthetic status error')
                return
            }
            if ('__DIRTY__' -ne '') {
                return '__DIRTY__'
            }
            return
        }
    }
}
"""
    substitutions = {
        "__EXPECTED_HEAD__": "a" * 40,
        "__HEAD__": head,
        "__BRANCH__": branch or "feat/g1-scm-storage-host-20261208",
        "__BRANCH_HEAD__": branch_head or head,
        "__MODE__": mode,
        "__DIRTY__": dirty,
        "__SYMBOLIC_FAIL__": "yes" if fail == "symbolic" else "no",
        "__REV_FAIL__": "yes" if fail == "rev-parse" else "no",
        "__BRANCH_FAIL__": "yes" if fail == "branch-ref" else "no",
        "__STATUS_FAIL__": "yes" if fail == "status" else "no",
    }
    for token, value in substitutions.items():
        prelude = prelude.replace(token, value)
    # The guard includes the safe.directory arguments; the function shim
    # receives them and dispatches based on the Git subcommand.
    script = prelude + "\n" + guard + "\nWrite-Output ('GUARD_PASS:' + $branchMode)\n"
    script_path = tmp_path / "guard-test.ps1"
    script_path.write_text(script, encoding="utf-8")
    return subprocess.run(
        [
            _powershell_executable(),
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(script_path),
        ],
        text=True,
        capture_output=True,
        check=False,
    )


def _assert_pass(result: subprocess.CompletedProcess[str], expected_mode: str) -> None:
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"GUARD_PASS:{expected_mode}" in result.stdout


def _assert_fail(result: subprocess.CompletedProcess[str]) -> None:
    assert result.returncode != 0, result.stdout + result.stderr


def test_exact_attached_expected_branch_is_accepted(tmp_path: Path) -> None:
    result = _run_guard(tmp_path, mode="ATTACHED", head="a" * 40)
    _assert_pass(result, "ATTACHED_EXPECTED")


def test_exact_detached_expected_sha_is_accepted(tmp_path: Path) -> None:
    result = _run_guard(tmp_path, mode="DETACHED", head="a" * 40)
    _assert_pass(result, "DETACHED_EXACT_SHA")


def test_detached_wrong_sha_is_rejected(tmp_path: Path) -> None:
    result = _run_guard(tmp_path, mode="DETACHED", head="b" * 40)
    _assert_fail(result)


def test_unexpected_attached_branch_is_rejected(tmp_path: Path) -> None:
    result = _run_guard(
        tmp_path, mode="ATTACHED", head="a" * 40, branch="other/branch"
    )
    _assert_fail(result)


@pytest.mark.parametrize("dirty", [" M tracked.txt", "?? untracked.txt"])
def test_dirty_or_untracked_worktree_is_rejected(tmp_path: Path, dirty: str) -> None:
    result = _run_guard(tmp_path, mode="DETACHED", head="a" * 40, dirty=dirty)
    _assert_fail(result)


@pytest.mark.parametrize("failure", ["symbolic", "rev-parse", "status", "branch-ref"])
def test_git_command_failure_is_distinct_from_detached_result(
    tmp_path: Path, failure: str
) -> None:
    result = _run_guard(
        tmp_path, mode="ATTACHED", head="a" * 40, fail=failure
    )
    _assert_fail(result)


def test_attached_branch_ref_must_point_to_expected_head(tmp_path: Path) -> None:
    result = _run_guard(
        tmp_path,
        mode="ATTACHED",
        head="a" * 40,
        fail="branch-ref",
    )
    _assert_fail(result)


def test_attached_branch_ref_mismatch_is_rejected(tmp_path: Path) -> None:
    """A successful branch-ref lookup returning a different SHA must fail closed."""
    result = _run_guard(
        tmp_path,
        mode="ATTACHED",
        head="a" * 40,
        branch_head="b" * 40,
    )
    _assert_fail(result)
