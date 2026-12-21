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


def _run_guard(
    tmp_path: Path,
    *,
    mode: str,
    head: str,
    branch: str | None = None,
    branch_head: str | None = None,
    dirty: str = "",
    symbolic_exit: int | None = None,
    head_results: list[tuple[int, str]] | None = None,
    branch_ref_result: tuple[int, str] | None = None,
    status_exit: int = 0,
) -> subprocess.CompletedProcess[str]:
    guard = _extract_guard()
    expected_branch = "feat/g1-scm-storage-host-20261208"
    expected_head = "a" * 40
    attached = mode == "ATTACHED"
    symbolic_exit = (0 if attached else 1) if symbolic_exit is None else symbolic_exit
    head_results = head_results if head_results is not None else [(0, head)]
    branch_ref_result = branch_ref_result or (
        0, branch_head if branch_head is not None else head
    )

    prelude = r"""
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$repo = 'C:\synthetic\repo'
$ExpectedHead = '__EXPECTED_HEAD__'
$script:headCalls = 0
function global:git {
    param(
        [Parameter(ValueFromRemainingArguments = $true)]
        [string[]]$GitArgs
    )

    $subcommandIndex = -1
    for ($i = 0; $i -lt $GitArgs.Count; $i++) {
        if (@('rev-parse', 'symbolic-ref', 'status') -ccontains [string]$GitArgs[$i]) {
            $subcommandIndex = $i
            break
        }
    }
    if ($subcommandIndex -lt 0) {
        $global:LASTEXITCODE = 128
        [Console]::Error.WriteLine('synthetic Git subcommand not found')
        return
    }

    $subcommand = [string]$GitArgs[$subcommandIndex]
    $arguments = @()
    if ($subcommandIndex + 1 -lt $GitArgs.Count) {
        $arguments = @($GitArgs[($subcommandIndex + 1)..($GitArgs.Count - 1)])
    }
    $global:LASTEXITCODE = 0

    switch ($subcommand) {
        'rev-parse' {
            if ($arguments -contains 'refs/heads/__EXPECTED_BRANCH__') {
                $global:LASTEXITCODE = __BRANCH_REF_EXIT__
                if ($global:LASTEXITCODE -ne 0) {
                    [Console]::Error.WriteLine('synthetic branch-ref failure')
                    return
                }
                return '__BRANCH_REF_SHA__'
            }

            $headIndex = $script:headCalls
            $script:headCalls++
            if ($headIndex -eq 0) {
                $global:LASTEXITCODE = 0
                return '__INITIAL_HEAD__'
            }
            if ($headIndex -eq 1) {
                $global:LASTEXITCODE = __RECHECK_EXIT__
                if ($global:LASTEXITCODE -ne 0) {
                    [Console]::Error.WriteLine('synthetic HEAD recheck failure')
                    return
                }
                return '__RECHECK_HEAD__'
            }
            $global:LASTEXITCODE = 128
            [Console]::Error.WriteLine('unexpected extra rev-parse call')
            return
        }
        'symbolic-ref' {
            $global:LASTEXITCODE = __SYMBOLIC_EXIT__
            if ($global:LASTEXITCODE -eq 0) {
                return '__BRANCH_NAME__'
            }
            if ($global:LASTEXITCODE -ne 1) {
                [Console]::Error.WriteLine('synthetic symbolic-ref error')
            }
            return
        }
        'status' {
            $global:LASTEXITCODE = __STATUS_EXIT__
            if ($global:LASTEXITCODE -ne 0) {
                [Console]::Error.WriteLine('synthetic status failure')
                return
            }
            if ('__DIRTY_TEXT__' -ne '') {
                return '__DIRTY_TEXT__'
            }
            return
        }
    }
}
"""
    substitutions = {
        "__EXPECTED_HEAD__": expected_head,
        "__EXPECTED_BRANCH__": expected_branch,
        "__BRANCH_NAME__": (branch or expected_branch).replace("'", "''"),
        "__SYMBOLIC_EXIT__": str(symbolic_exit),
        "__BRANCH_REF_EXIT__": str(branch_ref_result[0]),
        "__BRANCH_REF_SHA__": branch_ref_result[1].replace("'", "''"),
        "__INITIAL_HEAD__": (head_results[0][1] if head_results else head).replace("'", "''"),
        "__RECHECK_EXIT__": str(head_results[1][0] if len(head_results) > 1 else 0),
        "__RECHECK_HEAD__": (head_results[1][1] if len(head_results) > 1 else head).replace("'", "''"),
        "__STATUS_EXIT__": str(status_exit),
        "__DIRTY_TEXT__": dirty.replace("'", "''"),
    }
    for token, value in substitutions.items():
        prelude = prelude.replace(token, value)

    ps_script = (
        prelude
        + "\n"
        + guard
        + "\nWrite-Output ('GUARD_PASS:' + $branchMode)\n"
    )
    script_path = tmp_path / "guard-test.ps1"
    script_path.write_text(ps_script, encoding="utf-8")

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


def test_symbolic_ref_exit_one_with_exact_head_is_detached(tmp_path: Path) -> None:
    result = _run_guard(tmp_path, mode="DETACHED", head="a" * 40, symbolic_exit=1)
    _assert_pass(result, "DETACHED_EXACT_SHA")


@pytest.mark.parametrize("failure_exit", [2, 128])
def test_symbolic_ref_non_one_failure_is_not_detached(
    tmp_path: Path, failure_exit: int
) -> None:
    result = _run_guard(
        tmp_path, mode="DETACHED", head="a" * 40, symbolic_exit=failure_exit
    )
    _assert_fail(result)


def test_detached_recheck_wrong_sha_is_rejected(tmp_path: Path) -> None:
    result = _run_guard(
        tmp_path,
        mode="DETACHED",
        head="a" * 40,
        head_results=[(0, "a" * 40), (0, "b" * 40)],
    )
    _assert_fail(result)


def test_detached_recheck_git_failure_is_rejected(tmp_path: Path) -> None:
    result = _run_guard(
        tmp_path,
        mode="DETACHED",
        head="a" * 40,
        head_results=[(0, "a" * 40), (128, "")],
    )
    _assert_fail(result)


def test_detached_wrong_initial_sha_is_rejected(tmp_path: Path) -> None:
    result = _run_guard(tmp_path, mode="DETACHED", head="b" * 40)
    _assert_fail(result)


def test_unexpected_attached_branch_is_rejected(tmp_path: Path) -> None:
    result = _run_guard(
        tmp_path, mode="ATTACHED", head="a" * 40, branch="other/branch"
    )
    _assert_fail(result)


def test_attached_branch_ref_success_with_mismatched_sha_is_rejected(
    tmp_path: Path,
) -> None:
    result = _run_guard(
        tmp_path,
        mode="ATTACHED",
        head="a" * 40,
        branch_ref_result=(0, "b" * 40),
    )
    _assert_fail(result)


def test_attached_branch_ref_lookup_failure_is_rejected(tmp_path: Path) -> None:
    result = _run_guard(
        tmp_path,
        mode="ATTACHED",
        head="a" * 40,
        branch_ref_result=(128, ""),
    )
    _assert_fail(result)


@pytest.mark.parametrize("dirty", [" M tracked.txt", "?? untracked.txt"])
def test_dirty_or_untracked_worktree_is_rejected(tmp_path: Path, dirty: str) -> None:
    result = _run_guard(tmp_path, mode="DETACHED", head="a" * 40, dirty=dirty)
    _assert_fail(result)


def test_status_command_failure_is_rejected(tmp_path: Path) -> None:
    result = _run_guard(
        tmp_path, mode="DETACHED", head="a" * 40, status_exit=128
    )
    _assert_fail(result)

