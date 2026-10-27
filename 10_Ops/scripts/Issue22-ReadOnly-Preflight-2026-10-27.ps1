# AI-Kiwoom-Gateway Issue #22 — read-only current-state preflight
# This script performs NO HTTP requests. It does not start/stop processes, modify source/config,
# use providers/OAuth, access Production DB contents, run tests, or contact GitHub.
# It preserves repository state and writes sanitized evidence only to a new D:\chatgpr folder.

$ErrorActionPreference = 'Stop'
$RepoRoot = 'D:\chatgpr\AI-Kiwoom-Gateway'
$OutputBase = 'D:\chatgpr'
$TargetPort = 18766
$KnownEvidenceLogs = @(
    'D:\chatgpr\AI-Kiwoom-Gateway-issue22-existing-log-triage-logs-20261024-174440\existing-consumer-log-triage.log',
    'D:\chatgpr\AI-Kiwoom-Gateway-issue22-consumer-state-logs-20261024-173919\consumer-state-diagnostic.log',
    'D:\chatgpr\AI-Kiwoom-Gateway-issue22-source-version-diagnostic-logs-20261024-175002\source-version-diagnostic.log'
)
$RunId = '{0}-{1}' -f (Get-Date -Format 'yyyyMMdd-HHmmss'), (Get-Random -Minimum 10000 -Maximum 99999)
$RunRoot = Join-Path $OutputBase "Issue22-ReadOnly-Preflight-$RunId"
$ReportPath = Join-Path $RunRoot 'read-only-preflight.txt'
$ReportLines = New-Object 'System.Collections.Generic.List[string]'
$Partial = $false

function Add-ReportLine {
    param([Parameter(Mandatory=$true)][string]$Value)
    [void]$script:ReportLines.Add($Value)
    Write-Host $Value
}

function Invoke-GitReadOnly {
    param([Parameter(Mandatory=$true)][string[]]$GitArgs)
    $priorPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $output = @(& git -C $script:RepoRoot @GitArgs 2>$null)
    $code = $LASTEXITCODE
    $ErrorActionPreference = $priorPreference
    return [pscustomobject]@{
        ExitCode = [int]$code
        Output = @($output | ForEach-Object { [string]$_ })
    }
}

function Get-HeadComparison {
    param([Parameter(Mandatory=$true)][string]$RelativePath)
    if (-not (Test-Path -LiteralPath (Join-Path $script:RepoRoot $RelativePath) -PathType Leaf)) {
        return 'WORKTREE_FILE_NOT_FOUND'
    }
    $result = Invoke-GitReadOnly -GitArgs @('diff', '--quiet', 'HEAD', '--', $RelativePath)
    if ($result.ExitCode -eq 0) { return 'MATCHES_HEAD' }
    if ($result.ExitCode -eq 1) { return 'DIFFERS_FROM_HEAD' }
    return 'COMPARISON_BLOCKED'
}

function Get-SafeJsonPid {
    param([Parameter(Mandatory=$true)][string]$Path)
    try {
        $obj = Get-Content -LiteralPath $Path -Raw -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop
        foreach ($name in @('pid','PID','process_id','processId','consumer_pid','consumerPid','owning_process_id')) {
            $prop = $obj.PSObject.Properties | Where-Object { $_.Name -ceq $name } | Select-Object -First 1
            if ($null -ne $prop -and "$($prop.Value)" -match '^\d+$') {
                return [string]$prop.Value
            }
        }
    } catch {
        return 'JSON_PARSE_BLOCKED'
    }
    return 'PID_FIELD_NOT_FOUND'
}

function Redact-LogLine {
    param([Parameter(Mandatory=$true)][string]$Line)
    $safe = $Line
    $safe = [regex]::Replace($safe, '(?i)(app[_-]?secret|app[_-]?key|access[_-]?token|refresh[_-]?token|authorization|password|client[_-]?secret)(\s*[:=]\s*)[^,\s;]+', '$1$2[REDACTED]')
    $safe = [regex]::Replace($safe, '(?i)Bearer\s+[A-Za-z0-9._~+/=-]+', 'Bearer [REDACTED]')
    $safe = [regex]::Replace($safe, '(?i)(https?://)[^/\s:@]+:[^/\s@]+@', '$1[REDACTED]@')
    return $safe
}

Add-ReportLine 'SCRIPT_VERSION=ISSUE22_READ_ONLY_CURRENT_STATE_PREFLIGHT'
Add-ReportLine 'HTTP_REQUESTS=0'
Add-ReportLine 'PROVIDER_OR_OAUTH_CALLS=0'
Add-ReportLine 'PRODUCTION_DB_CONTENT_ACCESS=0'
Add-ReportLine 'PROCESS_SERVICE_PORT_PID_CONTROL=0'
Add-ReportLine 'SOURCE_OR_CONFIG_MUTATIONS=0'
Add-ReportLine 'TESTS_OR_GITHUB_ACTIONS=0'
Add-ReportLine "REPOSITORY_ROOT=$RepoRoot"

try {
    if (-not (Test-Path -LiteralPath $OutputBase -PathType Container)) {
        throw 'OUTPUT_BASE_NOT_FOUND'
    }
    if (Test-Path -LiteralPath $RunRoot) {
        throw 'UNIQUE_OUTPUT_FOLDER_ALREADY_EXISTS'
    }
    New-Item -ItemType Directory -Path $RunRoot -ErrorAction Stop | Out-Null
} catch {
    Add-ReportLine "PREFLIGHT_STATUS=BLOCKED_OUTPUT_ROOT"
    Add-ReportLine "FAILURE_TYPE=$($_.Exception.GetType().Name)"
    exit 20
}

if (-not (Test-Path -LiteralPath $RepoRoot -PathType Container)) {
    Add-ReportLine 'PREFLIGHT_STATUS=BLOCKED_REPOSITORY_NOT_FOUND'
    Add-ReportLine "RUN_ROOT=$RunRoot"
    Add-ReportLine "REPORT_PATH=$ReportPath"
    $ReportLines | Set-Content -LiteralPath $ReportPath -Encoding UTF8
    exit 21
}

# 1. Repository identity and non-mutating worktree inventory. Do not print changed paths.
$top = Invoke-GitReadOnly -GitArgs @('rev-parse', '--show-toplevel')
$branch = Invoke-GitReadOnly -GitArgs @('branch', '--show-current')
$head = Invoke-GitReadOnly -GitArgs @('rev-parse', 'HEAD')
Add-ReportLine "GIT_TOPLEVEL_STATUS=$(if ($top.ExitCode -eq 0) {'PASS'} else {'BLOCKED'})"
Add-ReportLine "GIT_BRANCH=$([string]::Join('', $branch.Output))"
Add-ReportLine "GIT_HEAD=$([string]::Join('', $head.Output))"

if ($top.ExitCode -ne 0 -or $head.ExitCode -ne 0) {
    $Partial = $true
    Add-ReportLine 'REPOSITORY_IDENTITY_STATUS=BLOCKED'
} else {
    Add-ReportLine 'REPOSITORY_IDENTITY_STATUS=PASS'
}
$originMain = Invoke-GitReadOnly -GitArgs @('rev-parse', '--verify', 'refs/remotes/origin/main')
if ($originMain.ExitCode -eq 0) {
    Add-ReportLine "LOCAL_ORIGIN_MAIN_TRACKING_SHA=$([string]::Join('', $originMain.Output))"
} else {
    Add-ReportLine 'LOCAL_ORIGIN_MAIN_TRACKING_SHA=NOT_PRESENT_NO_FETCH_ATTEMPTED'
}

$status = Invoke-GitReadOnly -GitArgs @('status', '--porcelain=v1', '--untracked-files=all')
if ($status.ExitCode -eq 0) {
    $trackedCount = 0
    $untrackedCount = 0
    foreach ($entry in $status.Output) {
        if ([string]::IsNullOrWhiteSpace($entry) -or $entry.Length -lt 2) { continue }
        if ($entry.Substring(0,2) -eq '??') { $untrackedCount++ } else { $trackedCount++ }
    }
    Add-ReportLine "TRACKED_CHANGE_ENTRY_COUNT=$trackedCount"
    Add-ReportLine "UNTRACKED_ENTRY_COUNT=$untrackedCount"
    Add-ReportLine 'CHANGED_PATHS_PRINTED=0'
} else {
    $Partial = $true
    Add-ReportLine 'WORKTREE_STATUS=BLOCKED'
}

# 2. Compare only the known source/config files against local HEAD; never print diffs.
$relativeFiles = @(
    '04_Core/src/ai_kiwoom_gateway/consumer/app.py',
    '09_Validation/tools/run_consumer_api.py',
    '10_Ops/config/ops_config_v0.1.json'
)
foreach ($relative in $relativeFiles) {
    $comparison = Get-HeadComparison -RelativePath $relative
    $safeKey = $relative.Replace('/','_').Replace('.','_')
    Add-ReportLine ("HEAD_COMPARE_{0}={1}" -f $safeKey, $comparison)
    if ($comparison -eq 'COMPARISON_BLOCKED') { $Partial = $true }
}

# 3. Route/runner markers: report booleans only, never source contents.
$appPath = Join-Path $RepoRoot '04_Core\src\ai_kiwoom_gateway\consumer\app.py'
$runnerPath = Join-Path $RepoRoot '09_Validation\tools\run_consumer_api.py'
if (Test-Path -LiteralPath $appPath -PathType Leaf) {
    $appText = Get-Content -LiteralPath $appPath -Raw
    Add-ReportLine "APP_DIAGNOSTICS_ROUTE_PRESENT=$([bool]$appText.Contains('/v1/diagnostics/market-ingest'))"
    Add-ReportLine "APP_MARKET_SNAPSHOT_ROUTE_MARKER_PRESENT=$([bool]$appText.Contains('/v1/markets/{market}/snapshot'))"
    Add-ReportLine "APP_EMPTY_SNAPSHOT_404_MARKER_PRESENT=$([bool]($appText.Contains('market_snapshot(market)') -or $appText.Contains('market_snapshot')))"
} else {
    $Partial = $true
    Add-ReportLine 'APP_SOURCE_MARKERS=BLOCKED_FILE_NOT_FOUND'
}
if (Test-Path -LiteralPath $runnerPath -PathType Leaf) {
    $runnerText = Get-Content -LiteralPath $runnerPath -Raw
    Add-ReportLine "RUNNER_LOCALHOST_BIND_MARKER_PRESENT=$([bool]($runnerText.Contains('127.0.0.1') -or $runnerText.Contains('localhost')))"
    Add-ReportLine "RUNNER_PORT_18766_MARKER_PRESENT=$([bool]$runnerText.Contains('18766'))"
    Add-ReportLine "RUNNER_MARKET_POLLER_CLASS_PRESENT=$([bool]$runnerText.Contains('SQLiteMarketCapturePoller'))"
    Add-ReportLine "RUNNER_MARKET_CAPTURE_DB_ARGUMENT_PRESENT=$([bool]$runnerText.Contains('--market-capture-db'))"
} else {
    $Partial = $true
    Add-ReportLine 'RUNNER_SOURCE_MARKERS=BLOCKED_FILE_NOT_FOUND'
}

# 4. Read only the allowlisted, non-secret fields from the versioned ops config.
$configPath = Join-Path $RepoRoot '10_Ops\config\ops_config_v0.1.json'
$opsRoot = $null
if (Test-Path -LiteralPath $configPath -PathType Leaf) {
    try {
        $cfg = Get-Content -LiteralPath $configPath -Raw | ConvertFrom-Json -ErrorAction Stop
        Add-ReportLine "OPS_CONFIG_MODE=$([string]$cfg.mode)"
        Add-ReportLine "OPS_CONFIG_CONSUMER_ENABLED=$([string]$cfg.consumer.enabled)"
        Add-ReportLine "OPS_CONFIG_CONSUMER_BIND_HOST=$([string]$cfg.consumer.bind_host)"
        Add-ReportLine "OPS_CONFIG_CONSUMER_PORT=$([string]$cfg.consumer.port)"
        Add-ReportLine "OPS_CONFIG_CONSUMER_RUNNER=$([string]$cfg.consumer.runner_relative_path)"
        Add-ReportLine "OPS_CONFIG_MARKET_CAPTURE_ENABLED=$([string]$cfg.consumer.market_capture.enabled)"
        $dbConfigured = -not [string]::IsNullOrWhiteSpace([string]$cfg.consumer.market_capture.database_relative_path)
        Add-ReportLine "OPS_CONFIG_MARKET_CAPTURE_DB_PATH_CONFIGURED=$dbConfigured"
        Add-ReportLine "OPS_CONFIG_EXECUTION_ENABLED=$([string]$cfg.safety.execution_enabled)"
        Add-ReportLine "OPS_CONFIG_ORDERS_AUTHORIZED=$([string]$cfg.safety.orders_authorized)"
        if (-not [string]::IsNullOrWhiteSpace([string]$cfg.runtime.ops_root)) {
            $opsRoot = Join-Path $RepoRoot ([string]$cfg.runtime.ops_root)
        }
        Add-ReportLine 'OPS_CONFIG_READ_STATUS=PASS'
    } catch {
        $Partial = $true
        Add-ReportLine "OPS_CONFIG_READ_STATUS=BLOCKED_$($_.Exception.GetType().Name)"
    }
} else {
    $Partial = $true
    Add-ReportLine 'OPS_CONFIG_READ_STATUS=FILE_NOT_FOUND'
}

# 5. Current TCP state for local port 18766 and PID presence only; no connection attempt.
$tcpRows = @()
$tcpSource = 'Get-NetTCPConnection'
try {
    $tcpRows = @(Get-NetTCPConnection -LocalPort $TargetPort -ErrorAction Stop)
    Add-ReportLine 'TCP_STATE_QUERY_STATUS=PASS'
} catch {
    $tcpSource = 'netstat_fallback'
    try {
        $netstatLines = @(& netstat.exe -ano -p tcp 2>$null)
        $netstatCode = $LASTEXITCODE
        if ($netstatCode -ne 0) { throw 'NETSTAT_FAILED' }
        foreach ($entry in $netstatLines) {
            $lineMatch = [regex]::Match($entry, '^\s*TCP\s+(\S+)\s+(\S+)\s+(\S+)\s+(\d+)\s*
        Add-ReportLine 'TCP_STATE_QUERY_STATUS=PASS_FALLBACK'
    } catch {
        $Partial = $true
        Add-ReportLine "TCP_STATE_QUERY_STATUS=BLOCKED_$($_.Exception.GetType().Name)"
    }
}
Add-ReportLine "TCP_STATE_QUERY_SOURCE=$tcpSource"
Add-ReportLine "TCP_ROW_COUNT=$($tcpRows.Count)"
$listenerRows = @($tcpRows | Where-Object { "$($_.State)" -match '^(?i:Listen|Listening)$' })
Add-ReportLine "PORT_18766_LISTENER_COUNT=$($listenerRows.Count)"
if ($listenerRows.Count -eq 0) {
    Add-ReportLine 'PORT_18766_STATUS=NO_LISTENER_OBSERVED'
} else {
    Add-ReportLine 'PORT_18766_STATUS=LISTENER_OBSERVED_READ_ONLY'
}
foreach ($row in $tcpRows) {
    $stateText = [string]$row.State
    $localAddress = [string]$row.LocalAddress
    $localPort = [string]$row.LocalPort
    $pidValue = [string]$row.OwningProcess
    Add-ReportLine ("TCP_ROW_STATE={0};LOCAL={1}:{2};PID={3}" -f $stateText,$localAddress,$localPort,$pidValue)
    if ($pidValue -match '^\d+$' -and [int]$pidValue -gt 0) {
        try {
            $proc = Get-Process -Id ([int]$pidValue) -ErrorAction Stop
            Add-ReportLine "TCP_ROW_PID_PROCESS=PID_$pidValue;PROCESS_NAME=$($proc.ProcessName)"
        } catch {
            Add-ReportLine "TCP_ROW_PID_PROCESS=PID_$pidValue;PROCESS_STATUS=NOT_FOUND"
        }
    }
}

# 6. Existing PID/ops record inventory under the configured runtime ops directory only.
if ($null -ne $opsRoot -and (Test-Path -LiteralPath $opsRoot -PathType Container)) {
    $recordFiles = @(Get-ChildItem -LiteralPath $opsRoot -File -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match '(?i)(consumer|pid)' } | Select-Object -First 20)
    Add-ReportLine "OPS_ROOT_CANDIDATE_FILE_COUNT=$($recordFiles.Count)"
    foreach ($file in $recordFiles) {
        Add-ReportLine "OPS_ROOT_CANDIDATE_FILE=$($file.Name)"
        if ($file.Extension -eq '.json') {
            $pidValue = Get-SafeJsonPid -Path $file.FullName
            if ($pidValue -match '^\d+$') {
                $exists = $false
                try { Get-Process -Id ([int]$pidValue) -ErrorAction Stop | Out-Null; $exists = $true } catch { $exists = $false }
                Add-ReportLine "PID_RECORD=$($file.Name);PID=$pidValue;PROCESS_PRESENT=$exists"
            } else {
                Add-ReportLine "PID_RECORD=$($file.Name);SAFE_PID_STATUS=$pidValue"
            }
        }
    }
} else {
    Add-ReportLine 'OPS_ROOT_PID_RECORD_INVENTORY=NOT_AVAILABLE'
}

# 7. Check known prior issue-specific diagnostic logs; show only bounded relevant lines with redaction.
$relevantPattern = '(?i)(18766|LISTENER|NO_LISTENER|PID|diagnostics/market-ingest|markets/KOSPI/snapshot|markets/KOSDAQ/snapshot|HTTP.?404|market.?capture|SOURCE_HEAD|BRANCH|HEAD)'
foreach ($logPath in $KnownEvidenceLogs) {
    if (-not (Test-Path -LiteralPath $logPath -PathType Leaf)) {
        Add-ReportLine "KNOWN_LOG=NOT_FOUND;NAME=$(Split-Path -Leaf $logPath)"
        continue
    }
    $item = Get-Item -LiteralPath $logPath
    Add-ReportLine "KNOWN_LOG=FOUND;NAME=$($item.Name);BYTES=$($item.Length);LAST_WRITE_UTC=$($item.LastWriteTimeUtc.ToString('o'))"
    try {
        $matches = @(Select-String -LiteralPath $logPath -Pattern $relevantPattern -ErrorAction Stop | Select-Object -Last 8)
        Add-ReportLine "KNOWN_LOG_RELEVANT_LINE_COUNT=$($matches.Count);NAME=$($item.Name)"
        foreach ($match in $matches) {
            $safeLine = Redact-LogLine -Line ([string]$match.Line)
            if ($safeLine.Length -gt 500) { $safeLine = $safeLine.Substring(0,500) + '[TRUNCATED]' }
            Add-ReportLine "KNOWN_LOG_LINE=$($item.Name);$safeLine"
        }
    } catch {
        $Partial = $true
        Add-ReportLine "KNOWN_LOG_READ_STATUS=BLOCKED_$($_.Exception.GetType().Name);NAME=$($item.Name)"
    }
}

Add-ReportLine "RUN_ROOT=$RunRoot"
Add-ReportLine "REPORT_PATH=$ReportPath"
if ($Partial) {
    Add-ReportLine 'PREFLIGHT_STATUS=PARTIAL_REVIEW_REQUIRED'
    Add-ReportLine 'EXIT_CODE=12'
    $script:ReportLines | Set-Content -LiteralPath $ReportPath -Encoding UTF8
    exit 12
}
Add-ReportLine 'PREFLIGHT_STATUS=COMPLETE_READ_ONLY'
Add-ReportLine 'HTTP_PROBE_AUTHORIZED_BY_THIS_SCRIPT=NO'
Add-ReportLine 'EXIT_CODE=0'
$script:ReportLines | Set-Content -LiteralPath $ReportPath -Encoding UTF8
exit 0
)
            if ($lineMatch.Success) {
                $localEndpoint = $lineMatch.Groups[1].Value
                $state = $lineMatch.Groups[3].Value
                $pidValue = [int]$lineMatch.Groups[4].Value
                $portMatch = [regex]::Match($localEndpoint, ':(\d+)
        Add-ReportLine 'TCP_STATE_QUERY_STATUS=PASS_FALLBACK'
    } catch {
        $Partial = $true
        Add-ReportLine "TCP_STATE_QUERY_STATUS=BLOCKED_$($_.Exception.GetType().Name)"
    }
}
Add-ReportLine "TCP_STATE_QUERY_SOURCE=$tcpSource"
Add-ReportLine "TCP_ROW_COUNT=$($tcpRows.Count)"
$listenerRows = @($tcpRows | Where-Object { "$($_.State)" -match '^(?i:Listen|Listening)$' })
Add-ReportLine "PORT_18766_LISTENER_COUNT=$($listenerRows.Count)"
if ($listenerRows.Count -eq 0) {
    Add-ReportLine 'PORT_18766_STATUS=NO_LISTENER_OBSERVED'
} else {
    Add-ReportLine 'PORT_18766_STATUS=LISTENER_OBSERVED_READ_ONLY'
}
foreach ($row in $tcpRows) {
    $stateText = [string]$row.State
    $localAddress = [string]$row.LocalAddress
    $localPort = [string]$row.LocalPort
    $pidValue = [string]$row.OwningProcess
    Add-ReportLine ("TCP_ROW_STATE={0};LOCAL={1}:{2};PID={3}" -f $stateText,$localAddress,$localPort,$pidValue)
    if ($pidValue -match '^\d+$' -and [int]$pidValue -gt 0) {
        try {
            $proc = Get-Process -Id ([int]$pidValue) -ErrorAction Stop
            Add-ReportLine "TCP_ROW_PID_PROCESS=PID_$pidValue;PROCESS_NAME=$($proc.ProcessName)"
        } catch {
            Add-ReportLine "TCP_ROW_PID_PROCESS=PID_$pidValue;PROCESS_STATUS=NOT_FOUND"
        }
    }
}

# 6. Existing PID/ops record inventory under the configured runtime ops directory only.
if ($null -ne $opsRoot -and (Test-Path -LiteralPath $opsRoot -PathType Container)) {
    $recordFiles = @(Get-ChildItem -LiteralPath $opsRoot -File -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match '(?i)(consumer|pid)' } | Select-Object -First 20)
    Add-ReportLine "OPS_ROOT_CANDIDATE_FILE_COUNT=$($recordFiles.Count)"
    foreach ($file in $recordFiles) {
        Add-ReportLine "OPS_ROOT_CANDIDATE_FILE=$($file.Name)"
        if ($file.Extension -eq '.json') {
            $pidValue = Get-SafeJsonPid -Path $file.FullName
            if ($pidValue -match '^\d+$') {
                $exists = $false
                try { Get-Process -Id ([int]$pidValue) -ErrorAction Stop | Out-Null; $exists = $true } catch { $exists = $false }
                Add-ReportLine "PID_RECORD=$($file.Name);PID=$pidValue;PROCESS_PRESENT=$exists"
            } else {
                Add-ReportLine "PID_RECORD=$($file.Name);SAFE_PID_STATUS=$pidValue"
            }
        }
    }
} else {
    Add-ReportLine 'OPS_ROOT_PID_RECORD_INVENTORY=NOT_AVAILABLE'
}

# 7. Check known prior issue-specific diagnostic logs; show only bounded relevant lines with redaction.
$relevantPattern = '(?i)(18766|LISTENER|NO_LISTENER|PID|diagnostics/market-ingest|markets/KOSPI/snapshot|markets/KOSDAQ/snapshot|HTTP.?404|market.?capture|SOURCE_HEAD|BRANCH|HEAD)'
foreach ($logPath in $KnownEvidenceLogs) {
    if (-not (Test-Path -LiteralPath $logPath -PathType Leaf)) {
        Add-ReportLine "KNOWN_LOG=NOT_FOUND;NAME=$(Split-Path -Leaf $logPath)"
        continue
    }
    $item = Get-Item -LiteralPath $logPath
    Add-ReportLine "KNOWN_LOG=FOUND;NAME=$($item.Name);BYTES=$($item.Length);LAST_WRITE_UTC=$($item.LastWriteTimeUtc.ToString('o'))"
    try {
        $matches = @(Select-String -LiteralPath $logPath -Pattern $relevantPattern -ErrorAction Stop | Select-Object -Last 8)
        Add-ReportLine "KNOWN_LOG_RELEVANT_LINE_COUNT=$($matches.Count);NAME=$($item.Name)"
        foreach ($match in $matches) {
            $safeLine = Redact-LogLine -Line ([string]$match.Line)
            if ($safeLine.Length -gt 500) { $safeLine = $safeLine.Substring(0,500) + '[TRUNCATED]' }
            Add-ReportLine "KNOWN_LOG_LINE=$($item.Name);$safeLine"
        }
    } catch {
        $Partial = $true
        Add-ReportLine "KNOWN_LOG_READ_STATUS=BLOCKED_$($_.Exception.GetType().Name);NAME=$($item.Name)"
    }
}

Add-ReportLine "RUN_ROOT=$RunRoot"
Add-ReportLine "REPORT_PATH=$ReportPath"
if ($Partial) {
    Add-ReportLine 'PREFLIGHT_STATUS=PARTIAL_REVIEW_REQUIRED'
    Add-ReportLine 'EXIT_CODE=12'
    $script:ReportLines | Set-Content -LiteralPath $ReportPath -Encoding UTF8
    exit 12
}
Add-ReportLine 'PREFLIGHT_STATUS=COMPLETE_READ_ONLY'
Add-ReportLine 'HTTP_PROBE_AUTHORIZED_BY_THIS_SCRIPT=NO'
Add-ReportLine 'EXIT_CODE=0'
$script:ReportLines | Set-Content -LiteralPath $ReportPath -Encoding UTF8
exit 0
)
                if ($portMatch.Success -and [int]$portMatch.Groups[1].Value -eq $TargetPort) {
                    $tcpRows += [pscustomobject]@{ LocalAddress=$localEndpoint; LocalPort=$TargetPort; State=$state; OwningProcess=$pidValue }
                }
            }
        }
        Add-ReportLine 'TCP_STATE_QUERY_STATUS=PASS_FALLBACK'
    } catch {
        $Partial = $true
        Add-ReportLine "TCP_STATE_QUERY_STATUS=BLOCKED_$($_.Exception.GetType().Name)"
    }
}
Add-ReportLine "TCP_STATE_QUERY_SOURCE=$tcpSource"
Add-ReportLine "TCP_ROW_COUNT=$($tcpRows.Count)"
$listenerRows = @($tcpRows | Where-Object { "$($_.State)" -match '^(?i:Listen|Listening)$' })
Add-ReportLine "PORT_18766_LISTENER_COUNT=$($listenerRows.Count)"
if ($listenerRows.Count -eq 0) {
    Add-ReportLine 'PORT_18766_STATUS=NO_LISTENER_OBSERVED'
} else {
    Add-ReportLine 'PORT_18766_STATUS=LISTENER_OBSERVED_READ_ONLY'
}
foreach ($row in $tcpRows) {
    $stateText = [string]$row.State
    $localAddress = [string]$row.LocalAddress
    $localPort = [string]$row.LocalPort
    $pidValue = [string]$row.OwningProcess
    Add-ReportLine ("TCP_ROW_STATE={0};LOCAL={1}:{2};PID={3}" -f $stateText,$localAddress,$localPort,$pidValue)
    if ($pidValue -match '^\d+$' -and [int]$pidValue -gt 0) {
        try {
            $proc = Get-Process -Id ([int]$pidValue) -ErrorAction Stop
            Add-ReportLine "TCP_ROW_PID_PROCESS=PID_$pidValue;PROCESS_NAME=$($proc.ProcessName)"
        } catch {
            Add-ReportLine "TCP_ROW_PID_PROCESS=PID_$pidValue;PROCESS_STATUS=NOT_FOUND"
        }
    }
}

# 6. Existing PID/ops record inventory under the configured runtime ops directory only.
if ($null -ne $opsRoot -and (Test-Path -LiteralPath $opsRoot -PathType Container)) {
    $recordFiles = @(Get-ChildItem -LiteralPath $opsRoot -File -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match '(?i)(consumer|pid)' } | Select-Object -First 20)
    Add-ReportLine "OPS_ROOT_CANDIDATE_FILE_COUNT=$($recordFiles.Count)"
    foreach ($file in $recordFiles) {
        Add-ReportLine "OPS_ROOT_CANDIDATE_FILE=$($file.Name)"
        if ($file.Extension -eq '.json') {
            $pidValue = Get-SafeJsonPid -Path $file.FullName
            if ($pidValue -match '^\d+$') {
                $exists = $false
                try { Get-Process -Id ([int]$pidValue) -ErrorAction Stop | Out-Null; $exists = $true } catch { $exists = $false }
                Add-ReportLine "PID_RECORD=$($file.Name);PID=$pidValue;PROCESS_PRESENT=$exists"
            } else {
                Add-ReportLine "PID_RECORD=$($file.Name);SAFE_PID_STATUS=$pidValue"
            }
        }
    }
} else {
    Add-ReportLine 'OPS_ROOT_PID_RECORD_INVENTORY=NOT_AVAILABLE'
}

# 7. Check known prior issue-specific diagnostic logs; show only bounded relevant lines with redaction.
$relevantPattern = '(?i)(18766|LISTENER|NO_LISTENER|PID|diagnostics/market-ingest|markets/KOSPI/snapshot|markets/KOSDAQ/snapshot|HTTP.?404|market.?capture|SOURCE_HEAD|BRANCH|HEAD)'
foreach ($logPath in $KnownEvidenceLogs) {
    if (-not (Test-Path -LiteralPath $logPath -PathType Leaf)) {
        Add-ReportLine "KNOWN_LOG=NOT_FOUND;NAME=$(Split-Path -Leaf $logPath)"
        continue
    }
    $item = Get-Item -LiteralPath $logPath
    Add-ReportLine "KNOWN_LOG=FOUND;NAME=$($item.Name);BYTES=$($item.Length);LAST_WRITE_UTC=$($item.LastWriteTimeUtc.ToString('o'))"
    try {
        $matches = @(Select-String -LiteralPath $logPath -Pattern $relevantPattern -ErrorAction Stop | Select-Object -Last 8)
        Add-ReportLine "KNOWN_LOG_RELEVANT_LINE_COUNT=$($matches.Count);NAME=$($item.Name)"
        foreach ($match in $matches) {
            $safeLine = Redact-LogLine -Line ([string]$match.Line)
            if ($safeLine.Length -gt 500) { $safeLine = $safeLine.Substring(0,500) + '[TRUNCATED]' }
            Add-ReportLine "KNOWN_LOG_LINE=$($item.Name);$safeLine"
        }
    } catch {
        $Partial = $true
        Add-ReportLine "KNOWN_LOG_READ_STATUS=BLOCKED_$($_.Exception.GetType().Name);NAME=$($item.Name)"
    }
}

Add-ReportLine "RUN_ROOT=$RunRoot"
Add-ReportLine "REPORT_PATH=$ReportPath"
if ($Partial) {
    Add-ReportLine 'PREFLIGHT_STATUS=PARTIAL_REVIEW_REQUIRED'
    Add-ReportLine 'EXIT_CODE=12'
    $script:ReportLines | Set-Content -LiteralPath $ReportPath -Encoding UTF8
    exit 12
}
Add-ReportLine 'PREFLIGHT_STATUS=COMPLETE_READ_ONLY'
Add-ReportLine 'HTTP_PROBE_AUTHORIZED_BY_THIS_SCRIPT=NO'
Add-ReportLine 'EXIT_CODE=0'
$script:ReportLines | Set-Content -LiteralPath $ReportPath -Encoding UTF8
exit 0
