[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$ExpectedHead,
    [string]$RepositoryRoot = (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$repo = [IO.Path]::GetFullPath($RepositoryRoot)
Push-Location $repo
$oldPythonPath = $env:PYTHONPATH
try {
    $branch = (git branch --show-current).Trim()
    $head = (git rev-parse HEAD).Trim()
    if ($LASTEXITCODE -ne 0) { throw 'git rev-parse failed' }
    if ($head -ne $ExpectedHead) {
        throw "Wrong HEAD. Expected $ExpectedHead; found $head"
    }
    if ($branch -ne 'feat/synthetic-openapi-storage-composition-c2-c5-20261206') {
        throw "Expected isolated feature branch; found '$branch'"
    }

    $pythonVersion = (& py -3.12 -c "import platform; print(platform.python_version())").Trim()
    if ($LASTEXITCODE -ne 0 -or -not $pythonVersion.StartsWith('3.12.')) {
        throw "Python 3.12 is required; found '$pythonVersion'"
    }

    $coreSrc = Join-Path $repo '04_Core\src'
    $env:PYTHONPATH = if ([string]::IsNullOrWhiteSpace($oldPythonPath)) {
        $coreSrc
    } else {
        $coreSrc + [IO.Path]::PathSeparator + $oldPythonPath
    }

    Write-Host "HEAD=$head" -ForegroundColor Cyan
    Write-Host "Python=$pythonVersion" -ForegroundColor Cyan

    & py -3.12 -m compileall -q .\04_Core\src\ai_kiwoom_gateway
    if ($LASTEXITCODE -ne 0) { throw 'compileall failed' }

    $testFiles = @(
        '.\08_Tests\integration\test_synthetic_openapi_storage_application.py',
        '.\08_Tests\integration\test_storage_ingestion_host.py',
        '.\08_Tests\integration\test_storage_ingestion_runtime.py',
        '.\08_Tests\integration\test_synthetic_application_composition.py',
        '.\08_Tests\unit\storage\test_source_cursor_checkpoint_atomic.py',
        '.\08_Tests\unit\runtime\test_openapi_futures_runner.py'
    )
    & py -3.12 -m pytest -q $testFiles
    if ($LASTEXITCODE -ne 0) { throw 'Synthetic C2-C5 pytest set failed' }

    $preflightJson = & .\\10_Ops\\scripts\\preflight_storage_ingestion_host.ps1 -RepositoryRoot $repo
    $preflight = $preflightJson | ConvertFrom-Json
    if ([bool]$preflight.config_enabled -or [bool]$preflight.activation_authorized) {
        throw 'Storage Host config must remain disabled and unauthorized'
    }
    if ([string]$preflight.mode -ne 'SYNTHETIC_ONLY') {
        throw 'Storage Host mode must remain SYNTHETIC_ONLY'
    }
    if ([string]$preflight.decision -ne 'DISABLED_PREFLIGHT_ONLY') {
        throw "Storage Host preflight is blocked: $($preflight.errors -join '; ')"
    }

    $statusJson = & .\\10_Ops\\scripts\\status_storage_ingestion_host.ps1 -RepositoryRoot $repo
    $hostStatus = $statusJson | ConvertFrom-Json
    if ([string]$hostStatus.host_lifecycle_state -ne 'NOT_WIRED' -or
        [string]$hostStatus.readiness -ne 'NOT_ESTABLISHED') {
        throw 'Configuration-only Storage Host status must remain NOT_WIRED / NOT_ESTABLISHED'
    }

    & git diff --check b80ea24c6340d07adff87ffcdf4cb891163f62d0 HEAD
    if ($LASTEXITCODE -ne 0) { throw 'git diff --check failed' }

    $status = git status --short
    if ($LASTEXITCODE -ne 0) { throw 'git status failed' }
    if (-not [string]::IsNullOrWhiteSpace(($status -join [Environment]::NewLine))) {
        throw "Worktree is not clean: $($status -join '; ')"
    }

    Write-Host 'C2_C3_C4_C5_SYNTHETIC_VALIDATION_PASS' -ForegroundColor Green
} finally {
    if ($null -eq $oldPythonPath) {
        Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue
    } else {
        $env:PYTHONPATH = $oldPythonPath
    }
    Pop-Location
}
