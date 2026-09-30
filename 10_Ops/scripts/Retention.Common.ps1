function Get-RetentionDecision {
    param(
        [Parameter(Mandatory=$true)][System.IO.FileInfo]$File,
        [Parameter(Mandatory=$true)][string]$DataRoot
    )

    $root = [IO.Path]::GetFullPath($DataRoot).TrimEnd("\")
    $full = [IO.Path]::GetFullPath($File.FullName)
    if (-not $full.StartsWith($root + "\", [StringComparison]::OrdinalIgnoreCase)) {
        throw "Retention file is outside data root"
    }

    $relative = $full.Substring($root.Length).TrimStart("\")
    $parts = @($relative -split '\\')
    $top = if ($parts.Count -gt 0) { [string]$parts[0] } else { "" }
    $second = if ($parts.Count -gt 1) { [string]$parts[1] } else { "" }

    if ($top.Equals("validation", [StringComparison]::OrdinalIgnoreCase)) {
        return [pscustomobject]@{
            Eligible = $false
            Reason = "VALIDATION_EVIDENCE_LONG_TERM"
            RelativePath = $relative
        }
    }

    if ($top.Equals("ops", [StringComparison]::OrdinalIgnoreCase) -and
        $second -in @("pids", "state")) {
        return [pscustomobject]@{
            Eligible = $false
            Reason = "OPS_IDENTITY_STATE"
            RelativePath = $relative
        }
    }

    $approved = (
        $top.Equals("raw", [StringComparison]::OrdinalIgnoreCase) -or
        $top.Equals("ops", [StringComparison]::OrdinalIgnoreCase) -or
        $top.StartsWith("shadow_", [StringComparison]::OrdinalIgnoreCase)
    )

    if ($approved) {
        return [pscustomobject]@{
            Eligible = $true
            Reason = "RETENTION_SCOPE_APPROVED"
            RelativePath = $relative
        }
    }

    return [pscustomobject]@{
        Eligible = $false
        Reason = "UNAPPROVED_RETENTION_ROOT"
        RelativePath = $relative
    }
}

function Get-RetentionPlan {
    param(
        [Parameter(Mandatory=$true)][string]$DataRoot,
        [Parameter(Mandatory=$true)][datetime]$BoundaryUtc
    )

    $eligible = [System.Collections.Generic.List[object]]::new()
    $protected = [System.Collections.Generic.List[object]]::new()

    if (-not (Test-Path $DataRoot)) {
        return [pscustomobject]@{
            DataRoot = [IO.Path]::GetFullPath($DataRoot)
            BoundaryUtc = $BoundaryUtc
            Eligible = @()
            Protected = @()
        }
    }

    $oldFiles = Get-ChildItem -Path $DataRoot -File -Recurse -ErrorAction SilentlyContinue |
        Where-Object { $_.LastWriteTimeUtc -lt $BoundaryUtc } |
        Sort-Object LastWriteTimeUtc, FullName

    foreach ($file in $oldFiles) {
        $decision = Get-RetentionDecision -File $file -DataRoot $DataRoot
        $entry = [pscustomobject]@{
            File = $file
            RelativePath = $decision.RelativePath
            Reason = $decision.Reason
        }
        if ($decision.Eligible) {
            $eligible.Add($entry)
        } else {
            $protected.Add($entry)
        }
    }

    return [pscustomobject]@{
        DataRoot = [IO.Path]::GetFullPath($DataRoot)
        BoundaryUtc = $BoundaryUtc
        Eligible = @($eligible)
        Protected = @($protected)
    }
}

function Invoke-RetentionPlan {
    param(
        [Parameter(Mandatory=$true)]$Plan
    )

    $removed = [System.Collections.Generic.List[object]]::new()
    foreach ($entry in @($Plan.Eligible)) {
        $file = $entry.File
        if (-not (Test-Path -LiteralPath $file.FullName -PathType Leaf)) {
            continue
        }
        Remove-Item -LiteralPath $file.FullName -Force
        $removed.Add([pscustomobject]@{
            RelativePath = $entry.RelativePath
            SizeBytes = [long]$file.Length
        })
    }
    return @($removed)
}
