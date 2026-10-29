# Issue #22 — raw DB metadata found; traceback still incomplete
Date: 2026-10-29 KST
Source: operator-provided follow-up PowerShell diagnostic output
Status: CAPTURE NOT VALIDATED

## New evidence

- Candidate worktree: `C:\\Users\\CJE\\AppData\\Local\\Temp\\AI-Kiwoom-Gateway-Issue22-FreshInput-20261029T075009Z`.
- `git rev-parse HEAD`: exit 0, `448a83c698b6a4da117aee67a7e5f867aaf7c2ee`.
- `git status --short --branch`: exit 0, clean detached HEAD.
- Required credentials are absent at the observed preflight: `KIWOOM_APP_KEY` and `KIWOOM_APP_SECRET` both false. No values were printed.
- Run-scoped Raw SQLite file exists and was reported at 114,688 bytes, last write 2026-10-29 16:50:39 +09:00. Its derived path is:
  `C:\\Users\\CJE\\AppData\\Local\\Temp\\AI-Kiwoom-Gateway-Issue22-FreshInput-20261029T075009Z\\runtime_data\\validation\\market_snapshot_production_20261029T075039Z\\raw.sqlite3`.
- Artifact directory contains `audit_metadata.py` (2,010 bytes) and `install.log` (12,020 bytes). Expected `capture.log`, `clone.log`, `checkout.log`, and `metadata-audit.log` were not listed.
- PowerShell `$Error` contains `NativeCommandError` records whose message is only `Traceback (most recent call last):`; the traceback body was not recovered in the diagnostic output.
- No manifest path was found and downstream checks operated on empty/invalid variables. The Raw DB's existence/size alone does not establish any successful capture rows, valid data, freshness, or whether an HTTP request was dispatched.

## Script-order interpretation (static code only)

The reviewed capture script creates the run directory, opens/initializes the SQLite schema, and creates a capture session before it begins the collector loop. Therefore a DB file can exist even when capture fails before any persisted capture. This static call order does not prove the actual DB contents or the exact point at which this run failed. Do not open/query the DB contents in the current diagnostic stage.

## Current gate

- Candidate checkout pin/cleanliness: PASS.
- Editable install: PASS.
- Time preflight: FAIL.
- Credentials preflight: FAIL.
- Capture/manifest/six persisted captures: NOT PROVEN.
- Source timestamp <= 300 seconds: NOT PROVEN.
- Current-input gate: NOT PASSED.
- KOSPI/KOSDAQ Consumer recovery: NOT PROVEN.

## Next diagnostic — inspect existing PowerShell error records only

In the same PowerShell session, inspect a bounded window of the recent `$Error` entries around each `NativeCommandError` traceback record, preserving index order and redacting environment-secret/token-like assignments. Do not print any environment variable values. If the session has since changed/closed and the stack is no longer retained, report that the exact exception is unavailable rather than rerunning capture.

Also print exact path/size/time metadata for the one run-scoped `raw.sqlite3` and enumerate all files under the run validation/artifact directories; do not open the DB or any payload content. Preserve the file and do not reuse it as a current input.

## Prevention for a later separately scheduled capture

- Ensure required environment variables are present without echoing their values, and enforce the time gate before any clone/installation/provider action.
- Use one saved PowerShell script that terminates as a whole on failed preflight.
- Capture Python stdout/stderr to separate files and obtain the real exit code from a waited process; do not let PowerShell native-stderr handling mask the original exception.
- Do not run manifest parsing/DB checks if capture exit is nonzero or manifest missing.
- A later attempt must use a new run directory/database and must not query or reuse this failed DB.

## Guardrails

Do not change canonical checkout `D:\\chatgpr\\AI-Kiwoom-Gateway`; preserve all its modifications/untracked files. No Actions; no main edits; no PR #56/#57 changes or merges; keep PR #61 Draft/Open/Unmerged; keep official capture config disabled, `execution_enabled=false`, `orders_authorized=false`, freshness ceiling 300 seconds, and Issue #22 open.
