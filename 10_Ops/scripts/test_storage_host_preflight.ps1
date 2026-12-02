[CmdletBinding()]
param(
    [string]$PolicyPath = (Join-Path $PSScriptRoot "..\config\storage_ingestion_host_v0.1.json")
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

function Stop-Preflight([string]$Code, [string]$Message) {
    [pscustomobject]@{
        verdict = "BLOCKED"
        reason_code = $Code
        message = $Message
        activation_authorized = $false
        enabled = $false
        network_start_performed = $false
        database_opened = $false
    } | ConvertTo-Json -Depth 5
    exit 2
}

try {
    if (-not (Test-Path -LiteralPath $PolicyPath -PathType Leaf)) {
        Stop-Preflight "POLICY_MISSING" "Storage host policy file is missing."
    }
    $policy = Get-Content -LiteralPath $PolicyPath -Raw | ConvertFrom-Json
    if ($policy.version -ne "0.1") {
        Stop-Preflight "POLICY_VERSION_UNSUPPORTED" "Only storage host policy version 0.1 is supported."
    }
    if ($policy.enabled -ne $false -or $policy.activation_authorized -ne $false) {
        Stop-Preflight "ACTIVATION_FLAG_INVALID" "Preflight accepts only the explicit disabled-by-default policy."
    }
    if ($policy.mode -ne "SYNTHETIC_ONLY") {
        Stop-Preflight "MODE_NOT_SYNTHETIC" "This preflight is limited to SYNTHETIC_ONLY mode."
    }
    if ($policy.production_path_allowed -ne $false -or
        $policy.network_start_allowed -ne $false -or
        $policy.oauth_allowed -ne $false -or
        $policy.live_subscription_allowed -ne $false -or
        $policy.execution_enabled -ne $false -or
        $policy.orders_authorized -ne $false) {
        Stop-Preflight "SAFETY_INVARIANT_CHANGED" "A prohibited production/network/execution flag is enabled."
    }
    if ([IO.Path]::IsPathRooted([string]$policy.database_relative_path) -or
        [IO.Path]::IsPathRooted([string]$policy.realtime_root_relative_path)) {
        Stop-Preflight "ABSOLUTE_PATH_REJECTED" "Synthetic preflight policy paths must be repository-relative."
    }
    if ([long]$policy.queue_maxsize -le 0 -or [long]$policy.sequence_range_size -le 0) {
        Stop-Preflight "CAPACITY_INVALID" "Queue and sequence range sizes must be positive."
    }
    if ([long]$policy.disk_free_floor_bytes -lt 1073741824) {
        Stop-Preflight "DISK_FLOOR_TOO_LOW" "Disk floor must be at least 1 GiB."
    }

    [pscustomobject]@{
        verdict = "POLICY_VALID_DISABLED"
        reason_code = "SYNTHETIC_POLICY_ONLY"
        message = "Policy structure and fail-closed defaults are valid. No process, network, token, database, or storage path was accessed."
        activation_authorized = [bool]$policy.activation_authorized
        enabled = [bool]$policy.enabled
        mode = [string]$policy.mode
        queue_maxsize = [int]$policy.queue_maxsize
        sequence_range_size = [int]$policy.sequence_range_size
        disk_free_floor_bytes = [long]$policy.disk_free_floor_bytes
        network_start_performed = $false
        database_opened = $false
    } | ConvertTo-Json -Depth 5
    exit 0
}
catch {
    Stop-Preflight "POLICY_PARSE_OR_VALIDATION_FAILED" $_.Exception.Message
}
