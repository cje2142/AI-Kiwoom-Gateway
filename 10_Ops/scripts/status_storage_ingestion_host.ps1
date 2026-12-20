[CmdletBinding()]
param(
    [string]$RepositoryRoot = (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)),
    [string]$ServiceName = 'AIKiwoomStorageHost'
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$repo = [IO.Path]::GetFullPath($RepositoryRoot)
if ($ServiceName -cne 'AIKiwoomStorageHost') {
    throw 'Storage Host status refused: service name must match the reviewed SCM identity.'
}

# The checked-in config is an intentionally disabled design template. Runtime
# status comes from SCM and the SHA-256-pinned activation file, not that template.
$designConfigPath = Join-Path $repo '10_Ops\config\storage_ingestion_host_v0.1.json'
$designConfigExists = Test-Path -LiteralPath $designConfigPath -PathType Leaf
$designConfigEnabled = $false
if ($designConfigExists) {
    try {
        $designConfig = Get-Content -LiteralPath $designConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json
        $designConfigEnabled = [bool]$designConfig.enabled
    } catch {
        $designConfigExists = $false
    }
}
$service = Get-CimInstance -ClassName Win32_Service -Filter "Name='$ServiceName'" -ErrorAction SilentlyContinue
$state = if (-not $service) { 'NOT_INSTALLED' } else { [string]$service.State }
$activationPath = $null
$activationHash = $null
$activationValid = $false
$activationError = $null
$activation = $null

if ($service) {
    $match = [regex]::Match(
        [string]$service.PathName,
        '(?i)--activation-file\s+(?:"(?<activation>[^"]+)"|(?<activation>\S+))\s+--activation-sha256\s+(?<sha>[0-9a-f]{64})(?:\s|$)'
    )
    if (-not $match.Success -or [string]$service.PathName -notmatch '(?i)storage_host_service_entrypoint\.py') {
        $activationError = 'SCM ImagePath is not the SHA-256-pinned Storage Host activation entrypoint.'
    } elseif ([string]$service.StartName -ne 'NT AUTHORITY\LocalService') {
        $activationError = 'SCM service account is not NT AUTHORITY\LocalService.'
    } else {
        $activationPath = [IO.Path]::GetFullPath($match.Groups['activation'].Value)
        $activationHash = $match.Groups['sha'].Value.ToLowerInvariant()
        try {
            if (-not (Test-Path -LiteralPath $activationPath -PathType Leaf)) {
                throw 'Pinned activation file is missing.'
            }
            $item = Get-Item -LiteralPath $activationPath -Force
            if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
                throw 'Pinned activation file is a reparse point.'
            }
            $actualHash = (Get-FileHash -LiteralPath $activationPath -Algorithm SHA256).Hash.ToLowerInvariant()
            if ($actualHash -cne $activationHash) { throw 'Pinned activation file SHA-256 mismatch.' }
            $activation = Get-Content -LiteralPath $activationPath -Raw -Encoding UTF8 | ConvertFrom-Json
            $activationValid = (
                $activation.enabled -eq $true -and
                $activation.activation_authorized -eq $true -and
                [string]$activation.mode -ceq 'OPENAPI_FUTURES_READ_ONLY' -and
                [string]$activation.repository_root -ceq $repo -and
                [string]$activation.service_name -ceq $ServiceName -and
                [string]$activation.service_identity -ceq 'NT AUTHORITY\LOCAL SERVICE' -and
                $activation.read_only -eq $true -and
                $activation.network_start_allowed -eq $true -and
                $activation.live_subscription_allowed -eq $true -and
                $activation.execution_enabled -eq $false -and
                $activation.orders_authorized -eq $false -and
                $activation.market_capture_enabled -eq $false -and
                $activation.auto_start -eq $false
            )
            if (-not $activationValid) { throw 'Activation record does not satisfy the read-only contract.' }
        } catch {
            $activationError = $_.Exception.Message
        }
    }
}

$reportedState = if (-not $service) {
    'NOT_INSTALLED'
} elseif (-not $activationValid) {
    'ACTIVATION_INVALID'
} elseif ($service.State -eq 'Running') {
    'READY'
} else {
    [string]$service.State.ToUpperInvariant()
}

[ordered]@{
    reported_state = $reportedState
    scm_service_name = $ServiceName
    scm_service_state = $state
    scm_service_account = if ($service) { [string]$service.StartName } else { $null }
    scm_process_id = if ($service) { [int]$service.ProcessId } else { 0 }
    activation_file = $activationPath
    activation_sha256 = $activationHash
    activation_valid = $activationValid
    activation_error = $activationError
    source_identity = if ($activationValid) { [string]$activation.source_identity } else { $null }
    execution_enabled = if ($activationValid) { [bool]$activation.execution_enabled } else { $null }
    orders_authorized = if ($activationValid) { [bool]$activation.orders_authorized } else { $null }
    design_config_exists = $designConfigExists
    design_config_enabled = $designConfigEnabled
    readiness = if ($reportedState -eq 'READY') { 'SCM_RUNNING_AFTER_HOST_READINESS_HANDSHAKE' } else { 'NOT_ESTABLISHED' }
    scm_query_performed = $true
    database_inspection = $false
    adapter_network_query = $false
} | ConvertTo-Json -Depth 5
