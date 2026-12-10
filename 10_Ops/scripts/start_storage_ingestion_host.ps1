[CmdletBinding()]
param(
    [string]$RepositoryRoot = (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)),
    [string]$ServiceName = 'AIKiwoomStorageHost',
    [switch]$DescribeOnly
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$repo = [IO.Path]::GetFullPath($RepositoryRoot)
if ($ServiceName -cne 'AIKiwoomStorageHost') {
    throw 'Storage Host start refused: service name must match the reviewed SCM identity.'
}
$service = Get-Service -Name $ServiceName -ErrorAction Stop
$details = Get-CimInstance -ClassName Win32_Service -Filter "Name='$ServiceName'" -ErrorAction Stop
if (-not $details -or [string]$details.StartName -ne 'NT AUTHORITY\LocalService') {
    throw 'Storage Host start refused: SCM service account must be NT AUTHORITY\LocalService.'
}

# Start only an SCM service pinned to the reviewed activation-file entrypoint.
# The Python entrypoint independently validates all DB, source, schema and
# evidence pins before it opens the existing database.
$imagePath = [string]$details.PathName
if ($imagePath -notmatch '(?i)storage_host_service_entrypoint\.py') {
    throw 'Storage Host start refused: SCM ImagePath is not the reviewed Storage Host entrypoint.'
}
$match = [regex]::Match(
    $imagePath,
    '(?i)--activation-file\s+(?:"(?<activation>[^"]+)"|(?<activation>\S+))\s+--activation-sha256\s+(?<sha>[0-9a-f]{64})(?:\s|$)'
)
if (-not $match.Success) {
    throw 'Storage Host start refused: SCM ImagePath must pin an activation file by SHA-256.'
}

$activationPath = [IO.Path]::GetFullPath($match.Groups['activation'].Value)
$expectedHash = $match.Groups['sha'].Value.ToLowerInvariant()
if (-not (Test-Path -LiteralPath $activationPath -PathType Leaf)) {
    throw 'Storage Host start refused: pinned activation file is missing.'
}
$activationItem = Get-Item -LiteralPath $activationPath -Force
if (($activationItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
    throw 'Storage Host start refused: activation file cannot be a reparse point.'
}
$actualHash = (Get-FileHash -LiteralPath $activationPath -Algorithm SHA256).Hash.ToLowerInvariant()
if ($actualHash -cne $expectedHash) {
    throw 'Storage Host start refused: activation file does not match the SCM SHA-256 pin.'
}
try {
    $activation = Get-Content -LiteralPath $activationPath -Raw -Encoding UTF8 | ConvertFrom-Json
} catch {
    throw 'Storage Host start refused: activation file is not valid JSON.'
}

$contractOk = (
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
if (-not $contractOk) {
    throw 'Storage Host start refused: activation record does not satisfy the read-only contract.'
}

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
