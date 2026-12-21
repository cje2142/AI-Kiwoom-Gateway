"""Isolated tests for the standalone Git-only Storage Host candidate inspector.

The extracted PowerShell script receives a mocked Git function. The tests never
invoke a real Git executable, Manager, Adapter, SCM service, Python runtime,
database, Activation or IdentityFile.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT = REPO_ROOT / "10_Ops" / "scripts" / "inspect_storage_host_git_candidate.ps1"
EXPECTED_HEAD = "a" * 40
EXPECTED_BRANCH = "feat/g1-scm-storage-host-20261208"


def _powershell_executable() -> str:
    executable = shutil.which("pwsh") or shutil.which("powershell")
    if not executable:
        pytest.skip("PowerShell is unavailable; run this test on the Windows owner host.")
    return executable


def _extract_script() -> str:
    source = SCRIPT.read_text(encoding="utf-8")
    # Include the helper function as well as the complete try/catch body.
    # The helper invokes the mocked global:git function in the harness.
    helper_marker = "function Invoke-GitReadOnly {"
    try_marker = "\ntry {"
    helper_start = source.index(helper_marker)
    try_start = source.index(try_marker, helper_start)
    script_body = source[helper_start:].rstrip()
    if "\ncatch {" not in script_body:
        raise ValueError("Inspector try/catch block is incomplete.")
    if try_start <= helper_start:
        raise ValueError("Inspector helper/try structure is invalid.")
    return script_body


def _run_inspector(
    tmp_path: Path,
    *,
    head: str = EXPECTED_HEAD,
    top_level: str = r"C:\synthetic\repo",
    symbolic_exit: int = 1,
    branch: str = EXPECTED_BRANCH,
    branch_ref_exit: int = 0,
    branch_ref_sha: str = EXPECTED_HEAD,
    recheck_head: str = EXPECTED_HEAD,
    recheck_exit: int = 0,
    status_exit: int = 0,
    dirty: str = "",
    command_failure: str = "",
    root_exists: bool = True,
    requested_root: str = r"C:\synthetic\repo",
) -> subprocess.CompletedProcess[str]:
    script_body = _extract_script()
    prelude = r"""
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$RepositoryRoot = '__REQUESTED_ROOT__'
$ExpectedHead = '__EXPECTED_HEAD__'
$ExpectedBranch = '__EXPECTED_BRANCH__'
function global:Test-Path {
    param([string]$LiteralPath, [string]$PathType)
    if ($LiteralPath -eq $RepositoryRoot) { return __ROOT_EXISTS__ }
    return $true
}
function global:git {
    param(
        [Parameter(ValueFromRemainingArguments = $true)]
        [string[]]$GitArgs
    )
    # Resolve the Git subcommand only after the wrapper's -c and -C arguments.
    $commandIndex = -1
    for ($i = 0; $i -lt $GitArgs.Count; $i++) {
        if (@('rev-parse', 'symbolic-ref', 'status') -ccontains [string]$GitArgs[$i]) {
            $commandIndex = $i
            break
        }
    }
    if ($commandIndex -lt 0) {
        $global:LASTEXITCODE = 128
        return
    }
    $command = [string]$GitArgs[$commandIndex]
    $commandArgs = @()
    if ($commandIndex + 1 -lt $GitArgs.Count) {
        $commandArgs = @($GitArgs[($commandIndex + 1)..($GitArgs.Count - 1)])
    }
    $global:LASTEXITCODE = 0
    switch ($command) {
        'rev-parse' {
            if ($commandArgs -contains '--show-toplevel') {
                $global:LASTEXITCODE = 0
                return '__TOP_LEVEL__'
            }
            if ($commandArgs -contains 'refs/heads/__EXPECTED_BRANCH__') {
                $global:LASTEXITCODE = __BRANCH_REF_EXIT__
                if ($global:LASTEXITCODE -ne 0) { return }
                return '__BRANCH_REF_SHA__'
            }
            if ($script:headCalls -eq 0) {
                $script:headCalls++
                $global:LASTEXITCODE = __INITIAL_HEAD_EXIT__
                if ($global:LASTEXITCODE -ne 0) { return }
                return '__INITIAL_HEAD__'
            }
            $script:headCalls++
            $global:LASTEXITCODE = __RECHECK_EXIT__
            if ($global:LASTEXITCODE -ne 0) { return }
            return '__RECHECK_HEAD__'
        }
        'symbolic-ref' {
            $global:LASTEXITCODE = __SYMBOLIC_EXIT__
            if ($global:LASTEXITCODE -ne 0) { return }
            return '__BRANCH__'
        }
        'status' {
            $global:LASTEXITCODE = __STATUS_EXIT__
            if ($global:LASTEXITCODE -ne 0) { return }
            if ('__DIRTY__' -ne '') { return '__DIRTY__' }
            return
        }
    }
}
$script:headCalls = 0
"""
    substitutions = {
        "__REQUESTED_ROOT__": requested_root.replace("'", "''"),
        "__EXPECTED_HEAD__": EXPECTED_HEAD,
        "__EXPECTED_BRANCH__": EXPECTED_BRANCH,
        "__ROOT_EXISTS__": "$true" if root_exists else "$false",
        "__TOP_LEVEL__": top_level.replace("'", "''"),
        "__INITIAL_HEAD_EXIT__": "0",
        "__INITIAL_HEAD__": head.replace("'", "''"),
        "__BRANCH_REF_EXIT__": str(branch_ref_exit),
        "__BRANCH_REF_SHA__": branch_ref_sha.replace("'", "''"),
        "__SYMBOLIC_EXIT__": str(symbolic_exit),
        "__BRANCH__": branch.replace("'", "''"),
        "__RECHECK_EXIT__": str(recheck_exit),
        "__RECHECK_HEAD__": recheck_head.replace("'", "''"),
        "__STATUS_EXIT__": str(status_exit),
        "__DIRTY__": dirty.replace("'", "''"),
    }
    for token, value in substitutions.items():
        prelude = prelude.replace(token, value)

    # Inject command-specific failure into the parsed subcommand dispatch.
    failure_injections = {
        "top": (
            "if ($commandArgs -contains '--show-toplevel') {\n"
            "                $global:LASTEXITCODE = 0",
            "if ($commandArgs -contains '--show-toplevel') {\n"
            "                $global:LASTEXITCODE = 128",
        ),
        "head": (
            "if ($script:headCalls -eq 0) {\n"
            "                $script:headCalls++\n"
            "                $global:LASTEXITCODE = __INITIAL_HEAD_EXIT__",
            "if ($script:headCalls -eq 0) {\n"
            "                $script:headCalls++\n"
            "                $global:LASTEXITCODE = 128",
        ),
        "branch_ref": (
            "if ($commandArgs -contains 'refs/heads/__EXPECTED_BRANCH__') {\n"
            "                $global:LASTEXITCODE = __BRANCH_REF_EXIT__",
            "if ($commandArgs -contains 'refs/heads/__EXPECTED_BRANCH__') {\n"
            "                $global:LASTEXITCODE = 128",
        ),
    }
    if command_failure:
        if command_failure not in failure_injections:
            raise ValueError(f"Unsupported command failure case: {command_failure}")
        old_fragment, new_fragment = failure_injections[command_failure]
        if old_fragment not in prelude:
            raise ValueError(f"Failure injection target not found: {command_failure}")
        prelude = prelude.replace(old_fragment, new_fragment, 1)

    ps_script = prelude + "\n" + script_body + "\n"
    script_path = tmp_path / "inspector-test.ps1"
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


def _payload(result: subprocess.CompletedProcess[str]) -> dict:
    lines = [line for line in result.stdout.splitlines() if line.strip().startswith("{")]
    assert lines, result.stdout + result.stderr
    return json.loads(lines[-1])


def _assert_accepted(result: subprocess.CompletedProcess[str], mode: str) -> None:
    assert result.returncode == 0, result.stdout + result.stderr
    payload = _payload(result)
    assert payload == {
        "decision": "ACCEPTED",
        "head_match": True,
        "branch_mode": mode,
        "clean": True,
        "git_checks_passed": True,
    }


def _assert_rejected(result: subprocess.CompletedProcess[str]) -> None:
    assert result.returncode != 0, result.stdout + result.stderr
    payload = _payload(result)
    assert payload["decision"] == "REJECTED"
    assert payload["git_checks_passed"] is False
    assert "error_code" in payload
    assert "error" not in payload


def test_exact_attached_branch_and_branch_ref_are_accepted(tmp_path: Path) -> None:
    _assert_accepted(
        _run_inspector(tmp_path, symbolic_exit=0, branch_ref_sha=EXPECTED_HEAD),
        "ATTACHED_EXPECTED",
    )


def test_exact_detached_head_is_accepted_after_second_head_read(tmp_path: Path) -> None:
    _assert_accepted(_run_inspector(tmp_path, symbolic_exit=1), "DETACHED_EXACT_SHA")


def test_wrong_initial_head_is_rejected(tmp_path: Path) -> None:
    _assert_rejected(_run_inspector(tmp_path, head="b" * 40))


def test_detached_second_head_mismatch_is_rejected(tmp_path: Path) -> None:
    _assert_rejected(_run_inspector(tmp_path, symbolic_exit=1, recheck_head="b" * 40))


def test_detached_second_head_git_error_is_rejected(tmp_path: Path) -> None:
    _assert_rejected(_run_inspector(tmp_path, symbolic_exit=1, recheck_exit=128))


@pytest.mark.parametrize("exit_code", [2, 128])
def test_symbolic_ref_ambiguous_errors_are_not_treated_as_detached(
    tmp_path: Path, exit_code: int
) -> None:
    _assert_rejected(_run_inspector(tmp_path, symbolic_exit=exit_code))


def test_unexpected_attached_branch_is_rejected(tmp_path: Path) -> None:
    _assert_rejected(_run_inspector(tmp_path, symbolic_exit=0, branch="unexpected"))


def test_attached_branch_ref_sha_mismatch_is_rejected(tmp_path: Path) -> None:
    _assert_rejected(
        _run_inspector(tmp_path, symbolic_exit=0, branch_ref_sha="b" * 40)
    )


def test_attached_branch_ref_lookup_error_is_rejected(tmp_path: Path) -> None:
    _assert_rejected(
        _run_inspector(tmp_path, symbolic_exit=0, branch_ref_exit=128)
    )


@pytest.mark.parametrize("dirty", [" M tracked.txt", "?? untracked.txt"])
def test_tracked_or_untracked_worktree_changes_are_rejected(
    tmp_path: Path, dirty: str
) -> None:
    _assert_rejected(_run_inspector(tmp_path, dirty=dirty))


def test_status_command_error_is_rejected(tmp_path: Path) -> None:
    _assert_rejected(_run_inspector(tmp_path, status_exit=128))


def test_repository_root_must_equal_git_top_level(tmp_path: Path) -> None:
    _assert_rejected(
        _run_inspector(tmp_path, top_level=r"C:\synthetic\other-repo")
    )


def test_missing_repository_root_is_rejected(tmp_path: Path) -> None:
    _assert_rejected(_run_inspector(tmp_path, root_exists=False))


@pytest.mark.parametrize("command", ["top", "head", "branch_ref"])
def test_git_command_failures_are_rejected(tmp_path: Path, command: str) -> None:
    _assert_rejected(_run_inspector(tmp_path, command_failure=command))


def test_success_output_is_sanitized_and_contains_no_path_or_identity(
    tmp_path: Path,
) -> None:
    result = _run_inspector(tmp_path, symbolic_exit=1)
    _assert_accepted(result, "DETACHED_EXACT_SHA")
    payload = _payload(result)
    rendered = json.dumps(payload)
    assert "C:\\" not in rendered
    assert "source_identity" not in rendered.lower()
    assert "installation_id" not in rendered.lower()
    assert "activation" not in rendered.lower()
