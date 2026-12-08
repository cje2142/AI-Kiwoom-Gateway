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

# Read-only SCM state only. SCM RUNNING is not Host readiness evidence; the
# application health handshake is not yet wired to this operator status path.
$result = [ordered]@{
    reported_state = if (-not [bool]$config.enabled) { 'DISABLED' } else { 'CONFIG_ENABLED_BUT_NOT_WIRED' }
    scm_service_name = $ServiceName
    scm_service_state = $serviceState
    scm_query_error = $serviceQueryError
    host_lifecycle_state = 'NOT_WIRED'
    runtime_health = 'NOT_AVAILABLE'
    config_enabled = [bool]$config.enabled
    activation_authorized = [bool]$config.activation_authorized
    mode = [string]$config.mode
    readiness = 'NOT_ESTABLISHED'
    reason = 'SCM state is informational only; Host readiness is not exposed to this status script'
    scm_query_performed = $true
    process_or_network_inspection = $false
    database_inspection = $false
}
$result | ConvertTo-Json -Depth 5
