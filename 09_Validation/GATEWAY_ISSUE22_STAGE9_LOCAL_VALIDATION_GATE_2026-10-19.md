# Gateway Issue #22 — Stage 9 Consolidated Local Validation Gate

Date: 2026-10-19 (KST)

## Purpose and disposition

This document closes the GitHub-only preparation portion of Big Stage 9. It defines one bounded local test batch to validate the Issue #22 market REST capture bridge. It is **not** evidence that tests ran or passed. The current branch remains unmerged and Issue #22 remains open until real local output and authorized runtime evidence are recorded.

Branch: `issue22-market-bridge-stage5`
Fixture correction commit: `2034de50baae78532da48803380066139d787549`; run validation at the latest `issue22-market-bridge-stage5` HEAD that is fetched immediately before execution.
Base: `main` at `9dc297d2691d4f394fbefbc2167c9f7687827a7b`

## One local validation batch

From repository root \`D:\chatgpr\AI-Kiwoom-Gateway\`, in the existing Python environment, run this single PowerShell block. It does not start, stop, or restart Adapter/Consumer, issue provider requests, run Actions, or intentionally change source/config files. **The log and test temporary files are directed inside the project root**. Python bytecode and pytest cache writes are disabled. Installed runtime/toolchain files outside the project are only used as existing inputs (read-only).

\`\`\`powershell
$ErrorActionPreference = 'Stop'
$root = 'D:\chatgpr\AI-Kiwoom-Gateway'
Set-Location $root

$validationRoot = Join-Path $root '09_Validation\local-runs\issue22-stage10'
New-Item -ItemType Directory -Force -Path $validationRoot | Out-Null
$originalTemp = $env:TEMP
$originalTmp = $env:TMP
$originalNoBytecode = $env:PYTHONDONTWRITEBYTECODE
$env:TEMP = $validationRoot
$env:TMP = $validationRoot
$env:PYTHONDONTWRITEBYTECODE = '1'

try {
  $log = Join-Path $validationRoot ("gateway-issue22-stage10-" + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.log')
  $tests = @(
    '08_Tests/unit/consumer/test_market_rest_bridge.py',
    '08_Tests/unit/consumer/test_market_runtime.py',
    '08_Tests/unit/consumer/test_market_snapshot_batch2.py',
    '08_Tests/unit/consumer/test_openapi_stock_bridge.py',
    '08_Tests/unit/consumer/test_openapi_stock_bridge_continuity.py',
    '08_Tests/unit/consumer/test_openapi_futures_bridge.py',
    '08_Tests/integration/test_market_consumer_api.py',
    '08_Tests/integration/test_consumer_api.py',
    '08_Tests/integration/test_consumer_api_batch2.py',
    '08_Tests/integration/test_stock_runtime_ingestion.py'
  )

  "PROJECT_ROOT=$root"
  "HEAD:"
  git rev-parse HEAD
  "Working tree before tests:"
  git status --short
  "Command: python -m pytest -q -p no:cacheprovider $($tests -join ' ')"
  python -m pytest -q -p no:cacheprovider $tests 2>&1 | Tee-Object -FilePath $log
  $testExit = $LASTEXITCODE
  "PYTEST_EXIT_CODE=$testExit"
  "LOG_PATH=$log"
  "Working tree after tests:"
  git status --short
} finally {
  $env:TEMP = $originalTemp
  $env:TMP = $originalTmp
  $env:PYTHONDONTWRITEBYTECODE = $originalNoBytecode
}
if ($testExit -ne 0) { throw "Selected Issue #22 test batch failed with exit code $testExit" }
\`\`\`

The target list uses existing checked-in test files plus the new market bridge test. If a listed file is genuinely absent at the checkout, stop and report the missing path; do not silently remove the target or broaden the run to unrelated tests. The command is expected to be run from the Stage 10 branch checkout, and the logged HEAD must match the branch commit under test. The log and any temp artifacts stay beneath \`D:\chatgpr\AI-Kiwoom-Gateway\`; do not paste secrets or full environment dumps into GitHub.


## Required result capture

Add a comment to Gateway Issue #22 containing:
- exact `git rev-parse HEAD`
- exact command run and test target list
- pytest summary and `PYTEST_EXIT_CODE`
- any failing test names and first actionable traceback lines
- sanitized post-test `git status --short`
- confirmation that no Actions, runtime restarts, production requests, or order operations were performed

A zero exit code means this selected local test batch passed for that checkout only. It does not prove current live market payload delivery.

## Static review checklist already performed on GitHub

- Branch has a separate four-file change set; it is not merged.
- Raw payload is verified by byte size and SHA-256 before parsing to existing normalizers.
- Raw DB reader uses SQLite read-only mode and checks the expected Raw schema columns.
- Automatic sequence-zero startup was removed. The operator must provide a non-negative `start_after_sequence`; there is no durable checkpoint or restart-safe exactly-once claim.
- Content-only fingerprint suppression was removed so distinct captures are not silently collapsed.
- Freshness is explicitly reported as `RECEIVED_AT_AGE_ONLY`; provider/source freshness remains unverified.
- Synthetic tests cover market/endpoint mapping, missing timestamps, invalid lineage/provider response, freshness rejection, Raw payload integrity, explicit sequence selection, and distinct observations.
- Follow-up static review found and corrected the test fixture's `capture_session` insert arity and required `gateway_version` value to match `schema_v0.1.sql` (six inserted columns; non-null gateway version). This is a source-level correction only; it has not been executed.
- Static review does not replace executable tests.

## Pass/fail and next gate

### Implementation test gate
PASS only if the above command exits 0 on the expected HEAD and the test output is preserved. Otherwise FAIL/BLOCKED; fix only concrete failures and repeat the same bounded batch.

### Runtime delivery gate (still separate)
After implementation tests pass, obtain approved read-only evidence from the already-running Consumer (no restart) for both `KOSPI` and `KOSDAQ`: snapshot and bundle status, quality component rows/event types, market keys, timezone-aware timestamps, source_time quality, gate actions, generation and snapshot_generation, and readiness. HTTP 200 or a partial snapshot is not equivalent to fully current, complete data. If the supported interface cannot expose needed evidence, record that instrumentation gap instead of asserting success.

### Frozen safety constraints
- `read_only=true`
- `execution_enabled=false`
- `orders_authorized=false`
- no GitHub Actions, no merge/rebase, no production endpoint activation, no Adapter/Consumer lifecycle operation, no order/account/amend/cancel operation
- no changes to frozen research policy, quality thresholds, or data contracts without separate explicit authorization

## Stage 9 status

**GitHub static correction and validation-plan update complete; local tests NOT RUN; validation NOT VERIFIED; merge BLOCKED.**

The only next engineering action is to run the one local batch above from this exact branch head and record its real output. Do not create another design substage before that result exists.
