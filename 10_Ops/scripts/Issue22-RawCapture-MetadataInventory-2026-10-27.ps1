# Issue #22 — bounded Raw capture metadata inventory
# Date: 2026-10-27 KST
# Scope: enumerate only raw.sqlite3 file metadata beneath two previously documented roots.
# This script does NOT open SQLite, read file contents, compute hashes, copy files,
# send network requests, inspect other drive locations, change config, or manage processes.

$ErrorActionPreference = 'Stop'
$StartedAt = Get-Date
$OutputBase = 'D:\chatgpr'

if (-not (Test-Path -LiteralPath $OutputBase -PathType Container)) {
    Write-Output 'INVENTORY_STATUS=BLOCKED_OUTPUT_ROOT_NOT_FOUND'
    Write-Output "EXPECTED_OUTPUT_ROOT=$OutputBase"
    exit 20
}

$OutputBaseItem = Get-Item -LiteralPath $OutputBase -Force
if (($OutputBaseItem.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
    Write-Output 'INVENTORY_STATUS=BLOCKED_OUTPUT_ROOT_IS_REPARSE_POINT'
    Write-Output "EXPECTED_OUTPUT_ROOT=$OutputBase"
    exit 20
}

$RunId = '{0}-{1}' -f (Get-Date -Format 'yyyyMMdd-HHmmss'), ([guid]::NewGuid().ToString('N').Substring(0, 8))
$ReportRoot = Join-Path $OutputBase ("Issue22-RawCapture-MetadataInventory-" + $RunId)
if (Test-Path -LiteralPath $ReportRoot) {
    Write-Output 'INVENTORY_STATUS=BLOCKED_OUTPUT_PATH_ALREADY_EXISTS'
    Write-Output "REPORT_ROOT=$ReportRoot"
    exit 20
}
New-Item -ItemType Directory -Path $ReportRoot -ErrorAction Stop | Out-Null

$TranscriptPath = Join-Path $ReportRoot 'transcript.txt'
$JsonPath = Join-Path $ReportRoot 'metadata-inventory.json'
$TextPath = Join-Path $ReportRoot 'metadata-inventory.txt'
$TranscriptStarted = $false
$ExitCode = 20

try {
    Start-Transcript -Path $TranscriptPath -ErrorAction Stop | Out-Null
    $TranscriptStarted = $true

    # These are the only permitted search roots, taken from the Issue #22 handoff.
    # Do not add drive roots, home directories, or other historical run folders here.
    $ApprovedRoots = @(
        [pscustomobject]@{
            Label = 'latest_bounded_capture_run'
            Path  = 'D:\chatgpr\Issue22-BoundedProductionCapture-REUSE-v4-20261026-094952-77dd746f'
        },
        [pscustomobject]@{
            Label = 'latest_post_capture_review'
            Path  = 'D:\chatgpr\Issue22-PostCaptureReview-20261026-103627-69b0c91e'
        }
    )

    $RootResults = @()
    $Candidates = @()
    $MissingRoots = @()
    $EnumerationErrors = @()
    $SkippedReparseDirectories = 0
    $DirectoriesScanned = 0

    foreach ($Root in $ApprovedRoots) {
        if (-not (Test-Path -LiteralPath $Root.Path -PathType Container)) {
            $MissingRoots += [pscustomobject]@{
                Label = $Root.Label
                Path = $Root.Path
                Result = 'ROOT_NOT_FOUND'
            }
            $RootResults += [pscustomobject]@{
                Label = $Root.Label
                Path = $Root.Path
                Result = 'ROOT_NOT_FOUND'
            }
            continue
        }

        $RootItem = $null
        try {
            $RootItem = Get-Item -LiteralPath $Root.Path -Force -ErrorAction Stop
        }
        catch {
            $EnumerationErrors += [pscustomobject]@{
                RootLabel = $Root.Label
                Path = $Root.Path
                Operation = 'READ_ROOT_METADATA'
                ErrorType = $_.Exception.GetType().FullName
            }
            $RootResults += [pscustomobject]@{
                Label = $Root.Label
                Path = $Root.Path
                Result = 'ROOT_METADATA_ERROR'
            }
            continue
        }

        if (($RootItem.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
            $EnumerationErrors += [pscustomobject]@{
                RootLabel = $Root.Label
                Path = $Root.Path
                Operation = 'ROOT_IS_REPARSE_POINT'
                ErrorType = 'ReparsePointRejected'
            }
            $RootResults += [pscustomobject]@{
                Label = $Root.Label
                Path = $Root.Path
                Result = 'ROOT_REPARSE_POINT_BLOCKED'
            }
            continue
        }

        $Stack = New-Object 'System.Collections.Generic.Stack[string]'
        $Stack.Push($RootItem.FullName)
        $FoundAtRoot = 0
        $RootHadEnumerationError = $false

        while ($Stack.Count -gt 0) {
            $CurrentDirectory = $Stack.Pop()
            $DirectoriesScanned++

            try {
                $Entries = @(Get-ChildItem -LiteralPath $CurrentDirectory -Force -ErrorAction Stop)
            }
            catch {
                $RootHadEnumerationError = $true
                $EnumerationErrors += [pscustomobject]@{
                    RootLabel = $Root.Label
                    Path = $CurrentDirectory
                    Operation = 'ENUMERATE_DIRECTORY'
                    ErrorType = $_.Exception.GetType().FullName
                }
                continue
            }

            foreach ($Entry in $Entries) {
                if ($Entry.PSIsContainer) {
                    if (($Entry.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
                        $SkippedReparseDirectories++
                        continue
                    }
                    $Stack.Push($Entry.FullName)
                    continue
                }

                if ($Entry.Name -ieq 'raw.sqlite3') {
                    $FoundAtRoot++
                    $Candidates += [pscustomobject]@{
                        RootLabel = $Root.Label
                        SearchRoot = $Root.Path
                        FullPath = [System.IO.Path]::GetFullPath($Entry.FullName)
                        ParentDirectory = $Entry.DirectoryName
                        ExistsAtObservation = [bool](Test-Path -LiteralPath $Entry.FullName -PathType Leaf)
                        LengthBytes = [long]$Entry.Length
                        CreationTimeUtc = $Entry.CreationTimeUtc.ToString('o')
                        LastWriteTimeUtc = $Entry.LastWriteTimeUtc.ToString('o')
                        Attributes = [string]$Entry.Attributes
                    }
                }
            }
        }

        $RootResult = 'ENUMERATION_COMPLETE'
        if ($RootHadEnumerationError) {
            $RootResult = 'ENUMERATION_INCOMPLETE'
        }
        $RootResults += [pscustomobject]@{
            Label = $Root.Label
            Path = $Root.Path
            Result = $RootResult
            RawSqlite3Candidates = $FoundAtRoot
        }
    }

    if (($MissingRoots.Count -gt 0) -or ($EnumerationErrors.Count -gt 0)) {
        $Status = 'BLOCKED_INVENTORY_INCOMPLETE'
        $ExitCode = 20
    }
    elseif ($Candidates.Count -eq 0) {
        $Status = 'NO_CANDIDATE_IN_DOCUMENTED_ROOTS'
        $ExitCode = 10
    }
    elseif ($Candidates.Count -eq 1) {
        $Status = 'CANDIDATE_FOUND_METADATA_ONLY'
        $ExitCode = 0
    }
    else {
        $Status = 'MULTIPLE_CANDIDATES_REVIEW_REQUIRED'
        $ExitCode = 11
    }

    $Report = [pscustomobject]@{
        SchemaVersion = '1.0'
        Task = 'Issue22 bounded Raw capture metadata inventory'
        StartedAtLocal = $StartedAt.ToString('o')
        FinishedAtLocal = (Get-Date).ToString('o')
        Status = $Status
        ApprovedRoots = $ApprovedRoots
        RootResults = $RootResults
        Candidates = $Candidates
        MissingRoots = $MissingRoots
        EnumerationErrors = $EnumerationErrors
        DirectoriesScanned = $DirectoriesScanned
        SkippedReparseDirectories = $SkippedReparseDirectories
        Safety = [pscustomobject]@{
            DatabaseOpened = $false
            DatabaseContentRead = $false
            SQLiteQueryExecuted = $false
            HashComputed = $false
            FileCopied = $false
            NetworkRequestMade = $false
            ConsumerOrPollerManaged = $false
            ConfigurationChanged = $false
            CanonicalCheckoutTouched = $false
            DriveWideSearchPerformed = $false
        }
        OutputRoot = $ReportRoot
    }

    $Json = $Report | ConvertTo-Json -Depth 8
    $Json | Set-Content -LiteralPath $JsonPath -Encoding UTF8

    $Lines = @(
        'AI-Kiwoom-Gateway Issue #22 — Raw capture metadata inventory'
        "STATUS=$Status"
        "STARTED_AT=$($StartedAt.ToString('o'))"
        "FINISHED_AT=$((Get-Date).ToString('o'))"
        "REPORT_ROOT=$ReportRoot"
        "APPROVED_ROOT_COUNT=$($ApprovedRoots.Count)"
        "DIRECTORIES_SCANNED=$DirectoriesScanned"
        "SKIPPED_REPARSE_DIRECTORIES=$SkippedReparseDirectories"
        "MISSING_ROOT_COUNT=$($MissingRoots.Count)"
        "ENUMERATION_ERROR_COUNT=$($EnumerationErrors.Count)"
        "RAW_SQLITE3_CANDIDATE_COUNT=$($Candidates.Count)"
        'DATABASE_OPENED=False'
        'DATABASE_CONTENT_READ=False'
        'SQLITE_QUERY_EXECUTED=False'
        'HASH_COMPUTED=False'
        'FILE_COPIED=False'
        'NETWORK_REQUEST_MADE=False'
        'CONSUMER_OR_POLLER_MANAGED=False'
        'CONFIGURATION_CHANGED=False'
        'CANONICAL_CHECKOUT_TOUCHED=False'
        'DRIVE_WIDE_SEARCH_PERFORMED=False'
        ''
        'ROOT RESULTS:'
    )

    foreach ($Result in $RootResults) {
        $Lines += ("- {0} | {1} | {2} | candidates={3}" -f $Result.Label, $Result.Path, $Result.Result, $Result.RawSqlite3Candidates)
    }

    $Lines += ''
    $Lines += 'CANDIDATE METADATA:'
    foreach ($Candidate in $Candidates) {
        $Lines += ("- PATH={0}" -f $Candidate.FullPath)
        $Lines += ("  PARENT={0}" -f $Candidate.ParentDirectory)
        $Lines += ("  EXISTS={0}; LENGTH_BYTES={1}; CREATION_UTC={2}; LAST_WRITE_UTC={3}; ATTRIBUTES={4}" -f $Candidate.ExistsAtObservation, $Candidate.LengthBytes, $Candidate.CreationTimeUtc, $Candidate.LastWriteTimeUtc, $Candidate.Attributes)
    }

    $Lines += ''
    $Lines += 'MISSING ROOTS:'
    foreach ($Missing in $MissingRoots) {
        $Lines += ("- {0} | {1} | {2}" -f $Missing.Label, $Missing.Path, $Missing.Result)
    }

    $Lines += ''
    $Lines += 'ENUMERATION ERRORS (type only; no file contents read):'
    foreach ($ErrorRecord in $EnumerationErrors) {
        $Lines += ("- {0} | {1} | {2} | {3}" -f $ErrorRecord.RootLabel, $ErrorRecord.Path, $ErrorRecord.Operation, $ErrorRecord.ErrorType)
    }

    $Lines | Set-Content -LiteralPath $TextPath -Encoding UTF8

    Write-Output "INVENTORY_STATUS=$Status"
    Write-Output "APPROVED_ROOT_COUNT=$($ApprovedRoots.Count)"
    Write-Output "DIRECTORIES_SCANNED=$DirectoriesScanned"
    Write-Output "RAW_SQLITE3_CANDIDATE_COUNT=$($Candidates.Count)"
    foreach ($Candidate in $Candidates) {
        Write-Output ("CANDIDATE_PATH={0}" -f $Candidate.FullPath)
        Write-Output ("CANDIDATE_LENGTH_BYTES={0}" -f $Candidate.LengthBytes)
        Write-Output ("CANDIDATE_CREATION_UTC={0}" -f $Candidate.CreationTimeUtc)
        Write-Output ("CANDIDATE_LAST_WRITE_UTC={0}" -f $Candidate.LastWriteTimeUtc)
    }
    Write-Output "REPORT_JSON=$JsonPath"
    Write-Output "REPORT_TXT=$TextPath"
    Write-Output "TRANSCRIPT=$TranscriptPath"
    Write-Output "EXIT_CODE=$ExitCode"
}
catch {
    Write-Output 'INVENTORY_STATUS=BLOCKED_SCRIPT_ERROR'
    Write-Output ("ERROR_TYPE={0}" -f $_.Exception.GetType().FullName)
    Write-Output "REPORT_ROOT=$ReportRoot"
    $ExitCode = 21
}
finally {
    if ($TranscriptStarted) {
        try { Stop-Transcript | Out-Null } catch { }
    }
}

exit $ExitCode
