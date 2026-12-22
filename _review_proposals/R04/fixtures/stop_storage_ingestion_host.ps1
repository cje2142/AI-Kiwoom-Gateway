[CmdletBinding()]
param(
    [string]$RepositoryRoot = (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)),
    [switch]$DescribeOnly
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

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
    if (-not $serviceDetails -or [string]$serviceDetails.StartName -ne 'NT AUTHORITY\LocalService') {
        throw 'Storage Host stop refused: SCM service account must be NT AUTHORITY\LocalService.'
    }
    $imagePath = [string]$serviceDetails.PathName
    if ($imagePath -notmatch '(?i)storage_host_service_entrypoint\.py') {
        throw 'Storage Host stop refused: SCM ImagePath is not the reviewed Storage Host entrypoint.'
    }
    $activationMatch = [regex]::Match(
        $imagePath,
        '(?i)--activation-file\s+(?:"(?<activation>[^"]+)"|(?<activation>\S+))\s+--activation-sha256\s+(?<sha>[0-9a-f]{64})(?:\s|$)'
    )
    if (-not $activationMatch.Success) {
        throw 'Storage Host stop refused: SCM ImagePath must pin an activation file by SHA-256.'
    }
    $activationPath = [IO.Path]::GetFullPath($activationMatch.Groups['activation'].Value)
    if (-not (Test-Path -LiteralPath $activationPath -PathType Leaf)) {
        throw 'Storage Host stop refused: pinned activation file is missing.'
    }
    $activationItem = Get-Item -LiteralPath $activationPath -Force
    if (($activationItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw 'Storage Host stop refused: activation file cannot be a reparse point.'
    }
    $expectedHash = $activationMatch.Groups['sha'].Value.ToLowerInvariant()
    $actualHash = (Get-FileHash -LiteralPath $activationPath -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actualHash -cne $expectedHash) {
        throw 'Storage Host stop refused: activation file SHA-256 does not match the SCM pin.'
    }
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
