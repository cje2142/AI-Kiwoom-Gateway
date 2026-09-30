param(
    [switch]$Json,
    [switch]$Persist
)

. (Join-Path $PSScriptRoot "Ops.Common.ps1")

$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
$paths = Initialize-OpsRuntime $repo $config
Assert-OpsSafety $repo $config

function Invoke-JsonScript {
    param([string]$ScriptPath, [string[]]$ExtraArgs = @())
    $args = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $ScriptPath, "-Json") + $ExtraArgs
    $text = & powershell.exe @args
    $exit = $LASTEXITCODE
    $obj = $null
    try { $obj = ($text | Out-String) | ConvertFrom-Json } catch { }
    return [pscustomobject]@{ ExitCode = $exit; Body = $obj; Raw = $text }
}

$statusRun = Invoke-JsonScript (Join-Path $PSScriptRoot "status_gateway.ps1")
if ($statusRun.ExitCode -notin @(0,1,2) -or $null -eq $statusRun.Body) {
    throw "status_gateway readiness collection failed"
}
$status = $statusRun.Body

$securityRun = Invoke-JsonScript (Join-Path $PSScriptRoot "audit_security.ps1") @("-NoPersist")
if ($securityRun.ExitCode -ne 0 -or $null -eq $securityRun.Body) {
    throw "security audit readiness collection failed"
}

$remotePolicyRun = Invoke-JsonScript (Join-Path $PSScriptRoot "validate_remote_transport_policy.ps1")
if ($remotePolicyRun.ExitCode -ne 0 -or $null -eq $remotePolicyRun.Body) {
    throw "remote transport policy readiness collection failed"
}

$integrityRun = Invoke-JsonScript (Join-Path $PSScriptRoot "validate_ops_integrity.ps1")
if ($integrityRun.ExitCode -ne 0 -or $null -eq $integrityRun.Body) {
    throw "ops integrity readiness collection failed"
}

$retentionConfigPath = Join-Path $repo "10_Ops\config\retention_archive_policy_v0.1.json"
$retentionPolicy = Get-Content -Raw $retentionConfigPath | ConvertFrom-Json

$gitHead = (& git -C $repo rev-parse HEAD).Trim()
$branch = (& git -C $repo branch --show-current).Trim()
$dirty = @(& git -C $repo status --porcelain)

$coreChecks = [ordered]@{
    repo_clean = ($dirty.Count -eq 0)
    branch_main = ($branch -eq "main")
    read_only_mode = ([string]$config.mode -eq "READ_ONLY")
    auto_start_disabled = ($config.auto_start -eq $false)
    manual_openapi_login = ([string]$config.openapi_login -eq "MANUAL_INTERACTIVE")
    execution_disabled = ($config.safety.execution_enabled -eq $false)
    orders_unauthorized = ($config.safety.orders_authorized -eq $false)
    auto_recovery_disabled = ($config.monitor.auto_recovery_enabled -eq $false)
    retention_seven_days = ([int]$config.runtime.retention_days -eq 7)
    retention_apply_disabled = ($config.runtime.retention_apply_enabled -eq $false)
    gateway_stopped = ([string]$status.overall -eq "STOPPED")
    rest_credentials_absent = ($status.rest.credential_env_present -eq $false)
    security_audit_pass = ([string]$securityRun.Body.verdict -eq "PASS")
    remote_transport_policy_pass = ([string]$remotePolicyRun.Body.verdict -eq "PASS")
    ops_integrity_pass = ([string]$integrityRun.Body.verdict -eq "PASS")
    remote_transport_disabled = ($remotePolicyRun.Body.enabled -eq $false)
    external_listener_disabled = ($remotePolicyRun.Body.external_listener_enabled -eq $false)
    validation_auto_delete_blocked = ($retentionPolicy.validation_automatic_deletion_allowed -eq $false)
    archive_inventory_only = ([string]$retentionPolicy.validation_archive_mode -eq "INVENTORY_ONLY")
    archive_transport_unconfigured = ($retentionPolicy.archive_transport_configured -eq $false)
    archive_destination_unconfigured = ($retentionPolicy.archive_destination_configured -eq $false)
}

$failedCore = @($coreChecks.GetEnumerator() | Where-Object { -not [bool]$_.Value } | ForEach-Object { $_.Key })

$requiredFiles = @(
    "01_Docs\OPS_RUNBOOK_v0.1.md",
    "01_Docs\REMOTE_MONITORING_CONTRACT_v0.1.md",
    "01_Docs\REMOTE_TRANSPORT_SECURITY_v0.1.md",
    "01_Docs\RETENTION_ARCHIVE_POLICY_v0.1.md",
    "09_Validation\OPS_REBOOT_CONTINUITY_2026-09-30.md",
    "09_Validation\OPS_LIVE_CALLBACK_GATE_PREP_2026-09-30.md",
    "09_Validation\OPS_OPENAPI_CONTINUITY_OBSERVER_PREP_2026-09-30.md",
    "09_Validation\OPS_REMOTE_MONITORING_RUNBOOK_2026-09-30.md",
    "09_Validation\OPS_REMOTE_TRANSPORT_SECURITY_2026-09-30.md",
    "09_Validation\OPS_RETENTION_ARCHIVE_POLICY_2026-09-30.md",
    "09_Validation\OPS_STABLE_OPERATIONS_READINESS_2026-09-30.md",
    "09_Validation\OPS_OPERATION_CHECKLIST_2026-09-30.md",
    "09_Validation\OPS_DAILY_OPEN_REPORT_2026-09-30.md",
    "09_Validation\OPS_DAILY_CLOSE_REPORT_2026-09-30.md",
    "09_Validation\OPS_INTEGRITY_BASELINE_2026-09-30.md"
)
$missingFiles = @($requiredFiles | Where-Object { -not (Test-Path (Join-Path $repo $_)) })

$externalEvidence = [ordered]@{
    post_reboot_live_trade_orderbook_callback = "PENDING_ACTIVE_MARKET"
    external_broker_network_disconnect_reconnect = "PENDING_REAL_OR_CONTROLLED_EVENT"
    market_control_classification_live_evidence = "PENDING_SUPPORTED_SOURCE_EVENT"
}

$coreReady = ($failedCore.Count -eq 0 -and $missingFiles.Count -eq 0)
$overall = if ($coreReady) { "CORE_STABLE_OPERATIONS_READY" } else { "REVIEW_REQUIRED" }

$result = [ordered]@{
    schema_version = "0.1"
    generated_at_utc = [DateTimeOffset]::UtcNow.ToString("o")
    verdict = $overall
    core_ready = $coreReady
    git = [ordered]@{
        head = $gitHead
        branch = $branch
        dirty_file_count = $dirty.Count
    }
    gateway_overall = [string]$status.overall
    core_checks = $coreChecks
    failed_core_checks = $failedCore
    required_evidence_files_missing = $missingFiles
    external_evidence = $externalEvidence
    external_evidence_blocks_core_ready = $false
    automatic_recovery_enabled = $false
    retention_apply_enabled = $false
    remote_transport_enabled = $false
    execution_enabled = $false
    orders_authorized = $false
}

if ($Persist) {
    $stateDir = Join-Path $paths.Root "state"
    if (-not (Test-Path $stateDir)) { New-Item -ItemType Directory -Path $stateDir -Force | Out-Null }
    $out = Join-Path $stateDir "stable_ops_readiness.json"
    $result | ConvertTo-Json -Depth 10 | Set-Content $out -Encoding UTF8
    Write-OpsLog $paths ("STABLE_OPS_READINESS verdict=" + $overall +
        " failed_core=" + $failedCore.Count +
        " missing_files=" + $missingFiles.Count)
}

if ($Json) {
    $result | ConvertTo-Json -Depth 10
} else {
    Write-Host "AI-Kiwoom-Gateway Stable Operations Readiness"
    Write-Host ("Verdict       : " + $overall)
    Write-Host ("Core ready    : " + $coreReady)
    Write-Host ("Failed core   : " + $failedCore.Count)
    Write-Host ("Missing files : " + $missingFiles.Count)
    Write-Host "External evidence:"
    foreach ($entry in $externalEvidence.GetEnumerator()) {
        Write-Host ("  " + $entry.Key + " = " + $entry.Value)
    }
}
if ($coreReady) { exit 0 }
exit 1
