# This batch is intentionally narrower than validate_local.ps1:
# it does not run the full test suite, publish the Adapter, touch runtime state,
# or call any live HTTP/REST/WebSocket/process-control entrypoint.
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot "..\.."))
$ExpectedBranch = "draft/issue22-stock-optin-guard-20261023"
$ExpectedHead = "88dd3451d3216036e7cad4cb92578f506acd91b2"
$OfficialConfig = Join-Path $RepoRoot "10_Ops\config\ops_config_v0.1.json"
$MainConfigBlob = "b285cd9077bd4435a627eb8cdad07ad77c58c061"
$RunStamp = Get-Date -Format "yyyyMMdd_HHmmss_fff"
$OutDir = Join-Path $RepoRoot ("runtime_data\validation\issue22-stock-guard-offline\" + $RunStamp)
$Results = New-Object 'System.Collections.Generic.List[object]'

function Add-Check([string]$Name,[string]$Status,[string]$Detail) {
    $Results.Add([pscustomobject]@{name=$Name;status=$Status;detail=$Detail}) | Out-Null
    Write-Host ("[" + $Status + "] " + $Name + " - " + $Detail)
}
function Invoke-Logged([string]$Name,[string]$Exe,[string[]]$Args) {
    $log = Join-Path $OutDir ($Name + ".log")
    $oldPath = $env:PYTHONPATH
    $hadPath = Test-Path Env:PYTHONPATH
    try {
        $global:LASTEXITCODE = 0
        & $Exe @Args *> $log
        $code = [int]$global:LASTEXITCODE
        $status = if ($code -eq 0) { "PASS" } else { "FAIL" }
        Add-Check $Name $status ("exit=" + $code + "; log=" + $log)
        if ($code -ne 0) { Get-Content $log -Tail 40 | ForEach-Object { Write-Host $_ } }
        return $code
    } catch {
        Add-Check $Name "FAIL" ("exception type=" + $_.Exception.GetType().Name + "; log=" + $log)
        return 9009
    } finally {
        if ($hadPath) { $env:PYTHONPATH = $oldPath }
        else { Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue }
    }
}

Write-Host "Issue #22 stock guard offline validation only"
Write-Host ("Repo: " + $RepoRoot)
Write-Host "This script DOES NOT invoke Gateway Ops actions or contact broker/provider endpoints."

$git = Get-Command git -ErrorAction Stop
$python = Get-Command python -ErrorAction Stop
$branch = (& $git.Source -C $RepoRoot branch --show-current).Trim()
$head = (& $git.Source -C $RepoRoot rev-parse HEAD).Trim()
$status = @(& $git.Source -C $RepoRoot status --porcelain)
$tracked = @($status | Where-Object { $_ -and $_.Substring(0,2) -ne "??" })
$untracked = @($status | Where-Object { $_ -match '^\?\?' })

$block = $false
if ($branch -ne $ExpectedBranch) {
    Add-Check "branch_pin" "BLOCKED" ("expected=" + $ExpectedBranch + "; actual=" + $branch)
    $block = $true
} else { Add-Check "branch_pin" "PASS" $branch }
if ($head -ne $ExpectedHead) {
    Add-Check "head_pin" "BLOCKED" ("expected=" + $ExpectedHead + "; actual=" + $head)
    $block = $true
} else { Add-Check "head_pin" "PASS" $head }
if ($tracked.Count -gt 0) {
    Add-Check "tracked_worktree" "BLOCKED" ("tracked/staged edits found: " + ($tracked -join ", "))
    $block = $true
} else { Add-Check "tracked_worktree" "PASS" "No tracked/staged changes; untracked paths will be preserved." }
if ($env:OS -ne "Windows_NT") {
    Add-Check "windows_host" "BLOCKED" "Requires Windows PowerShell host."
    $block = $true
} else { Add-Check "windows_host" "PASS" "Windows host." }

if ($block) {
    Write-Host "OVERALL: BLOCKED — no tests executed."
    exit 2
}

New-Item -ItemType Directory -Path $OutDir -ErrorAction Stop | Out-Null
$config = Get-Content -Raw $OfficialConfig | ConvertFrom-Json
$configHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $OfficialConfig).Hash.ToLowerInvariant()
if ($config.adapter.stock_symbols.Count -ne 0 -or
    $config.consumer.market_capture.enabled -ne $false -or
    $config.mode -ne "READ_ONLY" -or
    $config.openapi_login -ne "MANUAL_INTERACTIVE" -or
    $config.auto_start -ne $false -or
    $config.safety.execution_enabled -ne $false -or
    $config.safety.orders_authorized -ne $false -or
    $config.adapter.bind_host -ne "127.0.0.1" -or
    $config.consumer.bind_host -ne "127.0.0.1") {
    Add-Check "official_safety_invariants" "FAIL" "One or more official safety values differ."
    Write-Host "OVERALL: FAIL"
    exit 1
}
Add-Check "official_safety_invariants" "PASS" ("sha256=" + $configHash + "; stock_symbols empty; market capture off; READ_ONLY; execution/orders false; localhost only.")
Add-Check "main_config_blob_baseline" "INFO" ("Expected GitHub main config blob: " + $MainConfigBlob + "; local config hash is reported separately and is not a Git blob SHA.")

$diffCode = Invoke-Logged "git_diff_check" $git.Source @("-C",$RepoRoot,"diff","--check")
$focusedCode = Invoke-Logged "stock_policy_tests" $python.Source @("-m","pytest","-q","08_Tests/unit/ops/test_issue22_stock_probe_policy.py")
$launcherCode = Invoke-Logged "stock_launcher_regression" $python.Source @("-m","pytest","-q","08_Tests/unit/ops/test_start_gateway_stock_symbols.py")

$staticFailures = New-Object 'System.Collections.Generic.List[string]'
$required = @{
  "10_Ops\scripts\shared_gateway_state.ps1" = @(
    '/stocks/realtime/status','stock_realtime = $stockStatus','BLOCKED_NEEDS_APPROVED_LIFECYCLE_WINDOW',
    'PROTECTED_CHECKPOINT_ACTIVE_OR_UNKNOWN','Set-Content','Write-OpsLog'
  )
  "10_Ops\scripts/shared_gateway_guard.ps1" = @(
    'SHARED_STATE_INCOMPLETE_BLOCKED','PROTECTED_CHECKPOINT_ACTIVE_OR_UNKNOWN',
    'HEALTHY_SHARED_SESSION_REUSE_REQUIRED'
  )
  "10_Ops\scripts/controlled_gateway_action.ps1" = @(
    'PROTECTED_CHECKPOINT_ACTIVE_OR_UNKNOWN','HEALTHY_SHARED_SESSION_REUSE_REQUIRED',
    'Stop-Process','Start-Process'
  )
}
foreach ($rel in $required.Keys) {
    $source = Get-Content -Raw (Join-Path $RepoRoot $rel)
    foreach ($needle in $required[$rel]) {
        if (-not $source.Contains($needle)) { $staticFailures.Add($rel + " missing marker: " + $needle) }
    }
}
if ($staticFailures.Count -eq 0) { Add-Check "ops_guard_static_contract" "PASS" "Required stock/checkpoint/lifecycle markers present." }
else { Add-Check "ops_guard_static_contract" "FAIL" ($staticFailures -join "; ") }

# This final check is read-only local provenance. It prints no full command line
# or environment; only PID, process name and whether the source path is resolved.
try {
    foreach ($port in @(18765,18766)) {
        $connections = @(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
        if ($connections.Count -eq 0) {
            Add-Check ("listener_" + $port) "INFO" "No TCP listener reported."
        } else {
            $ids = @($connections | Select-Object -ExpandProperty OwningProcess -Unique)
            foreach ($pidValue in $ids) {
                $p = Get-CimInstance Win32_Process -Filter ("ProcessId = " + [int]$pidValue) -ErrorAction SilentlyContinue
                $name = if ($null -ne $p) { [IO.Path]::GetFileName([string]$p.ExecutablePath) } else { "UNKNOWN" }
                $sourceFound = ($null -ne $p -and -not [string]::IsNullOrWhiteSpace([string]$p.ExecutablePath))
                Add-Check ("listener_" + $port + "_pid_" + $pidValue) "INFO" ("process=" + $name + "; executable_path_resolved=" + $sourceFound + "; command_line_suppressed.")
            }
        }
    }
} catch {
    Add-Check "listener_provenance" "INFO" ("Unavailable; error type=" + $_.Exception.GetType().Name)
}

$failures = @($Results | Where-Object { $_.status -eq "FAIL" })
$blocks = @($Results | Where-Object { $_.status -eq "BLOCKED" })
$overall = if ($blocks.Count -gt 0) { "BLOCKED" } elseif ($failures.Count -gt 0) { "FAIL" } else { "PASS" }
$summary = Join-Path $OutDir "summary.json"
$Results | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $summary -Encoding UTF8
Write-Host ("SUMMARY_FILE=" + $summary)
Write-Host ("BRANCH=" + $branch)
Write-Host ("HEAD=" + $head)
Write-Host ("OFFICIAL_CONFIG_SHA256=" + $configHash)
Write-Host ("UNTRACKED_COUNT=" + $untracked.Count)
Write-Host ("OVERALL=" + $overall)
if ($overall -eq "BLOCKED") { exit 2 }
if ($overall -eq "FAIL") { exit 1 }
exit 0
