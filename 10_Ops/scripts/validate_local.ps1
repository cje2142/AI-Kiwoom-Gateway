[CmdletBinding()]
param([ValidateSet("SafeOffline")][string]$Profile = "SafeOffline")
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot "..\.."))
Set-Location $RepoRoot
$RunStamp = Get-Date -Format "yyyyMMdd_HHmmss"
$RunDir = Join-Path $RepoRoot ("runtime_data\validation\local-runner\" + $RunStamp)
New-Item -ItemType Directory -Path $RunDir -Force | Out-Null
$script:Results = New-Object 'System.Collections.Generic.List[object]'
$script:UntrackedPaths = @()
$script:Branch = "UNKNOWN"
$script:Head = "UNKNOWN"
$script:Blocked = $false

function Add-Result {
    param([string]$Name,[string]$Status,[int]$ExitCode,[string]$LogPath,[string]$Detail)
    $script:Results.Add([pscustomobject]@{name=$Name;status=$Status;exit_code=$ExitCode;log=$LogPath;detail=$Detail}) | Out-Null
}
function Add-Skipped {
    param([string]$Name,[string]$Detail)
    Add-Result -Name $Name -Status "SKIP" -ExitCode 0 -LogPath "" -Detail $Detail
    Write-Host ("[SKIP] " + $Name + " - " + $Detail) -ForegroundColor Yellow
}
function Invoke-LoggedCommand {
    param([string]$Name,[string]$Executable,[string[]]$Arguments)
    $safeName = $Name -replace '[^A-Za-z0-9_.-]', '_'
    $logPath = Join-Path $RunDir ($safeName + ".log")
    $status = "FAIL"; $code = 9009; $detail = ""
    try {
        $global:LASTEXITCODE = 0
        & $Executable @Arguments *> $logPath
        $code = [int]$global:LASTEXITCODE
        if ($code -eq 0) { $status = "PASS"; $detail = "Command completed." }
        else { $detail = "Command returned exit code $code." }
    } catch {
        $code = 9009; $detail = $_.Exception.Message
        Add-Content -Path $logPath -Value ([Environment]::NewLine + "RUNNER_EXCEPTION: " + $detail)
    }
    Add-Result -Name $Name -Status $status -ExitCode $code -LogPath $logPath -Detail $detail
    Write-Host ("[" + $status + "] " + $Name + " (exit " + $code + ")")
    if (Test-Path $logPath) { Get-Content -Path $logPath -Tail 20 | ForEach-Object { Write-Host ("  " + $_) } }
    return $status
}
function Write-RunReport {
    $failed = @($script:Results | Where-Object { $_.status -eq "FAIL" })
    $skipped = @($script:Results | Where-Object { $_.status -eq "SKIP" })
    $blocked = @($script:Results | Where-Object { $_.status -eq "BLOCKED" })
    $overall = if ($script:Blocked -or $blocked.Count -gt 0) { "BLOCKED" } elseif ($failed.Count -gt 0) { "FAIL" } elseif ($skipped.Count -gt 0) { "PASS_WITH_SKIPS" } else { "PASS" }
    $jsonPath = Join-Path $RunDir "results.json"
    $script:Results | ConvertTo-Json -Depth 5 | Set-Content -Path $jsonPath -Encoding UTF8
    $lines = New-Object 'System.Collections.Generic.List[string]'
    $lines.Add("# SafeOffline Local Validation")
    $lines.Add("")
    $lines.Add("- Result: **$overall**")
    $lines.Add("- Profile: $Profile")
    $lines.Add("- Timestamp: $RunStamp")
    $lines.Add("- Repository: $RepoRoot")
    $lines.Add("- Branch: $script:Branch")
    $lines.Add("- HEAD: $script:Head")
    $lines.Add("- Log directory: $RunDir")
    $lines.Add("- GitHub Actions: not used")
    $lines.Add("- Live Adapter/Consumer start, login, stock subscription, deployment and orders: not performed")
    $lines.Add("")
    $lines.Add("| Check | Result | Exit | Detail |")
    $lines.Add("|---|---:|---:|---|")
    foreach ($item in $script:Results) {
        $detail = ([string]$item.detail) -replace '\|', '\|' -replace '[\r\n]+', ' '
        $lines.Add("| $($item.name) | $($item.status) | $($item.exit_code) | $detail |")
    }
    $lines.Add("")
    $lines.Add("## Preserved untracked paths")
    if ($script:UntrackedPaths.Count -eq 0) { $lines.Add("- None reported by git status --porcelain.") }
    else { foreach ($path in $script:UntrackedPaths) { $lines.Add("- $path") } }
    $lines.Add("")
    $lines.Add("The runner does not stage, commit, push, reset, clean, stash, delete backups, or modify tracked project files.")
    $summaryPath = Join-Path $RunDir "summary.md"
    $lines | Set-Content -Path $summaryPath -Encoding UTF8
    $color = if ($overall -eq "PASS") { "Green" } elseif ($overall -eq "PASS_WITH_SKIPS") { "Yellow" } else { "Red" }
    Write-Host ""
    Write-Host ("OVERALL: " + $overall) -ForegroundColor $color
    Write-Host ("Summary: " + $summaryPath)
    Write-Host ("Results: " + $jsonPath)
    return $overall
}

Write-Host "AI-Kiwoom-Gateway SafeOffline validation"
Write-Host ("Profile: " + $Profile)
Write-Host ("Repository: " + $RepoRoot)
Write-Host "This runner never starts/restarts the live Gateway or enables OCX subscriptions."

$gitCommand = Get-Command git -ErrorAction SilentlyContinue
$pythonCommand = Get-Command python -ErrorAction SilentlyContinue
$dotnetCommand = Get-Command dotnet -ErrorAction SilentlyContinue

# Prefer this checkout's source package over any stale globally installed copy.
$sourceRoot = Join-Path $RepoRoot "04_Core\src"
$previousPythonPath = $env:PYTHONPATH
if ([string]::IsNullOrWhiteSpace($previousPythonPath)) {
    $env:PYTHONPATH = $sourceRoot
} else {
    $env:PYTHONPATH = $sourceRoot + [IO.Path]::PathSeparator + $previousPythonPath
}
if ($env:OS -ne "Windows_NT") {
    Add-Result -Name "Windows host" -Status "BLOCKED" -ExitCode 2 -LogPath "" -Detail "SafeOffline is designed for Windows PowerShell."
    $script:Blocked = $true
} elseif ($null -eq $gitCommand) {
    Add-Result -Name "Git availability" -Status "BLOCKED" -ExitCode 2 -LogPath "" -Detail "git was not found on PATH."
    $script:Blocked = $true
} else {
    $branchLines = @(& $gitCommand.Source -C $RepoRoot branch --show-current 2>&1)
    $script:Branch = (($branchLines -join [Environment]::NewLine).Trim())
    $headLines = @(& $gitCommand.Source -C $RepoRoot rev-parse HEAD 2>&1)
    $script:Head = (($headLines -join [Environment]::NewLine).Trim())
    $statusLines = @(& $gitCommand.Source -C $RepoRoot status --porcelain 2>&1)
    $script:UntrackedPaths = @($statusLines | Where-Object { $_ -match '^\?\?' } | ForEach-Object { $_.Substring(3) })
    $trackedChanges = @($statusLines | Where-Object { $_ -and $_.Length -ge 2 -and $_.Substring(0,2) -ne "??" })
    if ([string]::IsNullOrWhiteSpace($script:Branch)) {
        Add-Result -Name "Git branch" -Status "BLOCKED" -ExitCode 2 -LogPath "" -Detail "Detached HEAD or branch could not be identified."
        $script:Blocked = $true
    } elseif ($script:Branch -in @("main","master")) {
        Add-Result -Name "Protected branch guard" -Status "BLOCKED" -ExitCode 2 -LogPath "" -Detail "Run from an isolated non-main branch."
        $script:Blocked = $true
    } else {
        Add-Result -Name "Git branch and HEAD" -Status "PASS" -ExitCode 0 -LogPath "" -Detail ("branch=" + $script:Branch + "; HEAD=" + $script:Head)
    }
    if ($trackedChanges.Count -gt 0) {
        Add-Result -Name "Tracked worktree safety" -Status "BLOCKED" -ExitCode 2 -LogPath "" -Detail ("Tracked changes detected; review first. " + ($trackedChanges -join "; "))
        $script:Blocked = $true
    } else {
        Add-Result -Name "Tracked worktree safety" -Status "PASS" -ExitCode 0 -LogPath "" -Detail "No tracked or staged changes detected; untracked paths are preserved and reported."
    }
}
$configPath = Join-Path $RepoRoot "10_Ops\config\ops_config_v0.1.json"
if (-not $script:Blocked) {
    try {
        if (-not (Test-Path $configPath)) { throw "Missing Ops config: $configPath" }
        $cfg = Get-Content -Raw -Path $configPath | ConvertFrom-Json
        if ($cfg.mode -ne "READ_ONLY" -or $cfg.auto_start -ne $false -or $cfg.safety.execution_enabled -ne $false -or $cfg.safety.orders_authorized -ne $false) {
            throw "Expected READ_ONLY, auto_start=false, execution_enabled=false, orders_authorized=false."
        }
        Add-Result -Name "Read-only safety invariants" -Status "PASS" -ExitCode 0 -LogPath "" -Detail "Ops config confirms execution and order paths disabled."
    } catch {
        Add-Result -Name "Read-only safety invariants" -Status "BLOCKED" -ExitCode 2 -LogPath "" -Detail $_.Exception.Message
        $script:Blocked = $true
    }
}
if ($script:Blocked) { [void](Write-RunReport); exit 2 }

if ($null -eq $pythonCommand) {
    Add-Result -Name "Python availability" -Status "BLOCKED" -ExitCode 2 -LogPath "" -Detail "python was not found on PATH."
    $script:Blocked = $true
} else {
    # Static contract checks for the explicit, default-off stock subscription opt-in.
    # Guardrail only; it does not replace behavioral PowerShell tests.
    try {
        $opsConfig = Get-Content -Raw -Path $configPath | ConvertFrom-Json
        $symbolsProperty = $opsConfig.adapter.PSObject.Properties["stock_symbols"]
        if ($null -eq $symbolsProperty -or $symbolsProperty.Value -isnot [System.Array] -or $symbolsProperty.Value.Count -ne 0) {
            throw "adapter.stock_symbols must exist as an empty array by default."
        }
        if ($opsConfig.mode -ne "READ_ONLY" -or $opsConfig.auto_start -ne $false -or $opsConfig.safety.execution_enabled -ne $false -or $opsConfig.safety.orders_authorized -ne $false) {
            throw "Stock opt-in contract changed a read-only safety invariant."
        }
        $launcherPath = Join-Path $RepoRoot "10_Ops\scripts\start_gateway.ps1"
        $launcherText = Get-Content -Raw -Path $launcherPath
        foreach ($requiredPattern in @(
            'PSObject\.Properties\["stock_symbols"\]',
            'must be an array',
            'cannot contain more than 100 symbols',
            '\^\[0-9\]\{6\}\ -Executable $gitCommand.Source -Arguments @("-C",$RepoRoot,"diff","--check"))
    [void](Invoke-LoggedCommand -Name "git_cached_diff_check" -Executable $gitCommand.Source -Arguments @("-C",$RepoRoot,"diff","--cached","--check"))
    $focusedSymbolTest = Join-Path $RepoRoot "08_Tests\unit\ops\test_start_gateway_stock_symbols.py"
    if (Test-Path $focusedSymbolTest) {
        [void](Invoke-LoggedCommand -Name "stock_symbol_launcher_tests" -Executable $pythonCommand.Source -Arguments @("-m","pytest","-q",$focusedSymbolTest))
    } else {
        Add-Skipped -Name "stock_symbol_launcher_tests" -Detail "NOT_VERIFIED: focused launcher test is not tracked in this checkout. The stock opt-in static contract check ran separately; no test file was generated or modified."
    }
    [void](Invoke-LoggedCommand -Name "focused_stock_regression" -Executable $pythonCommand.Source -Arguments @("-m","pytest","-q","08_Tests/integration/test_stock_runtime_ingestion.py","08_Tests/unit/openapi_windows/test_client.py"))
    [void](Invoke-LoggedCommand -Name "full_python_test_suite" -Executable $pythonCommand.Source -Arguments @("-m","pytest","-q","08_Tests"))
    if ($null -eq $dotnetCommand) {
        Add-Skipped -Name "adapter_x86_publish_and_self_test" -Detail "dotnet SDK not found on PATH."
    } else {
        $project = Join-Path $RepoRoot "05_Adapters\kiwoom_openapi_windows\KiwoomOpenApiWindowsAdapter.csproj"
        $adapterOut = Join-Path $RunDir "adapter-publish"
        $adapterObj = Join-Path $RunDir "adapter-obj"
        $adapterBin = Join-Path $RunDir "adapter-bin"
        New-Item -ItemType Directory -Path $adapterOut,$adapterObj,$adapterBin -Force | Out-Null
        # Isolate both intermediates and default build outputs. -o alone only redirects publish output;
        # MSBuild may otherwise write apphost/exe under the project's shared bin directory.
        $publishArgs = @("publish",$project,"-c","Release","-r","win-x86","--self-contained","true","-o",$adapterOut,"-p:BaseIntermediateOutputPath=$adapterObj\","-p:MSBuildProjectExtensionsPath=$adapterObj\","-p:BaseOutputPath=$adapterBin\","-p:OutputPath=$adapterBin\Release\")
        $publishStatus = Invoke-LoggedCommand -Name "adapter_x86_isolated_publish" -Executable $dotnetCommand.Source -Arguments $publishArgs
        $selfTestExe = Join-Path $adapterOut "AI.Kiwoom.OpenApi.WindowsAdapter.exe"
        if ($publishStatus -eq "PASS" -and (Test-Path $selfTestExe)) {
            [void](Invoke-LoggedCommand -Name "adapter_structural_self_test" -Executable $selfTestExe -Arguments @("--self-test"))
        } elseif ($publishStatus -eq "PASS") {
            Add-Result -Name "adapter_structural_self_test" -Status "FAIL" -ExitCode 2 -LogPath "" -Detail "Publish passed but expected self-test executable was not found."
        } else {
            Add-Skipped -Name "adapter_structural_self_test" -Detail "Isolated publish did not pass; self-test was not run."
        }
    }
}
$overallResult = Write-RunReport
if ($overallResult -eq "BLOCKED") { exit 2 }
if ($overallResult -eq "FAIL") { exit 1 }
exit 0
,
            'Duplicate stock symbol',
            '\$stockSymbols\.Count -gt 0',
            '"--stock-symbols"',
            'request_login_on_start',
            '\$NoLoginRequest',
            '127\.0\.0\.1'
        )) {
            if ($launcherText -notmatch $requiredPattern) {
                throw "Stock opt-in launcher contract pattern missing: $requiredPattern"
            }
        }
        Add-Result -Name "stock_optin_static_contract" -Status "PASS" -ExitCode 0 -LogPath "" -Detail "Default-empty symbols, validation gates, conditional flag, login-independence hooks, localhost pattern, and read-only safety flags are present."
    } catch {
        Add-Result -Name "stock_optin_static_contract" -Status "FAIL" -ExitCode 1 -LogPath "" -Detail $_.Exception.Message
        Write-Host ("[FAIL] stock_optin_static_contract - " + $_.Exception.Message)
    }

    [void](Invoke-LoggedCommand -Name "git_diff_check" -Executable $gitCommand.Source -Arguments @("-C",$RepoRoot,"diff","--check"))
    [void](Invoke-LoggedCommand -Name "git_cached_diff_check" -Executable $gitCommand.Source -Arguments @("-C",$RepoRoot,"diff","--cached","--check"))
    $focusedSymbolTest = Join-Path $RepoRoot "08_Tests\unit\ops\test_start_gateway_stock_symbols.py"
    if (Test-Path $focusedSymbolTest) {
        [void](Invoke-LoggedCommand -Name "stock_symbol_launcher_tests" -Executable $pythonCommand.Source -Arguments @("-m","pytest","-q",$focusedSymbolTest))
    } else {
        Add-Skipped -Name "stock_symbol_launcher_tests" -Detail "NOT_VERIFIED: focused launcher test is not tracked in this checkout. The stock opt-in static contract check ran separately; no test file was generated or modified."
    }
    [void](Invoke-LoggedCommand -Name "focused_stock_regression" -Executable $pythonCommand.Source -Arguments @("-m","pytest","-q","08_Tests/integration/test_stock_runtime_ingestion.py","08_Tests/unit/openapi_windows/test_client.py"))
    [void](Invoke-LoggedCommand -Name "full_python_test_suite" -Executable $pythonCommand.Source -Arguments @("-m","pytest","-q","08_Tests"))
    if ($null -eq $dotnetCommand) {
        Add-Skipped -Name "adapter_x86_publish_and_self_test" -Detail "dotnet SDK not found on PATH."
    } else {
        $project = Join-Path $RepoRoot "05_Adapters\kiwoom_openapi_windows\KiwoomOpenApiWindowsAdapter.csproj"
        $adapterOut = Join-Path $RunDir "adapter-publish"
        $adapterObj = Join-Path $RunDir "adapter-obj"
        $adapterBin = Join-Path $RunDir "adapter-bin"
        New-Item -ItemType Directory -Path $adapterOut,$adapterObj,$adapterBin -Force | Out-Null
        # Isolate both intermediates and default build outputs. -o alone only redirects publish output;
        # MSBuild may otherwise write apphost/exe under the project's shared bin directory.
        $publishArgs = @("publish",$project,"-c","Release","-r","win-x86","--self-contained","true","-o",$adapterOut,"-p:BaseIntermediateOutputPath=$adapterObj\","-p:MSBuildProjectExtensionsPath=$adapterObj\","-p:BaseOutputPath=$adapterBin\","-p:OutputPath=$adapterBin\Release\")
        $publishStatus = Invoke-LoggedCommand -Name "adapter_x86_isolated_publish" -Executable $dotnetCommand.Source -Arguments $publishArgs
        $selfTestExe = Join-Path $adapterOut "AI.Kiwoom.OpenApi.WindowsAdapter.exe"
        if ($publishStatus -eq "PASS" -and (Test-Path $selfTestExe)) {
            [void](Invoke-LoggedCommand -Name "adapter_structural_self_test" -Executable $selfTestExe -Arguments @("--self-test"))
        } elseif ($publishStatus -eq "PASS") {
            Add-Result -Name "adapter_structural_self_test" -Status "FAIL" -ExitCode 2 -LogPath "" -Detail "Publish passed but expected self-test executable was not found."
        } else {
            Add-Skipped -Name "adapter_structural_self_test" -Detail "Isolated publish did not pass; self-test was not run."
        }
    }
}
$overallResult = Write-RunReport
if ($overallResult -eq "BLOCKED") { exit 2 }
if ($overallResult -eq "FAIL") { exit 1 }
exit 0
