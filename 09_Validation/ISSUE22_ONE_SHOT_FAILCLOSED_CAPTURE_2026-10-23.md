# Issue #22 — one-shot fail-closed Production capture preparation

Date: 2026-10-23 KST

## Authorization boundary

The owner approved **preparing** the local command for one bounded read-only Production capture, with execution to be confirmed separately after reviewing the command. This is not authorization to execute now, merge any PR, change Ops config, or start/stop/restart the Consumer or Adapter. No Production request was made while preparing this change.

## Fixed limits

- At most six market-data transport attempts total: KOSPI and KOSDAQ × `ka90005`, `ka20001`, `ka10051`.
- At most one OAuth token attempt.
- Shared hard ceiling: seven HTTP attempts total (token + market-data). The prior request-budget note correctly states six total HTTP attempts cannot cover one token plus six data calls.
- Every attempted request consumes budget, including failures. No retry is configured.
- Only HTTPS `api.kiwoom.com` token path `/oauth2/token` and the three verified read-only market endpoint paths/API IDs are allowed.
- Any non-200 response, HTTP 429, transport exception/timeout, failed persistence/read-back, provider return_code other than zero, or freshness failure stops further market requests immediately.
- Maximum accepted capture age is 300 seconds; time-zone-naive, invalid, negative, or stale timestamps fail closed.
- Each run uses a unique SQLite database and manifest inside `runtime_data/validation/issue22_readonly_capture_<UTC stamp>_<run suffix>/` in the isolated checkout. A unique O_EXCL one-use guard is consumed before DB initialization/network access. Existing output/guard paths are refused.
- Credentials are read from the current process environment only and never printed or persisted in the manifest.
- `execution_enabled=False`; no order/account endpoints are allowlisted; no Ops config writes and no Consumer/Adapter lifecycle operations.

## Candidate runner

`09_Validation/tools/capture_market_snapshot_production_readonly_failclosed.py`

The script is deliberately separate from the existing main capture tool so the candidate can be reviewed/tested in a Draft PR without changing `main`. Offline validation must not invoke this runner.

## Before a separately approved execution

1. Validate the pinned candidate in an isolated clone; run the new focused tests and `git diff --check`.
2. Review the exact command, clone path, DB path convention and one-use guard path.
3. Obtain a separate explicit go-ahead from the owner immediately before a single invocation.
4. After invocation, inspect the manifest and DB offline. A failed or partial run consumes its one-use guard; do not retry or reuse it. Any later attempt requires a new explicit approval and new guard.

## Success definition

Only six persisted captures (one for each market/endpoint pair), HTTP 200 and provider return_code 0 for every item, each received_at age within 0–300 seconds, no failure reason, no finalization errors, no more than one token attempt and no more than six data attempts can produce `MARKET_SNAPSHOT_PRODUCTION_CAPTURE_PASS`. Otherwise the run is incomplete and Issue #22 remains open.

This capture provides fresh source evidence only. It does not configure, restart, or prove the live Consumer routes are healthy.
