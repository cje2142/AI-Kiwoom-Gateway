# Issue #22 — follow-up diagnostic state after failed fresh-input attempt
Date: 2026-10-29 KST
Source: operator-provided output of read-only diagnostic command
Status: READ-ONLY DIAGNOSTIC PARTIAL; CAPTURE NOT VALIDATED

## Confirmed from the latest operator output

- Timestamp of diagnostic: 2026-10-29 16:54:32 +09:00.
- `KIWOOM_APP_KEY` presence: false. `KIWOOM_APP_SECRET` presence: false. Secret values were not printed.
- Temporary candidate checkout exists at `C:\\Users\\CJE\\AppData\\Local\\Temp\\AI-Kiwoom-Gateway-Issue22-FreshInput-20261029T075009Z`.
- Its `git rev-parse HEAD` returned exit 0 and exact HEAD `448a83c698b6a4da117aee67a7e5f867aaf7c2ee`.
- Its `git status --short --branch` returned exit 0 with `## HEAD (no branch)`; no working tree changes were shown.
- Artifact directory exists at `C:\\Users\\CJE\\AppData\\Local\\Temp\\AI-Kiwoom-Gateway-Issue22-FreshInput-Logs-20261029T075009Z`.
- `install.log` exists, size 12,020 bytes, last write 2026-10-29 16:50:38.405 +09:00.
- The expected `clone.log`, `checkout.log`, `capture.log`, and `metadata-audit.log` were not found at the expected artifact paths.
- The recursive file listing under the run validation directory was visually truncated by table formatting, so it does not establish whether a manifest or partial DB exists or their exact paths.
- The expected capture log cannot be inspected because it does not exist at the displayed path. The original uploaded transcript has only the first line of a Python traceback and not its exception class/message/stack. Exact capture exception and whether a provider HTTP request was dispatched remain UNKNOWN.
- The earlier transcript reports that the capture command failed, then later manifest/audit logic ran with empty/invalid variables. Those outputs are not valid evidence of six captures, a fresh DB, or source freshness.

## Adjudication

- Candidate source pin and clean isolated checkout: PASS.
- Editable package installation: PASS.
- Credential preflight: FAIL (both required environment variables absent).
- Time-window preflight: FAIL (the run was attempted at approximately 16:50 KST, outside the recommended 09:05–09:10 KST capture window).
- Capture: FAILED / NO VALID MANIFEST PROVEN.
- Fresh-input gate: NOT PASSED.
- KOSPI/KOSDAQ runtime recovery: NOT PROVEN.

## Next action — read-only diagnosis only

A single further read-only PowerShell inspection should:
1. enumerate every file under the run's `runtime_data/validation` and artifact directories with exact full path, size and last-write time (no file contents);
2. display only the latest relevant PowerShell error metadata/exception text from the current shell if still available, taking care not to print environment-variable values or secrets;
3. verify only boolean credential presence and the exact Git HEAD/status.

Do not invoke capture or provider requests, open/read Raw DB contents, retry, remove partial artifacts, change official config, or touch canonical checkout `D:\\chatgpr\\AI-Kiwoom-Gateway`. If there is a partial Raw DB from this failed attempt, preserve it but do not treat it as a current valid input and do not reuse it.

## Prevent recurrence in the next approved capture attempt

- Run all preflight and capture commands from one saved `.ps1` script, not line-by-line interactive fragments; any failed preflight must terminate before creating a checkout or launching Python.
- Use a verified trading-day and 09:05–09:10 KST time gate.
- Require both credentials present without printing their values.
- Use `Start-Process -Wait -PassThru -RedirectStandardOutput -RedirectStandardError` (or an equivalent mechanism that preserves native stdout/stderr and the real process exit code) for the Python capture, rather than allowing PowerShell's native-stderr error preference to interrupt logging.
- Stop immediately on a nonzero capture exit; do not execute manifest or DB-audit code afterwards.
- A new attempt must use a new run-scoped directory and empty new DB. Never reuse or continue the failed attempt's DB.

## Invariants

Keep max age at 300 seconds; keep official capture config disabled; keep `execution_enabled=false` and `orders_authorized=false`; no Actions, no main mutation, no PR #56/#57 mutation or merge, keep PR #61 Draft/Open/Unmerged, and keep Issue #22 open.
