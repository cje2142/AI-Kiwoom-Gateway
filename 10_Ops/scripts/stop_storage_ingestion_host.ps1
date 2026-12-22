[CmdletBinding()]
param(
    [string]$RepositoryRoot = (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)),
    [switch]$DescribeOnly
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

function Get-StorageHostScmImagePathContract {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$ImagePath,
        [Parameter(Mandatory)][string]$RepositoryRoot,
        [string]$ExpectedPythonPath = 'D:\chatgpr\GatewayRuntime\AI-Kiwoom-Gateway\v0.1\python313\python.exe',
        [string]$ExpectedActivationPath = (Join-Path $env:ProgramData 'AIKG-StorageHost-v0.1\activation.json')
    )

    # Tokenize the SCM command line without invoking a shell. Only the exact
    # eight-token command emitted by manage_storage_ingestion_host.ps1 is accepted.
    $tokens = [System.Collections.Generic.List[string]]::new()
    $quoted = [System.Collections.Generic.List[bool]]::new()
    $i = 0
    while ($i -lt $ImagePath.Length) {
        while ($i -lt $ImagePath.Length -and [char]::IsWhiteSpace($ImagePath[$i])) { $i++ }
        if ($i -ge $ImagePath.Length) { break }

        $builder = [System.Text.StringBuilder]::new()
        $wasQuoted = $false
        if ($ImagePath[$i] -eq '"') {
            $wasQuoted = $true
            $i++
            $closed = $false
            while ($i -lt $ImagePath.Length) {
                if ($ImagePath[$i] -eq '"') {
                    $i++
                    $closed = $true
                    break
                }
                [void]$builder.Append($ImagePath[$i])
                $i++
            }
            if (-not $closed) { throw 'SCM ImagePath contains an unterminated quoted token.' }
            if ($i -lt $ImagePath.Length -and -not [char]::IsWhiteSpace($ImagePath[$i])) {
                throw 'SCM ImagePath contains text appended to a quoted token.'
            }
        } else {
            while ($i -lt $ImagePath.Length -and -not [char]::IsWhiteSpace($ImagePath[$i])) {
                if ($ImagePath[$i] -eq '"') { throw 'SCM ImagePath contains an unexpected quote.' }
                [void]$builder.Append($ImagePath[$i])
                $i++
            }
        }
        if ($builder.Length -eq 0) { throw 'SCM ImagePath contains an empty token.' }
        $tokens.Add($builder.ToString())
        $quoted.Add($wasQuoted)
    }

    if ($tokens.Count -ne 8) {
        throw 'SCM ImagePath must contain exactly the eight reviewed command-line tokens.'
    }
    foreach ($index in @(0, 1, 3, 7)) {
        if (-not $quoted[$index]) {
            throw "SCM ImagePath path token $index must be quoted."
        }
        if (-not [IO.Path]::IsPathRooted($tokens[$index])) {
            throw "SCM ImagePath path token $index must be absolute."
        }
    }

    $expectedPython = [IO.Path]::GetFullPath($ExpectedPythonPath)
    $actualPython = [IO.Path]::GetFullPath($tokens[0])
    if (-not [string]::Equals($actualPython, $expectedPython, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'SCM ImagePath Python executable does not match the approved runtime path.'
    }

    $expectedRepository = [IO.Path]::GetFullPath($RepositoryRoot)
    $expectedEntrypoint = [IO.Path]::GetFullPath(
        (Join-Path $expectedRepository '04_Core\src\ai_kiwoom_gateway\runtime\storage_host_service_entrypoint.py')
    )
    $actualEntrypoint = [IO.Path]::GetFullPath($tokens[1])
    if (-not [string]::Equals($actualEntrypoint, $expectedEntrypoint, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'SCM ImagePath EntryPoint does not match the exact repository-root source file.'
    }

    if ($tokens[2] -cne '--activation-file') {
        throw 'SCM ImagePath token 3 must be --activation-file.'
    }
    $expectedActivation = [IO.Path]::GetFullPath($ExpectedActivationPath)
    $actualActivation = [IO.Path]::GetFullPath($tokens[3])
    if (-not [string]::Equals($actualActivation, $expectedActivation, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'SCM ImagePath activation file does not match the approved ProgramData path.'
    }

    if ($tokens[4] -cne '--activation-sha256' -or $tokens[5] -cnotmatch '^[0-9a-f]{64}) {
        throw 'SCM ImagePath must contain one --activation-sha256 switch and a 64-character hexadecimal pin.'
    }
    if ($tokens[6] -cne '--repository-root') {
        throw 'SCM ImagePath token 7 must be --repository-root.'
    }
    $actualRepository = [IO.Path]::GetFullPath($tokens[7])
    if (-not [string]::Equals($actualRepository, $expectedRepository, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'SCM ImagePath repository-root argument does not match the requested repository root.'
    }

    [PSCustomObject]@{
        PythonPath = $actualPython
        EntrypointPath = $actualEntrypoint
        ActivationPath = $actualActivation
        ActivationSha256 = $tokens[5].ToLowerInvariant()
        RepositoryRoot = $actualRepository
        TokenCount = $tokens.Count
    }
}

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

    $activationPath = $imageContract.ActivationPath
    if (-not (Test-Path -LiteralPath $activationPath -PathType Leaf)) {
        throw 'Storage Host stop refused: pinned activation file is missing.'
    }
    $activationItem = Get-Item -LiteralPath $activationPath -Force
    if (($activationItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw 'Storage Host stop refused: activation file cannot be a reparse point.'
    }
    $expectedHash = $imageContract.ActivationSha256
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
) {
        throw 'SCM ImagePath must contain one --activation-sha256 switch and a 64-character hexadecimal pin.'
    }
    if ($tokens[6] -cne '--repository-root') {
        throw 'SCM ImagePath token 7 must be --repository-root.'
    }
    $actualRepository = [IO.Path]::GetFullPath($tokens[7])
    if (-not [string]::Equals($actualRepository, $expectedRepository, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'SCM ImagePath repository-root argument does not match the requested repository root.'
    }

    [PSCustomObject]@{
        PythonPath = $actualPython
        EntrypointPath = $actualEntrypoint
        ActivationPath = $actualActivation
        ActivationSha256 = $tokens[5].ToLowerInvariant()
        RepositoryRoot = $actualRepository
        TokenCount = $tokens.Count
    }
}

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

    $activationPath = $imageContract.ActivationPath
    if (-not (Test-Path -LiteralPath $activationPath -PathType Leaf)) {
        throw 'Storage Host stop refused: pinned activation file is missing.'
    }
    $activationItem = Get-Item -LiteralPath $activationPath -Force
    if (($activationItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw 'Storage Host stop refused: activation file cannot be a reparse point.'
    }
    $expectedHash = $imageContract.ActivationSha256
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
