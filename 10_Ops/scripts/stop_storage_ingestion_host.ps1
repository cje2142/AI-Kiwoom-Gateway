[CmdletBinding()]
param(
    [string]$RepositoryRoot = (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)),
    [switch]$DescribeOnly
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

function Get-StorageHostScmImagePathContract {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$ImagePath)

    # Accept only the reviewed Python + entrypoint + activation-pin grammar.
    # Parse quoted Windows executable/path tokens without invoking a shell.
    $tokens = [System.Collections.Generic.List[string]]::new()
    $i = 0
    while ($i -lt $ImagePath.Length) {
        while ($i -lt $ImagePath.Length -and [char]::IsWhiteSpace($ImagePath[$i])) { $i++ }
        if ($i -ge $ImagePath.Length) { break }
        $builder = [System.Text.StringBuilder]::new()
        if ($ImagePath[$i] -eq '"') {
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
    }

    # Do not accept shell wrappers, batch files, command interpreters, or arbitrary executables.
    if ($tokens.Count -lt 4) { throw 'SCM ImagePath is incomplete.' }
    $pythonPath = $tokens[0]
    if ([IO.Path]::GetExtension($pythonPath) -ine '.exe' -or
        [IO.Path]::GetFileName($pythonPath) -notmatch '^(?i:python(?:3(?:\.\d+)?)?)\.exe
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
        $imageContract = Get-StorageHostScmImagePathContract -ImagePath $imagePath
    } catch {
        throw "Storage Host stop refused: $($_.Exception.Message)"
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
        throw 'SCM ImagePath executable is not an approved Python executable.'
    }

    $cursor = 1
    # The only optional interpreter flags accepted are -3 and -I, each at most once.
    $seenFlags = @{}
    while ($cursor -lt $tokens.Count -and $tokens[$cursor] -in @('-3', '-I')) {
        $flag = $tokens[$cursor]
        if ($seenFlags.ContainsKey($flag)) { throw "SCM ImagePath repeats interpreter flag $flag." }
        $seenFlags[$flag] = $true
        $cursor++
    }

    if ($cursor -ge $tokens.Count) { throw 'SCM ImagePath does not identify the reviewed entrypoint.' }
    $entrypoint = $tokens[$cursor]
    if ([IO.Path]::GetFileName($entrypoint) -cne 'storage_host_service_entrypoint.py') {
        throw 'SCM ImagePath does not identify the exact reviewed entrypoint token.'
    }
    $cursor++

    if ($cursor -ge $tokens.Count -or $tokens[$cursor] -cne '--activation-file') {
        throw 'SCM ImagePath must contain --activation-file immediately after the entrypoint.'
    }
    $cursor++
    if ($cursor -ge $tokens.Count) { throw 'SCM ImagePath activation-file value is missing.' }
    $activationPath = $tokens[$cursor]
    if ($activationPath.StartsWith('-')) { throw 'SCM ImagePath activation-file value is invalid.' }
    $cursor++

    if ($cursor -ge $tokens.Count -or $tokens[$cursor] -cne '--activation-sha256') {
        throw 'SCM ImagePath must contain --activation-sha256 immediately after the activation path.'
    }
    $cursor++
    if ($cursor -ge $tokens.Count) { throw 'SCM ImagePath activation SHA-256 value is missing.' }
    $activationSha256 = $tokens[$cursor]
    if ($activationSha256 -cnotmatch '^[0-9a-fA-F]{64}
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
) {
        throw 'SCM ImagePath activation SHA-256 must contain exactly 64 hexadecimal characters.'
    }
    $cursor++
    if ($cursor -ne $tokens.Count) {
        throw 'SCM ImagePath contains duplicate or unapproved trailing arguments.'
    }

    [PSCustomObject]@{
        PythonPath = [IO.Path]::GetFullPath($pythonPath)
        EntrypointPath = [IO.Path]::GetFullPath($entrypoint)
        ActivationPath = [IO.Path]::GetFullPath($activationPath)
        ActivationSha256 = $activationSha256.ToLowerInvariant()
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
