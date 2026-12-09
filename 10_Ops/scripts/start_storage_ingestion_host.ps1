[CmdletBinding()]
param(
    [string]$RepositoryRoot = (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)),
    [switch]$DescribeOnly
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$repo = [IO.Path]::GetFullPath($RepositoryRoot)
$configPath = Join-Path $repo '10_Ops\config\storage_ingestion_host_v0.1.json'
if (-not (Test-Path -LiteralPath $configPath -PathType Leaf)) {
    throw "Storage Host config not found: $configPath"
}
$config = Get-Content -LiteralPath $configPath -Raw -Encoding UTF8 | ConvertFrom-Json

# The SCM owns the service process. This command never launches a child
# process; SCM reports RUNNING only after the in-process Host readiness gate.
$violations = New-Object 'System.Collections.Generic.List[string]'
foreach ($field in @('enabled', 'activation_authorized', 'production_path_allowed', 'network_start_allowed', 'live_subscription_allowed')) {
    if (-not [bool]$config.$field) { $violations.Add("$field must be explicitly true") }
}
foreach ($field in @('oauth_allowed', 'execution_enabled', 'orders_authorized')) {
    if ([bool]$config.$field) { $violations.Add("$field must remain false") }
}
if ($DescribeOnly) {
    [ordered]@{
        command = 'START_STORAGE_INGESTION_HOST'
        decision = 'DESCRIBE_ONLY'
        host_started = $false
        config_enabled = [bool]$config.enabled
        activation_authorized = [bool]$config.activation_authorized
        entrypoint_implemented = $true
        service_name = 'AIKiwoomStorageHost'
        reason = 'Describe only; SCM was not contacted'
    } | ConvertTo-Json -Depth 4
    return
}

if ($violations.Count -gt 0) {
    throw ("Storage Host start refused: " + ($violations -join '; '))
}
if ([string]$config.mode -ne 'OPENAPI_FUTURES_READ_ONLY') { throw 'Storage Host start refused: mode must be OPENAPI_FUTURES_READ_ONLY.' }
$serviceName = 'AIKiwoomStorageHost'
$service = Get-Service -Name $serviceName -ErrorAction Stop
$serviceDetails = Get-CimInstance -ClassName Win32_Service -Filter "Name='$serviceName'" -ErrorAction Stop
if (-not $serviceDetails -or [string]$serviceDetails.StartName -ne 'NT AUTHORITY\LocalService') {
    throw 'Storage Host start refused: SCM service account must be NT AUTHORITY\LocalService.'
}
if ($service.Status -eq [System.ServiceProcess.ServiceControllerStatus]::Running) {
    [ordered]@{ decision='ALREADY_RUNNING'; service_name=$serviceName; host_ready=$true } | ConvertTo-Json
    return
}
Start-Service -InputObject $service
$service.WaitForStatus([System.ServiceProcess.ServiceControllerStatus]::Running, [TimeSpan]::FromSeconds(60))
[ordered]@{ decision='STARTED_READY'; service_name=$serviceName; host_ready=$true } | ConvertTo-Json
