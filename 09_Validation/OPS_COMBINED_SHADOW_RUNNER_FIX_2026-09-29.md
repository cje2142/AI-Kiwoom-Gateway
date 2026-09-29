# Combined OpenAPI+ / REST Shadow Runner Fix

Date: 2026-09-29
Result: FIX PASS / FRESH 30-MIN COMBINED RUN NEXT
Base commit: 599718facf5158284d19590993c0b48d795a8fee

## Context

The first combined Production attempt used run id:

- 20260929_100219_9867ceb4

OpenAPI+ was READY / PRODUCTION / realtime registered and realtime events were
flowing normally. The combined run was intentionally stopped after the first
REST probe runner failed before a valid REST result could be produced.

This attempt is INVALID as a REST API validation result. It does not establish
a broker REST failure.

## Observed first-attempt evidence

OpenAPI+ realtime samples were healthy before stop:

- overall: READY
- ServerType: PRODUCTION
- RealtimeRegistered: true
- ExecutionEnabled: false
- sample event deltas included 141 and 139 realtime events
- no overflow
- no truncation

The REST probe created a zero-byte SQLite path and terminated before a valid
capture manifest was produced.

Combined verdict correctly became REVIEW_REQUIRED.

## Root cause

Two local runner defects were identified:

1. The REST validation Python tool was launched without forcing repository root
   as the working directory. The tool uses repository-relative schema paths.
2. Ops.Common.ps1 sets ErrorActionPreference=Stop. Invoking Python directly
   with merged stderr allowed a native stderr record to terminate the runner
   before controlled exit-code handling.

These are local orchestration defects, not evidence of Kiwoom REST API failure.

## Fix

run_rest_shadow_series.ps1 now:

- resolves the configured read-only market snapshot capture tool
- resolves the Python executable explicitly
- launches Python using Start-Process
- sets WorkingDirectory to repository root
- redirects stdout and stderr to separate local files
- waits for the child and records its numeric exit code
- continues series accounting even when a probe fails

REST Shadow policy is now fixed in ops_config_v0.1.json:

- interval: 600 seconds
- requests per probe: 6 read-only market-data requests
- capture tool: market snapshot Production read-only tool
- credentials: SECURE_INTERACTIVE_PROCESS_ONLY
- credential persistence: false

The combined launcher continues to require:

- READY
- PRODUCTION
- realtime registration
- runtime execution safety
- ExecutionEnabled=false
- OrdersAuthorized=false

Credentials are entered with masked SecureString prompts and are cleared from
the launcher environment in finally.

## Regression

- PowerShell parse: PASS
- Ops tests: 23 PASS
- full Gateway regression: 211 PASS
- existing Starlette/httpx deprecation warning only
- runtime_data evidence remains gitignored
- execution/order capability added: none

## Decision

Runner defect is fixed and the failed first attempt is classified as an invalid
combined validation attempt.

Next action: start a fresh 30-minute combined Production run using the corrected
committed runner.
