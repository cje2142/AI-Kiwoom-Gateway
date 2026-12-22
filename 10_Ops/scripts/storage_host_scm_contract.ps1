# Shared, side-effect-free SCM contract helpers for Storage Host Ops scripts.
# This file only declares functions; dot-sourcing it performs no SCM or filesystem operations.

function Get-StorageHostScmImagePathContract {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$ImagePath,
        [Parameter(Mandatory)][string]$RepositoryRoot,
        [string]$ExpectedPythonPath = 'D:\chatgpr\GatewayRuntime\AI-Kiwoom-Gateway\v0.1\python313\python.exe',
        [string]$ExpectedActivationPath = (Join-Path $env:ProgramData 'AIKG-StorageHost-v0.1\activation.json')
    )

    # Tokenize without shell evaluation. Accept only the exact eight-token
    # command emitted by manage_storage_ingestion_host.ps1.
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
        if (-not $quoted[$index]) { throw "SCM ImagePath path token $index must be quoted." }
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

    if ($tokens[4] -cne '--activation-sha256' -or $tokens[5] -cnotmatch '^[0-9a-f]{64}$') {
        throw 'SCM ImagePath must contain one --activation-sha256 switch and a 64-character lowercase hexadecimal pin.'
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
        ActivationSha256 = $tokens[5]
        RepositoryRoot = $actualRepository
        TokenCount = $tokens.Count
    }
}

function Assert-StorageHostServiceAccount {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$StartName)

    if ($StartName -cne 'NT AUTHORITY\LocalService') {
        throw 'Storage Host service account must be NT AUTHORITY\LocalService.'
    }
}

function Get-StorageHostActivationPin {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$ActivationPath,
        [Parameter(Mandatory)][string]$ExpectedSha256
    )

    $path = [IO.Path]::GetFullPath($ActivationPath)
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw 'Pinned activation file is missing.'
    }
    $item = Get-Item -LiteralPath $path -Force -ErrorAction Stop
    if ($item.PSIsContainer -or (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0)) {
        throw 'Activation file cannot be a reparse point.'
    }
    if ($ExpectedSha256 -cnotmatch '^[0-9a-f]{64}$') {
        throw 'Activation SHA-256 pin must be 64 lowercase hexadecimal characters.'
    }
    $actualHash = (Get-FileHash -LiteralPath $path -Algorithm SHA256 -ErrorAction Stop).Hash.ToLowerInvariant()
    if ($actualHash -cne $ExpectedSha256) {
        throw 'Activation file SHA-256 does not match the SCM pin.'
    }
    [PSCustomObject]@{
        Path = $path
        Sha256 = $actualHash
    }
}

function Assert-StorageHostActivationContract {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][object]$Activation,
        [Parameter(Mandatory)][string]$RepositoryRoot,
        [Parameter(Mandatory)][string]$ServiceName
    )

    $required = @(
        'enabled', 'activation_authorized', 'mode', 'repository_root',
        'service_name', 'service_identity', 'source_identity',
        'read_only', 'network_start_allowed', 'live_subscription_allowed',
        'execution_enabled', 'orders_authorized', 'market_capture_enabled',
        'auto_start'
    )
    foreach ($name in $required) {
        if ($null -eq $Activation.PSObject.Properties[$name]) {
            throw "Activation record is missing required property: $name."
        }
    }

    foreach ($name in @(
        'enabled', 'activation_authorized', 'read_only', 'network_start_allowed',
        'live_subscription_allowed', 'execution_enabled', 'orders_authorized',
        'market_capture_enabled', 'auto_start'
    )) {
        if ($Activation.$name -isnot [bool]) {
            throw "Activation property must be a JSON boolean: $name."
        }
    }

    if ($Activation.enabled -ne $true -or
        $Activation.activation_authorized -ne $true -or
        [string]$Activation.mode -cne 'OPENAPI_FUTURES_READ_ONLY' -or
        [string]$Activation.repository_root -cne [IO.Path]::GetFullPath($RepositoryRoot) -or
        [string]$Activation.service_name -cne $ServiceName -or
        [string]$Activation.service_identity -cne 'NT AUTHORITY\LOCAL SERVICE' -or
        [string]::IsNullOrWhiteSpace([string]$Activation.source_identity) -or
        $Activation.read_only -ne $true -or
        $Activation.network_start_allowed -ne $true -or
        $Activation.live_subscription_allowed -ne $true -or
        $Activation.execution_enabled -ne $false -or
        $Activation.orders_authorized -ne $false -or
        $Activation.market_capture_enabled -ne $false -or
        $Activation.auto_start -ne $false) {
        throw 'Activation record does not satisfy the strict read-only contract.'
    }
}
