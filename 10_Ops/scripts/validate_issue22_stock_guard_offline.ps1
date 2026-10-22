# Offline-only validator. Does not invoke Gateway Ops actions or broker/provider APIs.
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$RepoRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot "..\.."))
$ExpectedBranch = "draft/issue22-stock-optin-guard-20261023"
$ExpectedMainConfigBlob = "b285cd9077bd4435a627eb8cdad07ad77c58c061"
$ExpectedBlobs = @{
    "10_Ops/scripts/shared_gateway_state.ps1" = "751bed2e915c6c2b87db0632ac90c06900906ba6"
    "10_Ops/scripts/shared_gateway_guard.ps1" = "910a0be8e5205bb685a737c0b52169e756fff4e0"
    "10_Ops/scripts/controlled_gateway_action.ps1" = "6a0a6ed1b31c133a5b3b2b5cfc2afa1b96d8c6b4"
    "10_Ops/scripts/issue22_stock_probe_policy.ps1" = "530165f9e98f1a07266ccc64a89d8adbf4455a1c"
    "08_Tests/unit/ops/test_issue22_stock_probe_policy.py" = "5bbb2d94fced5ad881674f9c2d5d595b3688bdb0"
    "08_Tests/unit/ops/test_start_gateway_stock_symbols.py" = "77f7975fc699b95770964519709d066dfa1eecc8"
}
$OfficialConfig = Join-Path $RepoRoot "10_Ops\config\ops_config_v0.1.json"
$OutDir = Join-Path $RepoRoot ("runtime_data\validation\issue22-stock-guard-offline\" + (Get-Date -Format "yyyyMMdd_HHmmss_fff"))
$Results = New-Object 'System.Collections.Generic.List[object]'

function Add-Check([string]$Name,[string]$Status,[string]$Detail) {
    $Results.Add([pscustomobject]@{ name=$Name; status=$Status; detail=$Detail }) | Out-Null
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
        if ($code -ne 0) { Get-Content $log -Tail 35 | ForEach-Object { Write-Host $_ } }
        return $code
    } catch {
        Add-Check $Name "FAIL" ("exception_type=" + $_.Exception.GetType().Name + "; log=" + $log)
        return 9009
    } finally {
        if ($hadPath) { $env:PYTHONPATH = $oldPath }
        else { Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue }
    }
}

Write-Host "Issue #22 stock guard grouped offline validation"
Write-Host ("Repository: " + $RepoRoot)
Write-Host "No Gateway lifecycle action, broker/provider API call, or live subscription will be invoked."
$git = Get-Command git -ErrorAction Stop
$python = Get-Command python -ErrorAction Stop
$branch = (& $git.Source -C $RepoRoot branch --show-current).Trim()
$head = (& $git.Source -C $RepoRoot rev-parse HEAD).Trim()
$statusLines = @(& $git.Source -C $RepoRoot status --porcelain)
$tracked = @($statusLines | Where-Object { $_ -and $_.Substring(0,2) -ne "??" })
$untracked = @($statusLines | Where-Object { $_ -match '^\?\?' })
$blocked = $false

if ($branch -ne $ExpectedBranch) { Add-Check "branch_pin" "BLOCKED" ("expected=" + $ExpectedBranch + "; actual=" + $branch); $blocked=$true }
else { Add-Check "branch_pin" "PASS" $branch }
if ([string]::IsNullOrWhiteSpace($head)) { Add-Check "head_present" "BLOCKED" "HEAD could not be resolved."; $blocked=$true }
else { Add-Check "head_present" "INFO" $head }
if ($tracked.Count -gt 0) { Add-Check "tracked_worktree" "BLOCKED" ("tracked/staged edits found: " + ($tracked -join ", ")); $blocked=$true }
else { Add-Check "tracked_worktree" "PASS" "No tracked/staged edits; untracked files will be preserved." }
if ($env:OS -ne "Windows_NT") { Add-Check "windows_host" "BLOCKED" "Windows host required."; $blocked=$true }
else { Add-Check "windows_host" "PASS" "Windows host." }
if ($blocked) { Write-Host "OVERALL=BLOCKED; no tests executed."; exit 2 }

New-Item -ItemType Directory -Path $OutDir -ErrorAction Stop | Out-Null
$config = Get-Content -Raw -LiteralPath $OfficialConfig | ConvertFrom-Json
$configHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $OfficialConfig).Hash.ToLowerInvariant()
$configSafe = (
    @($config.adapter.stock_symbols).Count -eq 0 -and
    $config.consumer.market_capture.enabled -eq $false -and
    $config.mode -eq "READ_ONLY" -and
    $config.openapi_login -eq "MANUAL_INTERACTIVE" -and
    $config.auto_start -eq $false -and
    $config.safety.execution_enabled -eq $false -and
    $config.safety.orders_authorized -eq $false -and
    $config.adapter.bind_host -eq "127.0.0.1" -and
    $config.consumer.bind_host -eq "127.0.0.1"
)
if ($configSafe) { Add-Check "official_safety_invariants" "PASS" ("sha256=" + $configHash + "; stock/market capture off; read-only/manual login intact.") }
else { Add-Check "official_safety_invariants" "FAIL" "Official Ops config safety values differ." }

$diffExit = Invoke-Logged "git_diff_check" $git.Source @("-C",$RepoRoot,"diff","--check")
$policyExit = Invoke-Logged "stock_probe_policy_tests" $python.Source @("-m","pytest","-q","08_Tests/unit/ops/test_issue22_stock_probe_policy.py")
$launcherExit = Invoke-Logged "stock_launcher_regression" $python.Source @("-m","pytest","-q","08_Tests/unit/ops/test_start_gateway_stock_symbols.py")

$staticErrors = New-Object 'System.Collections.Generic.List[string]'
$required = @{
    "10_Ops\scripts\shared_gateway_state.ps1" = @('/stocks/realtime/status','stock_realtime = $stockStatus','BLOCKED_NEEDS_APPROVED_LIFECYCLE_WINDOW','PROTECTED_CHECKPOINT_ACTIVE_OR_UNKNOWN','Set-Content','Write-OpsLog')
    "10_Ops\scripts\shared_gateway_guard.ps1" = @('SHARED_STATE_INCOMPLETE_BLOCKED','PROTECTED_CHECKPOINT_ACTIVE_OR_UNKNOWN','HEALTHY_SHARED_SESSION_REUSE_REQUIRED')
    "10_Ops\scripts\controlled_gateway_action.ps1" = @('PROTECTED_CHECKPOINT_ACTIVE_OR_UNKNOWN','HEALTHY_SHARED_SESSION_REUSE_REQUIRED','Stop-Process','Start-Process')
}
foreach ($relativePath in $required.Keys) {
    $source = Get-Content -Raw -LiteralPath (Join-Path $RepoRoot $relativePath)
    foreach ($needle in $required[$relativePath]) {
        if (-not $source.Contains($needle)) { $staticErrors.Add($relativePath + " missing: " + $needle) }
    }
}
if ($staticErrors.Count -eq 0) { Add-Check "ops_guard_static_contract" "PASS" "Required markers present." }
else { Add-Check "ops_guard_static_contract" "FAIL" ($staticErrors -join "; ") }

$configBlob = (& $git.Source -C $RepoRoot rev-parse "HEAD:10_Ops/config/ops_config_v0.1.json").Trim()
if ($configBlob -eq $ExpectedMainConfigBlob) { Add-Check "official_config_blob_pin" "PASS" $configBlob }
else { Add-Check "official_config_blob_pin" "FAIL" ("expected=" + $ExpectedMainConfigBlob + "; actual=" + $configBlob) }

foreach ($relativePath in $ExpectedBlobs.Keys) {
    $expectedBlob = [string]$ExpectedBlobs[$relativePath]
    $actualBlob = (& $git.Source -C $RepoRoot hash-object $relativePath).Trim()
    if ($actualBlob -eq $expectedBlob) {
        Add-Check ("source_blob_" + ($relativePath -replace '[^A-Za-z0-9]','_')) "PASS" $actualBlob
    } else {
        Add-Check ("source_blob_" + ($relativePath -replace '[^A-Za-z0-9]','_')) "FAIL" ("expected=" + $expectedBlob + "; actual=" + $actualBlob)
    }
}

# Read-only listener metadata only; suppress command lines and environment.
foreach ($port in @(18765,18766)) {
    try {
        $listeners = @(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
        if ($listeners.Count -eq 0) { Add-Check ("listener_" + $port) "INFO" "No listener reported." }
        else {
            foreach ($pidValue in @($listeners | Select-Object -ExpandProperty OwningProcess -Unique)) {
                $proc = Get-CimInstance Win32_Process -Filter ("ProcessId = " + [int]$pidValue) -ErrorAction SilentlyContinue
                $exeName = if ($null -ne $proc) { [IO.Path]::GetFileName([string]$proc.ExecutablePath) } else { "UNKNOWN" }
                Add-Check ("listener_" + $port + "_pid_" + $pidValue) "INFO" ("executable=" + $exeName + "; command line suppressed; no process control.")
            }
        }
    } catch { Add-Check ("listener_" + $port) "INFO" ("unavailable; error type=" + $_.Exception.GetType().Name) }
}

$failed = @($Results | Where-Object { $_.status -eq "FAIL" })
$blockedRows = @($Results | Where-Object { $_.status -eq "BLOCKED" })
$overall = if ($blockedRows.Count -gt 0) { "BLOCKED" } elseif ($failed.Count -gt 0 -or $diffExit -ne 0 -or $policyExit -ne 0 -or $launcherExit -ne 0) { "FAIL" } else { "PASS" }
$summaryPath = Join-Path $OutDir "summary.json"
$Results | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $summaryPath -Encoding UTF8
Write-Host ("SUMMARY_FILE=" + $summaryPath)
Write-Host ("BRANCH=" + $branch)
Write-Host ("HEAD=" + $head)
Write-Host ("OFFICIAL_CONFIG_SHA256=" + $configHash)
Write-Host ("OFFICIAL_CONFIG_GIT_BLOB=" + $configBlob)
Write-Host ("UNTRACKED_COUNT=" + $untracked.Count)
Write-Host ("OVERALL=" + $overall)
if ($overall -eq "BLOCKED") { exit 2 }
if ($overall -eq "FAIL") { exit 1 }
exit 0
