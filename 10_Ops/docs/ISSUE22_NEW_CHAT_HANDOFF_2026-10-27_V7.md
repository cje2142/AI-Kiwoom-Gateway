# AI-Kiwoom-Gateway Issue #22 — New Chat Handoff V7
Date: 2026-10-27 KST
Repository: cje2142/AI-Kiwoom-Gateway
Issue: #22 — Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ
Issue status: OPEN
Recovery: NOT_DECLARED_OPERATOR_REVIEW_REQUIRED

V7 preserves all previous handoffs. It records the failed first invocation of the focused ka90005 diagnostic and the corrected script. The initial failure is a script launch/quoting defect, not a database diagnosis. The corrected script has been saved and is not yet rerun by the operator.

## 1. Read first
1. [Handoff V5 — audit exit 12](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V5.md)
2. [Handoff V6 — triage result and endpoint-specific source analysis](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V6.md)
3. [Issue #22 record for this correction](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
4. [Corrected focused ka90005 diagnostic script](../scripts/Issue22-Ka90005-FailureDiagnosis-ReadOnly-2026-10-27.ps1)
5. [Pinned ka90005 normalizer](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/cc4d749c024caf7a659a876cbb8f28470c81b33b/04_Core/src/ai_kiwoom_gateway/normalizer/ka90005.py)

## 2. First invocation result — launch defect only

Operator command:
`powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\Downloads\Issue22-Ka90005-FailureDiagnosis-ReadOnly-2026-10-27.ps1"`

Observed output:
- Source pin check PASS; pinned HEAD was `cc4d749c024caf7a659a876cbb8f28470c81b33b`; separate source checkout clean.
- Exact DB metadata PASS.
- Scope message: only two `ka90005` rows.
- Network requests 0; Consumer/Poller actions 0.
- Python reported `SyntaxError: expected ':'` at a mangled `if unsupported` line; Python exit 1.

Interpretation: the diagnostic did not reach the intended database analysis. The earlier script invoked a multiline Python program with `python -c $PythonWorker $DbPath`. Windows PowerShell native-argument quoting did not preserve the embedded source as expected. Do not interpret this as data failure or normalization cause; no new diagnostic rows were obtained. The audit findings from the prior run remain unchanged.

## 3. Corrected script committed

Corrected script:
[Issue22-Ka90005-FailureDiagnosis-ReadOnly-2026-10-27.ps1](../scripts/Issue22-Ka90005-FailureDiagnosis-ReadOnly-2026-10-27.ps1)

Latest correction commit: `10a45512e8e9965b20a9088e4f35ef38f89023ce`.

Correction:
- Writes the embedded Python worker to a GUID-named temporary `.py` file under `%TEMP%`, then invokes `python <temporary-worker> <DB-path>` rather than passing multiline source via `-c`.
- Removes the temporary worker in `finally`; cleanup failure is fail-closed (exit 12) and prints only the cleanup exception class.
- Does not write report/evidence files, copy or alter the DB, or touch the canonical checkout.
- Retains metadata checks for exact DB size and last-write UTC, exact source HEAD and clean source checkout, SQLite URI `mode=ro`, and `PRAGMA query_only=ON`.
- Query remains restricted to exactly the two `ka90005` rows; payload integrity is verified before the pure pinned normalizer is invoked.
- Outputs only approved request market-code values (all other values redacted), safe date/amount-mode status, payload integrity status, exception type chain, and preapproved reason code. No raw payload, exception messages, capture/request IDs, secret values, or payload hashes are output.
- No network/provider/OAuth request, Consumer/Poller action, configuration change, cursor/checkpoint operation, or GitHub Actions use.

Note: this script now creates a *temporary source-code file* under `%TEMP%` solely to avoid PowerShell argument quoting corruption. That temporary file is removed in `finally`. No report/evidence file is written. Output includes `TEMP_WORKER_CLEANUP=REMOVED` on normal cleanup.

## 4. Next local action — download the corrected version and run once

Re-download/replace the old Downloads copy with the script content from the corrected GitHub link above, then run:
```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\Downloads\Issue22-Ka90005-FailureDiagnosis-ReadOnly-2026-10-27.ps1"
```

Verify these in output:
- `SOURCE_PIN_CHECK=PASS`
- `DB_METADATA_MATCH=PASS`
- `DIAG_MODE=EXACT_DB_TWO_KA90005_ROWS_READ_ONLY`
- two `ROW:` lines with an allowlisted `MRKT_TP` or redaction marker and controlled `NORMALIZATION_REASON_CODE`
- `TEMP_WORKER_CLEANUP=REMOVED`
- `NETWORK_REQUESTS=0`, `CONSUMER_OR_POLLER_ACTIONS=0`
- `TRIAGE_STATUS=TARGETED_READ_ONLY_DIAG_COMPLETE`

Exit 0 means the bounded diagnostic ran to completion only. It does not mean the rows passed quality/freshness or that market recovery is proven. If DB metadata/source pin preflight blocks, preserve the output and stop; do not bypass checks. If temporary cleanup fails, preserve the output and inspect the cleanup error type before any further action.

## 5. Existing data gates stay unchanged

The previous report-only triage remains the last completed data evidence:
- Six payload integrity checks passed.
- Normalization four passed / two failed; the two failures are the ka90005 rows.
- Four emitted events were `DEGRADED`, each with `source_time_quality=MISSING`.
- All six received_at ages were approximately 88,482 seconds (~24.6 hours); they fail the 300-second reference.
- Manifest NOT_FOUND; decision eligibility BLOCKED.
- The audit helper's ka90005 market-pair labels are not conclusive because it used the 0/1 map used by other endpoints. The targeted script checks the ka90005-specific enumerations. This helper issue alone does not establish the failure root cause.
- Consumer snapshot 404 root cause and integrated recovery remain NOT PROVEN.

Issue #22 stays OPEN; recovery remains `NOT_DECLARED_OPERATOR_REVIEW_REQUIRED`. No GitHub Actions, main change, PR merge/retarget, provider/production/OAuth request, Consumer/Poller lifecycle action, DB write/copy, cursor/checkpoint change, config write, or evidence cleanup was performed.
