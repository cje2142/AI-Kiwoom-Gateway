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

# This entry point deliberately does not start a process. The repository has
# no approved production composition root/launcher yet. It is a fail-closed
# contract boundary until implementation and a separate activation approval.
$violations = New-Object 'System.Collections.Generic.List[string]'
foreach ($field in @('enabled', 'activation_authorized', 'production_path_allowed', 'network_start_allowed', 'oauth_allowed', 'live_subscription_allowed', 'execution_enabled', 'orders_authorized')) {
    if ([bool]$config.$field) {
        $violations.Add("$field must remain false for this entrypoint")
    }
}
if ([string]$config.mode -ne 'SYNTHETIC_ONLY') {
    $violations.Add('mode must remain SYNTHETIC_ONLY')
}
if ($DescribeOnly) {
    [ordered]@{
        command = 'START_STORAGE_INGESTION_HOST'
        decision = 'DESCRIBE_ONLY'
        host_started = $false
        config_enabled = [bool]$config.enabled
        activation_authorized = [bool]$config.activation_authorized
        entrypoint_implemented = $false
        reason = 'No approved Storage Host process composition/launcher exists in this branch'
    } | ConvertTo-Json -Depth 4
    return
}

if ($violations.Count -gt 0) {
    throw ("Storage Host start refused: " + ($violations -join '; '))
}
throw 'Storage Host start refused: this branch intentionally has no process launch implementation. No Adapter, Consumer, Provider, DB, or Runtime operation was attempted.'
