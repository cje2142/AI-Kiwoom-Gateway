[CmdletBinding()]
param(
    [string]$RepositoryRoot = (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)),
    [switch]$DescribeOnly
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$repo = [IO.Path]::GetFullPath($RepositoryRoot)
$configPath = Join-Path $repo '10_Ops\\config\\storage_ingestion_host_v0.1.json'
if (-not (Test-Path -LiteralPath $configPath -PathType Leaf)) {
    throw "Storage Host config not found: $configPath"
}
$config = Get-Content -LiteralPath $configPath -Raw -Encoding UTF8 | ConvertFrom-Json

# No Host process is launched by this PR, so there is no owned process handle
# or PID file to stop. Do not scan/kill processes or affect Adapter/Consumer.
$result = [ordered]@{
    command = 'STOP_STORAGE_INGESTION_HOST'
    decision = 'NO_OWNED_HOST_PROCESS'
    host_stopped = $false
    config_enabled = [bool]$config.enabled
    activation_authorized = [bool]$config.activation_authorized
    entrypoint_implemented = $false
    process_scan_performed = $false
    process_termination_performed = $false
    adapter_consumer_affected = $false
    reason = 'Start entrypoint is intentionally non-launching; no Storage Host process ownership has been established'
}
$result | ConvertTo-Json -Depth 4
