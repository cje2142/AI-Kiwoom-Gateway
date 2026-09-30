param(
    [Parameter(Mandatory=$true)]
    [ValidateSet("START_PRE","START_POST","STOP_PRE","STOP_POST")]
    [string]$Phase,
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
    $args = @("-NoProfile","-ExecutionPolicy","Bypass","-File",$ScriptPath,"-Json") + $ExtraArgs
    $text = & powershell.exe @args
    $exit = $LASTEXITCODE
    $obj = $null
    try { $obj = ($text | Out-String) | ConvertFrom-Json } catch { }
    return [pscustomobject]@{ ExitCode=$exit; Body=$obj }
}

$statusRun = Invoke-JsonScript (Join-Path $PSScriptRoot "status_gateway.ps1")
if ($statusRun.ExitCode -notin @(0,1,2) -or $null -eq $statusRun.Body) {
    throw "status_gateway checklist collection failed"
}
$status = $statusRun.Body

$remotePolicyRun = Invoke-JsonScript (Join-Path $PSScriptRoot "validate_remote_transport_policy.ps1")
if ($remotePolicyRun.ExitCode -ne 0 -or $null -eq $remotePolicyRun.Body) {
    throw "remote transport policy checklist collection failed"
}

$gitHead = (& git -C $repo rev-parse HEAD).Trim()
$branch = (& git -C $repo branch --show-current).Trim()
$dirty = @(& git -C $repo status --porcelain)

$adapterPortOpen = Test-TcpPortOpen ([string]$config.adapter.bind_host) ([int]$config.adapter.port)
$consumerPortOpen = Test-TcpPortOpen ([string]$config.consumer.bind_host) ([int]$config.consumer.port)
$adapterExe = Resolve-RepoRelativePath $repo ([string]$config.adapter.exe_relative_path)
$consumerRunner = Resolve-RepoRelativePath $repo ([string]$config.consumer.runner_relative_path)

$common = [ordered]@{
    branch_main = ($branch -eq "main")
    read_only_mode = ([string]$config.mode -eq "READ_ONLY")
    auto_start_disabled = ($config.auto_start -eq $false)
    manual_openapi_login = ([string]$config.openapi_login -eq "MANUAL_INTERACTIVE")
    execution_disabled = ($config.safety.execution_enabled -eq $false)
    orders_unauthorized = ($config.safety.orders_authorized -eq $false)
    auto_recovery_disabled = ($config.monitor.auto_recovery_enabled -eq $false)
    retention_apply_disabled = ($config.runtime.retention_apply_enabled -eq $false)
    rest_credentials_absent = ($status.rest.credential_env_present -eq $false)
    remote_transport_disabled = ($remotePolicyRun.Body.enabled -eq $false)
    external_listener_disabled = ($remotePolicyRun.Body.external_listener_enabled -eq $false)
}

$checks = [ordered]@{}
foreach ($entry in $common.GetEnumerator()) { $checks[$entry.Key] = $entry.Value }

switch ($Phase) {
    "START_PRE" {
        $checks["repo_clean"] = ($dirty.Count -eq 0)
        $checks["gateway_stopped"] = ([string]$status.overall -eq "STOPPED")
        $checks["adapter_not_started"] = ([string]$status.adapter.process_state -eq "NOT_STARTED")
        $checks["consumer_not_started"] = ([string]$status.consumer.process_state -eq "NOT_STARTED")
        $checks["adapter_port_closed"] = (-not $adapterPortOpen)
        $checks["consumer_port_closed"] = (-not $consumerPortOpen)
        $checks["adapter_executable_present"] = (Test-Path $adapterExe -PathType Leaf)
        $checks["consumer_runner_present"] = (Test-Path $consumerRunner -PathType Leaf)
        $successVerdict = "READY_FOR_MANUAL_START"
    }
    "START_POST" {
        $checks["adapter_running"] = ([string]$status.adapter.process_state -eq "RUNNING")
        $checks["consumer_running"] = ([string]$status.consumer.process_state -eq "RUNNING")
        $checks["adapter_port_open"] = $adapterPortOpen
        $checks["consumer_port_open"] = $consumerPortOpen
        $checks["startup_state_valid"] = ([string]$status.overall -in @("WAITING_FOR_OPENAPI_LOGIN","READY"))
        $checks["if_ready_server_production"] = (
            [string]$status.overall -ne "READY" -or
            [string]$status.adapter.server_type -eq "PRODUCTION"
        )
        $checks["if_ready_realtime_registered"] = (
            [string]$status.overall -ne "READY" -or
            $status.adapter.realtime_registered -eq $true
        )
        $successVerdict = "START_SEQUENCE_VALID"
    }
    "STOP_PRE" {
        $checks["gateway_active_or_waiting"] = ([string]$status.overall -in @("READY","WAITING_FOR_OPENAPI_LOGIN","DEGRADED","SAFETY_BLOCK"))
        $checks["managed_component_present"] = (
            [string]$status.adapter.process_state -ne "NOT_STARTED" -or
            [string]$status.consumer.process_state -ne "NOT_STARTED"
        )
        $successVerdict = "READY_FOR_MANUAL_STOP"
    }
    "STOP_POST" {
        $checks["gateway_stopped"] = ([string]$status.overall -eq "STOPPED")
        $checks["adapter_not_started"] = ([string]$status.adapter.process_state -eq "NOT_STARTED")
        $checks["consumer_not_started"] = ([string]$status.consumer.process_state -eq "NOT_STARTED")
        $checks["adapter_port_closed"] = (-not $adapterPortOpen)
        $checks["consumer_port_closed"] = (-not $consumerPortOpen)
        $successVerdict = "SAFE_TO_LEAVE_STOPPED"
    }
}

$failed = @($checks.GetEnumerator() | Where-Object { -not [bool]$_.Value } | ForEach-Object { $_.Key })
$pass = ($failed.Count -eq 0)
$verdict = if ($pass) { $successVerdict } else { "REVIEW_REQUIRED" }

$result = [ordered]@{
    schema_version = "0.1"
    generated_at_utc = [DateTimeOffset]::UtcNow.ToString("o")
    phase = $Phase
    verdict = $verdict
    pass = $pass
    git = [ordered]@{
        head = $gitHead
        branch = $branch
        dirty_file_count = $dirty.Count
    }
    gateway_overall = [string]$status.overall
    checks = $checks
    failed_checks = $failed
    action_performed = $false
    process_control_performed = $false
    login_performed = $false
    network_changed = $false
    execution_used = $false
    orders_used = $false
}

if ($Persist) {
    $stateDir = Join-Path $paths.Root "state"
    if (-not (Test-Path $stateDir)) { New-Item -ItemType Directory -Path $stateDir -Force | Out-Null }
    $out = Join-Path $stateDir ("operation_checklist_" + $Phase.ToLowerInvariant() + ".json")
    $result | ConvertTo-Json -Depth 10 | Set-Content $out -Encoding UTF8
    Write-OpsLog $paths ("OPERATION_CHECKLIST phase=" + $Phase +
        " verdict=" + $verdict +
        " failed=" + $failed.Count)
}

if ($Json) {
    $result | ConvertTo-Json -Depth 10
} else {
    Write-Host "AI-Kiwoom-Gateway Operation Checklist"
    Write-Host ("Phase   : " + $Phase)
    Write-Host ("Verdict : " + $verdict)
    Write-Host ("Failed  : " + $failed.Count)
    if ($failed.Count -gt 0) { Write-Host ("Checks  : " + ($failed -join ", ")) }
}

if ($pass) { exit 0 }
exit 1
