[CmdletBinding()]
param(
    [string]$RepositoryRoot = (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)),
    [string]$ServiceName = 'AIKiwoomStorageHost'
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$repo = [IO.Path]::GetFullPath($RepositoryRoot)
$configPath = Join-Path $repo '10_Ops\config\storage_ingestion_host_v0.1.json'
if (-not (Test-Path -LiteralPath $configPath -PathType Leaf)) {
    throw "Storage Host design config not found: $configPath"
}
$config = Get-Content -LiteralPath $configPath -Raw -Encoding UTF8 | ConvertFrom-Json

$serviceState = 'NOT_INSTALLED'
$serviceQueryError = $null
try {
    $service = Get-Service -Name $ServiceName -ErrorAction Stop
    $serviceState = [string]$service.Status
} catch [Microsoft.PowerShell.Commands.ServiceCommandException] {
    if ($_.FullyQualifiedErrorId -notlike 'NoServiceFoundForGivenName*') {
        $serviceQueryError = $_.Exception.Message
        $serviceState = 'QUERY_FAILED'
    }
} catch {
    $serviceQueryError = $_.Exception.Message
    $serviceState = 'QUERY_FAILED'
}

# Read-only SCM state only. The service reports RUNNING only after its
# in-process Host health handshake returns READY and healthy=true.
$serviceReady = (
    $serviceState -eq 'Running' -and
    [bool]$config.enabled -and
    [bool]$config.activation_authorized -and
    [string]$config.mode -eq 'OPENAPI_FUTURES_READ_ONLY'
)
$reportedState = if ($serviceReady) { 'READY' } elseif (-not [bool]$config.enabled) { 'DISABLED' } elseif ($serviceState -eq 'NOT_INSTALLED') { 'NOT_INSTALLED' } elseif ($serviceState -eq 'QUERY_FAILED') { 'QUERY_FAILED' } else { 'NOT_READY' }
$result = [ordered]@{
    reported_state = $reportedState
    scm_service_name = $ServiceName
    scm_service_state = $serviceState
    scm_query_error = $serviceQueryError
    host_lifecycle_state = $serviceState
    runtime_health = if ($serviceReady) { 'READY' } else { 'NOT_ESTABLISHED' }
    config_enabled = [bool]$config.enabled
    activation_authorized = [bool]$config.activation_authorized
    mode = [string]$config.mode
    readiness = if ($serviceReady) { 'READY' } else { 'NOT_ESTABLISHED' }
    reason = if ($serviceReady) { 'SCM RUNNING is emitted only after the in-process Host readiness gate' } else { 'Service readiness is not established by the current SCM/config state' }
    scm_query_performed = $true
    process_or_network_inspection = $false
    database_inspection = $false
}
$result | ConvertTo-Json -Depth 5
