# AI-Kiwoom-Gateway Issue #22 — sanitized read-only audit-report triage
# Reads only the existing audit-report.json; does not access the SQLite DB, source checkout, network, or runtime.
$ErrorActionPreference = 'Stop'
$ReportPath = 'D:\chatgpr\Issue22-RawCapture-ReadOnlyAudit-20261027-102439-5d2eaad3\audit-report.json'
$ExpectedDbPath = 'D:\chatgpr\Issue22-BoundedProductionCapture-REUSE-v4-20261026-094952-77dd746f\raw.sqlite3'
$ExpectedSourceHead = 'cc4d749c024caf7a659a876cbb8f28470c81b33b'

try {
    if (-not (Test-Path -LiteralPath $ReportPath -PathType Leaf)) {
        throw 'EXISTING_AUDIT_REPORT_NOT_FOUND'
    }
    $ReportItem = Get-Item -LiteralPath $ReportPath -Force
    if (($ReportItem.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw 'AUDIT_REPORT_IS_REPARSE_POINT'
    }

    $Report = Get-Content -LiteralPath $ReportPath -Raw -Encoding UTF8 | ConvertFrom-Json
    if ([string]$Report.database_path -ne $ExpectedDbPath) {
        throw 'REPORT_DB_PATH_MISMATCH'
    }
    if ([string]$Report.source_pin_expected -ne $ExpectedSourceHead) {
        throw 'REPORT_SOURCE_PIN_MISMATCH'
    }
    if ([string]$Report.schema_version -ne '1.0') {
        throw 'UNSUPPORTED_REPORT_SCHEMA'
    }
    if (@($Report.rows).Count -ne 6) {
        throw 'EXPECTED_SIX_ROW_SUMMARIES_NOT_FOUND'
    }

    $SafetyChecks = @(
        [pscustomobject]@{ Name = 'SQLITE_URI_MODE_RO'; Pass = ($Report.safety.sqlite_uri_mode_ro -eq $true) }
        [pscustomobject]@{ Name = 'PRAGMA_QUERY_ONLY_ON'; Pass = ($Report.safety.pragma_query_only_on -eq $true) }
        [pscustomobject]@{ Name = 'DATABASE_WRITE_NOT_ATTEMPTED'; Pass = ($Report.safety.database_write_attempted -eq $false) }
        [pscustomobject]@{ Name = 'NETWORK_NOT_REQUESTED'; Pass = ($Report.safety.network_request_made -eq $false) }
        [pscustomobject]@{ Name = 'PROVIDER_OAUTH_NOT_CALLED'; Pass = ($Report.safety.provider_or_oauth_called -eq $false) }
        [pscustomobject]@{ Name = 'CONSUMER_POLLER_NOT_STARTED'; Pass = ($Report.safety.consumer_or_poller_started -eq $false) }
        [pscustomobject]@{ Name = 'CURSOR_NOT_CHANGED'; Pass = ($Report.safety.cursor_selected_or_changed -eq $false) }
        [pscustomobject]@{ Name = 'CANONICAL_CHECKOUT_NOT_TOUCHED'; Pass = ($Report.safety.canonical_checkout_touched -eq $false) }
    )
    $SafetyFailures = @($SafetyChecks | Where-Object { -not $_.Pass })

    Write-Output 'TRIAGE_MODE=EXISTING_JSON_ONLY_READ_ONLY'
    Write-Output "REPORT_PATH=$ReportPath"
    Write-Output "REPORT_SIZE_BYTES=$($ReportItem.Length)"
    Write-Output "SOURCE_PIN=$($Report.source_pin_expected)"
    Write-Output "ORIGINAL_AUDIT_STATUS=$($Report.audit_status)"
    Write-Output "SQLITE_QUICK_CHECK=$($Report.sqlite_quick_check)"
    Write-Output "SCHEMA_STATUS=$($Report.schema_status)"
    Write-Output "MANIFEST_STATUS=$($Report.manifest_status)"
    Write-Output "CONTENT_INTEGRITY_AND_NORMALIZATION_STATUS=$($Report.content_integrity_and_normalization_status)"
    Write-Output "RAW_ROWS_TARGETED=$($Report.raw_rows_targeted)"
    Write-Output "NORMALIZATION_PASS=$($Report.normalization_pass)"
    Write-Output "NORMALIZATION_FAIL=$($Report.normalization_fail)"
    Write-Output "SOURCE_TIME_QUALITY_COUNTS=$(
        if ($Report.source_time_quality_counts) {
            (@($Report.source_time_quality_counts.PSObject.Properties | ForEach-Object { '{0}:{1}' -f $_.Name, $_.Value }) -join ',')
        } else { 'UNAVAILABLE' }
    )"
    Write-Output "QUALITY_GATE_ACTION_COUNTS=$(
        if ($Report.quality_gate_action_counts) {
            (@($Report.quality_gate_action_counts.PSObject.Properties | ForEach-Object { '{0}:{1}' -f $_.Name, $_.Value }) -join ',')
        } else { 'UNAVAILABLE' }
    )"
    Write-Output "MISSING_MARKET_ENDPOINT_PAIRS=$(@($Report.missing_market_endpoint_pairs) -join ',')"
    Write-Output "SOURCE_TIME_FRESHNESS_STATUS=$($Report.source_time_freshness_status)"
    Write-Output "RECEIVED_AT_300_SECOND_REFERENCE_STATUS=$($Report.received_at_300_second_reference_status)"
    Write-Output "DECISION_ELIGIBILITY=$($Report.decision_eligibility)"
    Write-Output "SAFETY_CHECKS=$(@($SafetyChecks | ForEach-Object { '{0}:{1}' -f $_.Name, $(if ($_.Pass) { 'PASS' } else { 'FAIL' }) }) -join ',')"
    Write-Output "SAFETY_CHECK_FAILURE_COUNT=$($SafetyFailures.Count)"
    Write-Output 'SANITIZED_ROW_DETAILS_BEGIN'
    foreach ($Row in @($Report.rows | Sort-Object { [long]$_.store_sequence })) {
        $Sequence = if ($null -ne $Row.store_sequence) { [string]$Row.store_sequence } else { 'UNAVAILABLE' }
        $Endpoint = if ($null -ne $Row.source_endpoint) { [string]$Row.source_endpoint } else { 'UNAVAILABLE' }
        $Market = if ($null -ne $Row.derived_market) { [string]$Row.derived_market } else { 'UNAVAILABLE' }
        $Context = if ($null -ne $Row.request_context_market_mapping) { [string]$Row.request_context_market_mapping } else { 'UNAVAILABLE' }
        $Integrity = if ($null -ne $Row.payload_integrity) { [string]$Row.payload_integrity } else { 'UNAVAILABLE' }
        $IntegrityError = if ($null -ne $Row.payload_error_type) { [string]$Row.payload_error_type } else { 'NONE' }
        $Normalization = if ($null -ne $Row.normalization) { [string]$Row.normalization } else { 'UNAVAILABLE' }
        $NormalizationError = if ($null -ne $Row.normalization_error_type) { [string]$Row.normalization_error_type } else { 'NONE' }
        $Events = if ($null -ne $Row.normalized_market_event_count) { [string]$Row.normalized_market_event_count } else { 'UNAVAILABLE' }
        $Age = if ($null -ne $Row.received_at_age_seconds_at_audit) { [string]$Row.received_at_age_seconds_at_audit } else { 'UNAVAILABLE' }
        $Age300 = if ($null -ne $Row.received_at_within_300_second_reference) { [string]$Row.received_at_within_300_second_reference } else { 'UNAVAILABLE' }
        $MissingSourceTime = if ($null -ne $Row.missing_or_unverified_source_time_event_count) { [string]$Row.missing_or_unverified_source_time_event_count } else { 'UNAVAILABLE' }
        Write-Output ("ROW: SEQ={0}; ENDPOINT={1}; MARKET={2}; CONTEXT_MAP={3}; INTEGRITY={4}; INTEGRITY_ERROR_TYPE={5}; NORMALIZATION={6}; NORMALIZATION_ERROR_TYPE={7}; EVENTS={8}; RECEIVED_AGE_SECONDS={9}; AGE_300S={10}; MISSING_OR_UNVERIFIED_SOURCE_TIME_EVENTS={11}" -f $Sequence, $Endpoint, $Market, $Context, $Integrity, $IntegrityError, $Normalization, $NormalizationError, $Events, $Age, $Age300, $MissingSourceTime)
    }
    Write-Output 'SANITIZED_ROW_DETAILS_END'
    Write-Output 'REPORT_CONTENT_WRITTEN=NO'
    Write-Output 'DATABASE_READ=NO'
    Write-Output 'NETWORK_REQUESTS=0'
    Write-Output 'CONSUMER_OR_POLLER_ACTIONS=0'

    if ($SafetyFailures.Count -gt 0) {
        Write-Output 'TRIAGE_STATUS=SAFETY_ASSERTION_REVIEW_REQUIRED'
        Write-Output 'TRIAGE_EXIT_CODE=12'
        exit 12
    }

    Write-Output 'TRIAGE_STATUS=REPORT_DETAIL_EXTRACTION_PASS'
    Write-Output 'NOTE=TRIAGE_PASS_IS_NOT_AUDIT_PASS_AND_DOES_NOT_CLEAR_DECISION_BLOCK'
    Write-Output 'TRIAGE_EXIT_CODE=0'
    exit 0
}
catch {
    Write-Output 'TRIAGE_STATUS=BLOCKED_OR_REPORT_PARSE_ERROR'
    Write-Output ("ERROR_TYPE={0}" -f $_.Exception.GetType().FullName)
    Write-Output 'TRIAGE_EXIT_CODE=20'
    exit 20
}
