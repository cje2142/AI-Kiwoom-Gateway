[CmdletBinding()]
param(
    [string]$RepositoryRoot = (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)),
    [switch]$DescribeOnly
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$contractModule = Join-Path $PSScriptRoot 'storage_host_scm_contract.ps1'
if (-not (Test-Path -LiteralPath $contractModule -PathType Leaf)) { throw 'Storage Host SCM contract module is missing.' }
. $contractModule


$repo = [IO.Path]::GetFullPath($RepositoryRoot)
$configPath = Join-Path $repo '10_Ops\config\storage_ingestion_host_v0.1.json'
if (-not (Test-Path -LiteralPath $configPath -PathType Leaf)) {
    throw "Storage Host config not found: $configPath"
}
$config = Get-Content -LiteralPath $configPath -Raw -Encoding UTF8 | ConvertFrom-Json

# Stop only the named SCM-owned Storage Host service. Never scan or kill PIDs.
$serviceName = 'AIKiwoomStorageHost'
$service = Get-Service -Name $serviceName -ErrorAction SilentlyContinue
$decision = 'NOT_INSTALLED'
$stopped = $false
if ($null -ne $service) {
    $serviceDetails = Get-CimInstance -ClassName Win32_Service -Filter "Name='$serviceName'" -ErrorAction Stop
    if (-not $serviceDetails) {
        throw 'Storage Host stop refused: SCM service details are unavailable.'
    }
    try {
        Assert-StorageHostServiceAccount -StartName ([string]$serviceDetails.StartName)
    } catch {
        throw "Storage Host stop refused: $($_.Exception.Message)"
    }

    $imagePath = [string]$serviceDetails.PathName
    try {
        $imageContract = Get-StorageHostScmImagePathContract -ImagePath $imagePath -RepositoryRoot $repo
    } catch {
        throw "Storage Host stop refused: $($_.Exception.Message)"
    }

    $pythonItem = Get-Item -LiteralPath $imageContract.PythonPath -Force -ErrorAction Stop
    if ($pythonItem.PSIsContainer -or (($pythonItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0)) {
        throw 'Storage Host stop refused: approved Python runtime must be a regular non-reparse file.'
    }
    $entrypointItem = Get-Item -LiteralPath $imageContract.EntrypointPath -Force -ErrorAction Stop
    if ($entrypointItem.PSIsContainer -or (($entrypointItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0)) {
        throw 'Storage Host stop refused: reviewed EntryPoint must be a regular non-reparse file.'
    }

    $activationPin = Get-StorageHostActivationPin -ActivationPath $imageContract.ActivationPath -ExpectedSha256 $imageContract.ActivationSha256

    if ($DescribeOnly) {
        $decision = 'DESCRIBE_ONLY'
    } elseif ($service.Status -ne [System.ServiceProcess.ServiceControllerStatus]::Stopped) {
        Stop-Service -InputObject $service -ErrorAction Stop
        $service.WaitForStatus([System.ServiceProcess.ServiceControllerStatus]::Stopped, [TimeSpan]::FromSeconds(60))
        $decision = 'STOPPED'
        $stopped = $true
    } else {
        $decision = 'ALREADY_STOPPED'
    }
}
$result = [ordered]@{
    command = 'STOP_STORAGE_INGESTION_HOST'
    decision = $decision
    host_stopped = $stopped
    config_enabled = [bool]$config.enabled
    activation_authorized = [bool]$config.activation_authorized
    entrypoint_implemented = $true
    process_scan_performed = $false
    process_termination_performed = $false
    adapter_consumer_affected = $false
    reason = 'Only the named SCM service was queried or controlled'
}
$result | ConvertTo-Json -Depth 4
