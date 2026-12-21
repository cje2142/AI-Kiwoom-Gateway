#requires -Version 5.1
<#
.SYNOPSIS
    Performs a read-only Git-only inspection of a Storage Host candidate worktree.

.DESCRIPTION
    Windows-only, local operator-run utility. The Git executable resolved from
    PATH is part of the trusted local toolchain; this script does not pin or
    authenticate the Git executable and must not be treated as Adapter binary
    authenticity evidence.

    ExpectedBranch is enforced only when HEAD is attached to a branch. A
    detached worktree is accepted only when HEAD equals ExpectedHead on the
    initial and second read and the worktree (including untracked files) is
    clean. In detached mode the ExpectedBranch ref need not exist.

    This script invokes read-only Git inspection commands only. It does not
    inspect or modify services, processes, Adapter, SCM, Activation,
    IdentityFile, ACLs, databases, WAL/SHM, Raw data, cursors, or orders.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][ValidateNotNullOrEmpty()][string]$RepositoryRoot,
    [Parameter(Mandatory = $true)][ValidatePattern('^[0-9a-f]{40}$')][string]$ExpectedHead,
    [Parameter(Mandatory = $true)][ValidateNotNullOrEmpty()][string]$ExpectedBranch
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

function Invoke-GitReadOnly {
    param(
        [Parameter(Mandatory = $true)][string]$RepositoryRoot,
        [Parameter(Mandatory = $true)][string[]]$GitArguments
    )

    $output = @(& git -c "safe.directory=$RepositoryRoot" -C $RepositoryRoot @GitArguments 2>$null)
    $exitCode = $LASTEXITCODE
    if ($exitCode -ne 0) {
        throw "Git command failed (exit=$exitCode; command=$($GitArguments[0]))."
    }
    return ,$output
}

try {
    if (-not [IO.Path]::IsPathRooted($RepositoryRoot)) {
        throw 'RepositoryRoot must be an absolute path.'
    }

    $requestedRoot = [IO.Path]::GetFullPath($RepositoryRoot).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
    if (-not (Test-Path -LiteralPath $requestedRoot -PathType Container)) {
        throw 'RepositoryRoot must be an existing directory.'
    }

    $topLevelOutput = Invoke-GitReadOnly -RepositoryRoot $requestedRoot -GitArguments @('rev-parse', '--show-toplevel')
    $topLevel = [IO.Path]::GetFullPath([string]$topLevelOutput[0]).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
    if (-not [string]::Equals($topLevel, $requestedRoot, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'RepositoryRoot does not equal the Git worktree top-level.'
    }

    $headOutput = Invoke-GitReadOnly -RepositoryRoot $requestedRoot -GitArguments @('rev-parse', '--verify', 'HEAD')
    $head = [string]$headOutput[0]
    if ($head -cnotmatch '^[0-9a-f]{40}$' -or $head -cne $ExpectedHead) {
        throw 'HEAD does not equal ExpectedHead.'
    }

    $symbolicOutput = @(& git -c "safe.directory=$requestedRoot" -C $requestedRoot symbolic-ref --quiet --short HEAD 2>$null)
    $symbolicExit = $LASTEXITCODE
    $branchMode = $null

    if ($symbolicExit -eq 0) {
        $actualBranch = [string]$symbolicOutput[0]
        if ($actualBranch -cne $ExpectedBranch) {
            throw 'Attached branch does not equal ExpectedBranch.'
        }
        $branchRefOutput = Invoke-GitReadOnly -RepositoryRoot $requestedRoot -GitArguments @('rev-parse', '--verify', "refs/heads/$ExpectedBranch")
        if ([string]$branchRefOutput[0] -cne $ExpectedHead) {
            throw 'Expected branch ref does not resolve to ExpectedHead.'
        }
        $branchMode = 'ATTACHED_EXPECTED'
    } elseif ($symbolicExit -eq 1) {
        $recheckOutput = Invoke-GitReadOnly -RepositoryRoot $requestedRoot -GitArguments @('rev-parse', '--verify', 'HEAD')
        if ([string]$recheckOutput[0] -cne $ExpectedHead) {
            throw 'Detached HEAD changed during candidate inspection.'
        }
        $branchMode = 'DETACHED_EXACT_SHA'
    } else {
        throw 'SYMBOLIC_REF_ERROR'
    }

    $statusOutput = @(& git -c "safe.directory=$requestedRoot" -C $requestedRoot status --porcelain --untracked-files=all 2>$null)
    $statusExit = $LASTEXITCODE
    if ($statusExit -ne 0) {
        throw "Git status failed (exit=$statusExit)."
    }
    if ($statusOutput.Count -gt 0) {
        throw 'Git worktree is not clean (tracked or untracked changes exist).'
    }

    [ordered]@{
        decision = 'ACCEPTED'
        head_match = $true
        branch_mode = $branchMode
        clean = $true
        git_checks_passed = $true
    } | ConvertTo-Json -Compress
    exit 0
}
catch {
    $message = [string]$_.Exception.Message
    $errorCode = if ($message -like '*absolute path*' -or $message -like '*existing directory*') { 'INVALID_REPOSITORY_ROOT' } `
        elseif ($message -like '*top-level*') { 'REPOSITORY_ROOT_MISMATCH' } `
        elseif ($message -like '*HEAD*') { 'HEAD_MISMATCH' } `
        elseif ($message -like '*Attached branch*' -or $message -like '*branch ref*') { 'BRANCH_MISMATCH' } `
        elseif ($message -like '*symbolic-ref*') { 'SYMBOLIC_REF_ERROR' } `
        elseif ($message -like '*status*' -or $message -like '*clean*') { 'WORKTREE_NOT_CLEAN' } `
        elseif ($message -like '*Git command failed*') { 'GIT_COMMAND_ERROR' } `
        else { 'CANDIDATE_REJECTED' }
    [ordered]@{
        decision = 'REJECTED'
        head_match = $false
        branch_mode = 'UNDETERMINED'
        clean = $false
        git_checks_passed = $false
        error_code = $errorCode
    } | ConvertTo-Json -Compress
    exit 1
}
