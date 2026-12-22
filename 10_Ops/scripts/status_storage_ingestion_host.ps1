[CmdletBinding()]
param(
    [string]$RepositoryRoot = (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)),
    [string]$ServiceName = 'AIKiwoomStorageHost'
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$contractModule = Join-Path $PSScriptRoot 'storage_host_scm_contract.ps1'
if (-not (Test-Path -LiteralPath $contractModule -PathType Leaf)) { throw 'Storage Host SCM contract module is missing.' }
. $contractModule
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
    try {
        Assert-StorageHostServiceAccount -StartName ([string]$service.StartName)
        $imageContract = Get-StorageHostScmImagePathContract -ImagePath ([string]$service.PathName) -RepositoryRoot $repo
        $activationPin = Get-StorageHostActivationPin -ActivationPath $imageContract.ActivationPath -ExpectedSha256 $imageContract.ActivationSha256
        $activationPath = $activationPin.Path
        $activationHash = $activationPin.Sha256
        $activation = Get-Content -LiteralPath $activationPath -Raw -Encoding UTF8 | ConvertFrom-Json
        Assert-StorageHostActivationContract -Activation $activation -RepositoryRoot $repo -ServiceName $ServiceName
        $activationValid = $true
    } catch {
        $activationError = $_.Exception.Message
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
