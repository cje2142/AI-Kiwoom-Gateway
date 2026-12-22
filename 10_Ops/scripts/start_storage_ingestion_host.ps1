[CmdletBinding()]
param(
    [string]$RepositoryRoot = (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)),
    [string]$ServiceName = 'AIKiwoomStorageHost',
    [switch]$DescribeOnly
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$contractModule = Join-Path $PSScriptRoot 'storage_host_scm_contract.ps1'
if (-not (Test-Path -LiteralPath $contractModule -PathType Leaf)) { throw 'Storage Host SCM contract module is missing.' }
. $contractModule

$repo = [IO.Path]::GetFullPath($RepositoryRoot)
if ($ServiceName -cne 'AIKiwoomStorageHost') {
    throw 'Storage Host start refused: service name must match the reviewed SCM identity.'
}
$service = Get-Service -Name $ServiceName -ErrorAction Stop
$details = Get-CimInstance -ClassName Win32_Service -Filter "Name='$ServiceName'" -ErrorAction Stop
if (-not $details -or [string]$details.StartName -ne 'NT AUTHORITY\LocalService') {
    throw 'Storage Host start refused: SCM service account must be NT AUTHORITY\LocalService.'
}

# All SCM ImagePath consumers use the same exact eight-token contract.
$imagePath = [string]$details.PathName
try {
    Assert-StorageHostServiceAccount -StartName ([string]$details.StartName)
    $imageContract = Get-StorageHostScmImagePathContract -ImagePath $imagePath -RepositoryRoot $repo
    $activationPin = Get-StorageHostActivationPin -ActivationPath $imageContract.ActivationPath -ExpectedSha256 $imageContract.ActivationSha256
} catch {
    throw "Storage Host start refused: $($_.Exception.Message)"
}
try {
    $activation = Get-Content -LiteralPath $activationPin.Path -Raw -Encoding UTF8 | ConvertFrom-Json
    Assert-StorageHostActivationContract -Activation $activation -RepositoryRoot $repo -ServiceName $ServiceName
} catch {
    throw "Storage Host start refused: $($_.Exception.Message)"
}
$activationPath = $activationPin.Path
$actualHash = $activationPin.Sha256

if ($service.Status -eq [System.ServiceProcess.ServiceControllerStatus]::Running) {
    [ordered]@{
        decision = 'ALREADY_RUNNING'
        service_name = $ServiceName
        host_ready = $true
        activation_sha256 = $actualHash
    } | ConvertTo-Json
    return
}
if ($DescribeOnly) {
    [ordered]@{
        decision = 'DESCRIBE_ONLY'
        service_name = $ServiceName
        host_started = $false
        activation_sha256 = $actualHash
        reason = 'Activation and SCM pins verified; service was not started'
    } | ConvertTo-Json
    return
}

# SCM reports RUNNING only after the in-process Host readiness handshake.
Start-Service -InputObject $service
$service.WaitForStatus([System.ServiceProcess.ServiceControllerStatus]::Running, [TimeSpan]::FromSeconds(60))
[ordered]@{
    decision = 'STARTED_READY'
    service_name = $ServiceName
    host_ready = $true
    activation_sha256 = $actualHash
} | ConvertTo-Json
