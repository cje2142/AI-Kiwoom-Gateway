# AI-Kiwoom-Gateway Issue #22 — New Chat Handoff V8
Date: 2026-10-27 KST
Repository: cje2142/AI-Kiwoom-Gateway
Issue: #22 — Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ
Issue status: OPEN
Recovery: NOT_DECLARED_OPERATOR_REVIEW_REQUIRED

V8 supersedes the next-action instructions in V7 while preserving the prior evidence. The second local invocation again emitted the exact old `python -c` SyntaxError. The uniquely named corrected v2 script was saved to prevent reuse of the stale local filename. The database diagnostic has still NOT run to completion.

## 1. Read first
1. [Handoff V6 — report triage/source analysis](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V6.md)
2. [Handoff V7 — first launch fix](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V7.md)
3. [Issue #22 comment recording repeated stale-copy execution](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
4. [New uniquely named v2 script](../scripts/Issue22-Ka90005-FailureDiagnosis-ReadOnly-v2-2026-10-27.ps1)

## 2. Repeated output interpretation

The operator's next execution again showed:
- `File "<string>"`
- malformed `if unsupported` line and `SyntaxError: expected ':'`
- prior output marker `OUTPUT_FILES_WRITTEN=0`
- Python exit code 1.

The verified GitHub script at commit `10a45512e8e9965b20a9088e4f35ef38f89023ce` no longer contains `python -c $PythonWorker`; it executes the Python worker from a unique temporary `.py` file and emits the markers `REPORT_OR_EVIDENCE_FILES_WRITTEN=0`, `TEMP_WORKER_FILE=CREATED_FOR_EXECUTION`, and `TEMP_WORKER_CLEANUP=REMOVED`. Therefore, the operator's local file did not reflect the corrected commit (or was not replaced). This second attempt did not reach data diagnosis. Do not interpret it as an input/data failure.

## 3. New versioned script

New script:
[Issue22-Ka90005-FailureDiagnosis-ReadOnly-v2-2026-10-27.ps1](../scripts/Issue22-Ka90005-FailureDiagnosis-ReadOnly-v2-2026-10-27.ps1)

Commit:
`86bb767bc0ac1c4142e1ccac255073e0ce3e29fb`.

The script has a distinct name to avoid stale-file collision and is identical in scope to the corrected version:
- exact DB path, expected size/last-write time and fixed clean source checkout/HEAD are revalidated;
- SQLite opened with URI `mode=ro`, `PRAGMA query_only=ON`;
- SELECT restricted to two `ka90005` rows;
- payload integrity checked before pinned pure normalization;
- only allowlisted market codes/redaction marker, shape-status categories, exception class names and controlled reason codes are printed;
- no report/evidence files, DB writes/copy, network/provider/OAuth, Consumer/Poller, config, cursor/checkpoint or GitHub Actions operation.
- Python is invoked from a GUID-named .py temporary file in `%TEMP%`; a finally block removes it. Cleanup failure produces exit 12 and an exception-type-only message.

## 4. Mandatory local version check before the one permitted run

Save the new v2 script as:
`%USERPROFILE%\Downloads\Issue22-Ka90005-FailureDiagnosis-ReadOnly-v2-2026-10-27.ps1`

Use this single PowerShell block. It inspects the downloaded script text and refuses to run it unless all corrected markers are present and the old `python -c` invocation is absent. Only if the check passes will it execute the v2 diagnostic once:

```powershell
$ErrorActionPreference = 'Stop'
$Script = Join-Path $env:USERPROFILE 'Downloads\Issue22-Ka90005-FailureDiagnosis-ReadOnly-v2-2026-10-27.ps1'
if (-not (Test-Path -LiteralPath $Script -PathType Leaf)) { throw 'V2_SCRIPT_NOT_FOUND' }
$Text = Get-Content -LiteralPath $Script -Raw
$Required = @(
  '& python $WorkerTempPath $DbPath',
  'REPORT_OR_EVIDENCE_FILES_WRITTEN=0',
  'TEMP_WORKER_FILE=CREATED_FOR_EXECUTION',
  'TEMP_WORKER_CLEANUP='
)
$Missing = @($Required | Where-Object { $Text.IndexOf($_, [System.StringComparison]::Ordinal) -lt 0 })
if ($Missing.Count -gt 0) {
  $Missing | ForEach-Object { Write-Output "MISSING_REQUIRED_MARKER=$_"}
  throw 'LOCAL_SCRIPT_NOT_CORRECTED_V2'
}
if ($Text.Contains('& python -c $PythonWorker')) { throw 'OLD_PYTHON_C_INVOCATION_FOUND' }
Write-Output 'LOCAL_SCRIPT_VERSION_CHECK=PASS'
Get-FileHash -LiteralPath $Script -Algorithm SHA256
powershell.exe -NoProfile -ExecutionPolicy Bypass -File $Script
Write-Output "DIAG_PROCESS_EXIT_CODE=$LASTEXITCODE"
```

This check does not read the DB or source checkout. It is only a guard against repeatedly invoking the old downloaded file. The nested script itself will validate the exact DB metadata and source pin again.

Expected correct-run markers:
- `LOCAL_SCRIPT_VERSION_CHECK=PASS`
- `DIAG_MODE=EXACT_DB_TWO_KA90005_ROWS_READ_ONLY`
- two sanitized `ROW:` lines and controlled `NORMALIZATION_REASON_CODE`
- `TEMP_WORKER_CLEANUP=REMOVED`
- `NETWORK_REQUESTS=0`, `CONSUMER_OR_POLLER_ACTIONS=0`
- `TRIAGE_STATUS=TARGETED_READ_ONLY_DIAG_COMPLETE`

Exit 0 is diagnostic completion only. If local version check fails, do not run anything else; return its output. If DB metadata/source-pin preflight fails or temporary cleanup fails, preserve the output and stop.

## 5. Prior gates remain unchanged

The last completed data analysis is still the report-only triage:
- six payload integrity checks passed;
- normalization 4 PASS / 2 FAIL, the two failed rows are `ka90005`;
- four generated events all had `source_time_quality=MISSING` and `gate_action=DEGRADED`;
- all six received-at age estimates were ~88,482 seconds (~24.6 hours); 300-second freshness reference failed;
- manifest NOT_FOUND; decision eligibility BLOCKED.
- The prior audit helper's ka90005 market-pair mapping is not conclusive because it used another endpoint's 0/1 convention.
- Actual ka90005 normalization root cause, Consumer 404 root cause, and recovery remain unproven.

Issue #22 remains OPEN; recovery stays `NOT_DECLARED_OPERATOR_REVIEW_REQUIRED`. No GitHub Actions, main update, PR merge/retarget, provider/production/OAuth request, Consumer/Poller lifecycle action, DB write/copy, cursor/checkpoint mutation, config write, or evidence cleanup was performed.
