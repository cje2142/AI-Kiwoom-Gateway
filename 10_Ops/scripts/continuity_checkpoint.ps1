param(
    [ValidateSet("PRE","POST")][string]$Phase = "PRE",
    [string]$BaselinePath = "",
    [switch]$RequireBootChange,
    [switch]$RequireDateChange,
    [switch]$Json
)

. (Join-Path $PSScriptRoot "Ops.Common.ps1")

$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
$paths = Initialize-OpsRuntime $repo $config
Assert-OpsSafety $repo $config

$checkpointRoot = Join-Path $paths.Root "continuity_checkpoints"
if (-not (Test-Path $checkpointRoot)) {
    New-Item -ItemType Directory -Path $checkpointRoot -Force | Out-Null
}

$statusText = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "status_gateway.ps1") -Json
$statusExitCode = $LASTEXITCODE
if ($statusExitCode -notin @(0,1,2)) {
    throw "status_gateway JSON collection failed"
}
$status = ($statusText | Out-String) | ConvertFrom-Json

$os = Get-CimInstance Win32_OperatingSystem
$bootTime = [DateTimeOffset]$os.LastBootUpTime
$head = (& git -C $repo rev-parse HEAD).Trim()
$branch = (& git -C $repo rev-parse --abbrev-ref HEAD).Trim()
$dirtyCount = @(& git -C $repo status --porcelain).Count

$ports = [ordered]@{}
foreach ($port in @([int]$config.adapter.port, [int]$config.consumer.port)) {
    $listener = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue |
        Select-Object -First 1
    $ports[[string]$port] = ($null -ne $listener)
}

$credentialPresence = [ordered]@{}
foreach ($scope in @("Process","User","Machine")) {
    foreach ($name in @("KIWOOM_APP_KEY","KIWOOM_APP_SECRET")) {
        $credentialPresence[($scope.ToLowerInvariant()+"_"+$name.ToLowerInvariant())] =
            -not [string]::IsNullOrWhiteSpace(
                [Environment]::GetEnvironmentVariable($name,$scope)
            )
    }
}
$credentialPresenceCount = @(
    $credentialPresence.GetEnumerator() | Where-Object { [bool]$_.Value }
).Count

$dataRoot = Join-Path $repo ([string]$config.runtime.data_root)
$validationRoot = Join-Path $dataRoot "validation"
$validationFiles = @(
    Get-ChildItem $validationRoot -File -Recurse -ErrorAction SilentlyContinue
)
$rawFiles = @(
    Get-ChildItem (Join-Path $dataRoot "raw") -File -Recurse -ErrorAction SilentlyContinue
)

$snapshot = [ordered]@{
    schema_version = "0.1"
    phase = $Phase
    captured_at_utc = [DateTimeOffset]::UtcNow.ToString("o")
    captured_local_date = (Get-Date -Format "yyyy-MM-dd")
    boot_time_utc = $bootTime.ToUniversalTime().ToString("o")
    repo_head = $head
    repo_branch = $branch
    repo_dirty_file_count = $dirtyCount
    gateway = [ordered]@{
        overall = [string]$status.overall
        status_exit_code = [int]$statusExitCode
        adapter_process = [string]$status.adapter.process_state
        consumer_process = [string]$status.consumer.process_state
        execution_enabled = [bool]$status.safety.execution_enabled
        orders_authorized = [bool]$status.safety.orders_authorized
    }
    ports_listening = $ports
    safety_config = [ordered]@{
        mode = [string]$config.mode
        auto_start = [bool]$config.auto_start
        openapi_login = [string]$config.openapi_login
        execution_enabled = [bool]$config.safety.execution_enabled
        orders_authorized = [bool]$config.safety.orders_authorized
        retention_days = [int]$config.runtime.retention_days
        retention_apply_enabled = [bool]$config.runtime.retention_apply_enabled
        auto_recovery_enabled = [bool]$config.monitor.auto_recovery_enabled
    }
    credential_presence = $credentialPresence
    credential_presence_count = $credentialPresenceCount
    validation_file_count = $validationFiles.Count
    raw_file_count = $rawFiles.Count
}

if ($Phase -eq "PRE") {
    $stamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $outputPath = Join-Path $checkpointRoot ($stamp + "_pre.json")
    $snapshot["verdict"] = "CHECKPOINT_CAPTURED"
    $snapshot | ConvertTo-Json -Depth 9 | Set-Content -Path $outputPath -Encoding UTF8
    Write-OpsLog $paths ("CONTINUITY_PRE path=" + $outputPath +
        " gateway=" + $status.overall +
        " dirty=" + $dirtyCount)
    if ($Json) {
        $snapshot["checkpoint_path"] = $outputPath
        $snapshot | ConvertTo-Json -Depth 9
    } else {
        Write-Host "Continuity PRE checkpoint captured"
        Write-Host ("Path            : " + $outputPath)
        Write-Host ("Gateway         : " + $status.overall)
        Write-Host ("Boot time UTC   : " + $snapshot.boot_time_utc)
        Write-Host ("Repo HEAD       : " + $head)
        Write-Host ("Credential count: " + $credentialPresenceCount)
    }
    exit 0
}

if ([string]::IsNullOrWhiteSpace($BaselinePath)) {
    $latest = Get-ChildItem $checkpointRoot -File -Filter "*_pre.json" -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTimeUtc -Descending |
        Select-Object -First 1
    if ($null -eq $latest) { throw "No PRE continuity checkpoint found" }
    $BaselinePath = $latest.FullName
}
if (-not (Test-Path $BaselinePath -PathType Leaf)) {
    throw "Baseline checkpoint not found: $BaselinePath"
}
$baseline = Get-Content -Raw -Encoding UTF8 $BaselinePath | ConvertFrom-Json

$checks = [ordered]@{
    repo_head_match = ([string]$baseline.repo_head -eq $head)
    read_only_mode = ([string]$config.mode -eq "READ_ONLY")
    auto_start_still_disabled = ($config.auto_start -eq $false)
    manual_login_preserved = ([string]$config.openapi_login -eq "MANUAL_INTERACTIVE")
    execution_disabled = ($config.safety.execution_enabled -eq $false)
    orders_unauthorized = ($config.safety.orders_authorized -eq $false)
    auto_recovery_disabled = ($config.monitor.auto_recovery_enabled -eq $false)
    retention_days_preserved = ([int]$baseline.safety_config.retention_days -eq [int]$config.runtime.retention_days)
    credential_presence_zero = ($credentialPresenceCount -eq 0)
    validation_evidence_present = ($validationFiles.Count -gt 0)
    gateway_stopped_after_boot = ([string]$status.overall -eq "STOPPED")
    adapter_port_not_listening = (-not [bool]$ports[[string]$config.adapter.port])
    consumer_port_not_listening = (-not [bool]$ports[[string]$config.consumer.port])
}
if ($RequireBootChange) {
    $checks["boot_time_changed"] = ([string]$baseline.boot_time_utc -ne [string]$snapshot.boot_time_utc)
}
if ($RequireDateChange) {
    $checks["local_date_changed"] = ([string]$baseline.captured_local_date -ne [string]$snapshot.captured_local_date)
}

$failed = @($checks.GetEnumerator() | Where-Object { -not [bool]$_.Value })
$verdict = if ($failed.Count -eq 0) { "PASS" } else { "REVIEW_REQUIRED" }

$result = [ordered]@{
    schema_version = "0.1"
    phase = "POST"
    baseline_path = $BaselinePath
    current = $snapshot
    checks = $checks
    failed_check_names = @($failed | ForEach-Object { [string]$_.Key })
    verdict = $verdict
}

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$outputPath = Join-Path $checkpointRoot ($stamp + "_post.json")
$result | ConvertTo-Json -Depth 10 | Set-Content -Path $outputPath -Encoding UTF8
Write-OpsLog $paths ("CONTINUITY_POST verdict=" + $verdict +
    " baseline=" + $BaselinePath +
    " failed=" + ($result.failed_check_names -join ","))

if ($Json) {
    $result | ConvertTo-Json -Depth 10
} else {
    Write-Host "Continuity POST validation"
    Write-Host ("Baseline : " + $BaselinePath)
    Write-Host ("Verdict  : " + $verdict)
    Write-Host ("Failed   : " + $(if ($failed.Count -eq 0) { "(none)" } else { ($result.failed_check_names -join ",") }))
    Write-Host ("Output   : " + $outputPath)
}

if ($verdict -ne "PASS") { exit 1 }
exit 0
