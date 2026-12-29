[CmdletBinding()]
param(
    [string]$RepositoryRoot = (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$repo = [IO.Path]::GetFullPath($RepositoryRoot)
$configPath = Join-Path $repo '10_Ops\config\storage_ingestion_host_v0.1.json'
if (-not (Test-Path -LiteralPath $configPath -PathType Leaf)) {
    throw "Storage Host design config not found: $configPath"
}
$config = Get-Content -LiteralPath $configPath -Raw -Encoding UTF8 | ConvertFrom-Json

# Configuration-only status. This script deliberately does not inspect PIDs,
# ports, DB files, WAL/SHM, Adapter or Consumer process state.
$result = [ordered]@{
    reported_state = if (-not [bool]$config.enabled) { 'DISABLED' } else { 'CONFIG_ENABLED_BUT_NOT_WIRED' }
    host_lifecycle_state = 'NOT_WIRED'
    runtime_health = 'NOT_AVAILABLE'
    config_enabled = [bool]$config.enabled
    activation_authorized = [bool]$config.activation_authorized
    mode = [string]$config.mode
    readiness = 'NOT_ESTABLISHED'
    reason = 'StorageIngestionHost is not integrated with start_gateway.ps1 / stop_gateway.ps1 / status_gateway.ps1'
    process_or_network_inspection = $false
    database_inspection = $false
}
$result | ConvertTo-Json -Depth 5
