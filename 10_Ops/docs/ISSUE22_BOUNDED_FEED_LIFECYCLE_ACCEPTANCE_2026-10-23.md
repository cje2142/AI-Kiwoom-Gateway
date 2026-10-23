# Issue #22 — Bounded feed lifecycle acceptance and single local verification plan

Date: 2026-10-23 KST
Status: review-only follow-up. No Production polling authorization.

## Purpose

This note closes the review gap between PR #32's bounded producer implementation and any future live Consumer maintenance. It is not a runtime enablement or approval to issue Kiwoom Production requests. The existing official ops config must remain unchanged.

## Pinned source under review

- Bounded feed implementation: `04_Core/src/ai_kiwoom_gateway/consumer/bounded_market_capture_feed.py`, blob `eecd4ddaeec1431c8bb8da2e69bd0351a310807d`
- Bounded feed synthetic tests: `08_Tests/unit/consumer/test_issue22_bounded_market_capture_feed.py`, blob `f7ae30712b2f888ed5e34a29c12bc7d1be93b540`
- Bounded feed CLI: `09_Validation/tools/run_market_capture_feed_bounded.py`, blob `7122f11577baaf31127bf3dc65b8f3a31d8f026d`
- Shared writer/poller tests: blob `1a8eef4316ffbf4fa16fcaea0a2437d50cfc53b3`
- Market bridge / rejection metrics: blob `44ce9a44bf3aeaf1c0b185e7529de59ac7f4a99c`
- Market REST bridge tests: blob `8d3c439f9de1127955f414d45e1692b759182d60`
- Canonical main ops config blob: `b285cd9077bd4435a627eb8cdad07ad77c58c061`

## Evidence already available

- PR #32 had a reported Windows isolated offline run with 57 focused tests passed, one deprecation warning, on its earlier validation HEAD. This evidence is offline-only and is not a live-recovery claim.
- The current canonical config pins `consumer.market_capture.enabled=false`, empty database path, `execution_enabled=false`, `orders_authorized=false`.
- Current live read-only evidence in the linked Issue #22 shows the active Consumer's health is READY but KOSPI/KOSDAQ snapshot and bundle calls return 404, quality event count is zero, and the active OpenAPI omits `/v1/diagnostics/market-ingest`.
- The feed writer implementation is finite, budgeted, uses one DB/session/writer/allocator per run, has HTTPS/host/endpoint allowlists, a run lock and persisted cooldown, and records sanitized run manifests. Its runner must not be invoked by this acceptance procedure.

## Additional acceptance coverage to close before live-operation review

The current bounded-feed tests cover request/token-budget enforcement, HTTPS/host/route checks, non-2xx/429 fail-stop, finite-limit validation, DB-path constraints, read-only existing-schema validation, integrity/freshness/sequence checks, exclusive lock and ownership, cooldown, invalid run-state handling, cleanup failure classification, atomic manifest writes, final manifest/run-state write failures, lock-release failure, and a persistent fail-closed gate for `FINALIZATION_PENDING`. These new lifecycle tests were authored on the current review branch but have not been executed.

Add/verify synthetic tests for all of the following in the same isolated validation branch:

1. Successful run finalizes its exact session as CLOSED and emits a pass manifest only if all six endpoint/market rows are persisted and validated.
2. Injected failure after session creation finalizes the session as CRASHED when possible; finalization failure is explicit and cannot overwrite the primary failure.
3. SQLite busy/locked, storage insert/commit failure and sequence allocator errors stop the run without a PASS verdict; sanitized manifest does not include payloads, credentials, headers or token material.
4. Failure of each cleanup resource (writer stop, transport close, store close, run-state persistence, lock release) produces a non-PASS outcome and does not remove a lock owned by another run.
5. Hard wall-clock deadline is enforced while awaiting token issue and endpoint requests; expired time stops before another network attempt. No unbounded wait/retry.
6. A failed HTTP attempt consumes the budget; HTTP 429 and other non-2xx stop without retry. Count token requests separately from data requests.
7. A stale/unknown run lock fails closed; malformed cooldown state fails closed; manual recovery instructions never recommend deleting an unverified lock automatically.
8. DB reopen preserves the global sequence allocator and prevents collisions. Poller is read-only (`mode=ro`, `query_only=ON`) and must not modify source Raw rows, sequence state or session state.
9. Both KOSPI and KOSDAQ each expose the exact three market event types after synthetic capture ingestion. Every stale, malformed, nonzero-return-code, hash/size mismatch or runtime rejection stays visible in a reason bucket and cannot promote a false fresh/complete snapshot.
10. Runtime rejection diagnostics clearly separate the rejection boundary from deeper runtime decision reasons. The historical count of 198 must not be retroactively classified as harmless.
11. Max requests/pass, max data requests/hour, max token requests, pass count, max runtime, capture age, interval and expected six-request arithmetic are validated as a consistent finite budget. No implicit default implies Production consent.
12. CLI help and blocked preflight can be tested without environment secrets and without invoking the Production runner; tests must use a fake transport and never read secret values.
13. **Manifest/state consistency under write failure:** the current review branch now uses a dedicated finalization protocol. It atomically writes a non-PASS manifest marker, persists `FINALIZATION_PENDING` state while holding the exclusive lock, releases the lock only after the pending cooldown gate is saved, then writes the final manifest before permitting a terminal run-state. `BOUNDED_FEED_PASS` is never persisted to the run-state before a final PASS manifest exists. Finalization failures attempt to mark artifacts aborted; `FINALIZATION_PENDING` fails closed indefinitely and requires manual review. Synthetic tests for atomic JSON replacement, successful commit ordering, initial/final manifest failure, final state-write failure, lock-release failure, and pending-state behavior were added but have **not yet been executed**.

14. **Grouped validation script security/reproducibility gate:** the earlier downloaded file was detected by Windows Defender as `Trojan:Win32/MalUri.A!cl` and removed. Do not restore or reuse that copy. After the currently running full scan completes with no active threats, review Protection History to confirm the prior file is still marked removed, verify the current GitHub script blob/hash before any run, and stop if Defender flags the current copy again. The grouped script now requires the explicit `-ConfirmFullScanCompletedNoThreats` acknowledgement before creating logs or a clone. This acknowledgement records the operator's scan result; it does not prove the earlier detection was a false positive. Do not add exclusions to force an execution.

These are acceptance requirements, not claims that all such tests already exist or pass.

## Operational gates (all separate from offline PASS)

- Owner explicitly sets maximum market data requests/hour, max token issue/refresh requests, time window, total duration, stop/error burst policy, 429/backoff policy, stale-data response, alerting and monitoring owner.
- The chosen schedule must remain within the freshness ceiling (currently at most 300 seconds) while preserving an explicitly approved request budget; do not infer a cadence from the illustrative 90 data requests/hour scenario.
- Define protected DB path and ACL, backup/retention, run/session identity, run-state/lock recovery, stop and rollback procedure.
- Define an isolated Consumer shadow-run plan with a new dedicated DB and free localhost port. The run must start and stop only its own process object and prove the existing Adapter/Consumer identities remain unchanged. No live port 18765/18766 control.
- A separate explicit maintenance authorization is required before enabling official config or restarting/reconfiguring Consumer. The bounded runner's own acknowledgment flag is not an approval by itself.
- Fresh live acceptance must show diagnostics route present, feed enabled with advancing cursor, zero unexpected stale/integrity/capture failures, verified accepted event counts, both market snapshots and bundles HTTP 200, fresh timestamps within gate, correct three event types per market, and an accurate non-BLOCK quality state.
- Issue #22 stays open until this evidence is recorded and reviewed.

## Single grouped local verification command (offline only)

After the full scan completes with no active threats, review Protection History and verify the old copy remains Removed. Download the current script from this Draft branch only if the file is not detected again. This launcher first compares the local file's Git blob SHA-1 with the pinned GitHub blob, then invokes the single grouped run. Any missing file/hash mismatch must stop the operation.

```powershell
$ErrorActionPreference = 'Stop'
$Script = Join-Path $env:USERPROFILE 'Downloads\\Issue22_BoundedFeed_Lifecycle_Offline_Validation_20261023.ps1'
$ExpectedScriptBlob = '2cbd6362a9d2f0d839221f9883d8fa3d0419e2fb'

if (-not (Test-Path -LiteralPath $Script)) {
    throw "Validation script not found: $Script"
}
$ActualScriptBlob = (& git.exe hash-object --no-filters -- $Script | Out-String).Trim()
if ($LASTEXITCODE -ne 0) { throw 'Could not compute the script Git blob hash.' }
if ($ActualScriptBlob -ne $ExpectedScriptBlob) {
    throw "Script hash mismatch; expected $ExpectedScriptBlob but got $ActualScriptBlob. Do not execute."
}

& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $Script -ConfirmFullScanCompletedNoThreats
if ($LASTEXITCODE -ne 0) {
    throw "Grouped offline validation failed with exit code $LASTEXITCODE"
}
```

The explicit acknowledgement records that the full scan reported no active threats; it does **not** prove the former Defender alert was a false positive. If Defender detects the current file again, stop and do not restore/exclude it.

Run the existing repository SafeOffline runner from the new isolated clone created by the attached script. The script should first verify exact branch and expected base/head, the canonical config blob, source blob pins and clean isolated worktree. Then run the targeted suite:

```powershell
python -m pytest -q 08_Tests/unit/consumer/test_issue22_bounded_market_capture_feed.py 08_Tests/unit/consumer/test_issue22_shared_writer_poller.py 08_Tests/unit/consumer/test_market_rest_bridge.py
```

Then run:

```powershell
10_Ops/scripts/validate_local.ps1 -Profile SafeOffline
```

The offline bundle must not invoke `run_market_capture_feed_bounded.py`, any Production capture utility, or the live REST endpoints. The primary checkout is never a test target. Preserve all local untracked files. No GitHub Actions.

## Safety state

- No main updates, merges, resets, cleans, stashes or checkout operations on the primary checkout.
- No credential reads or values in logs.
- No live Provider/Production request, token issue/refresh, stock subscription, order or account route.
- No stop/restart/relogin of Adapter or Consumer and no process/port manipulation.
- No official config write.
- Keep `consumer.market_capture.enabled=false`, `execution_enabled=false`, `orders_authorized=false`.

## Status

The finalization protocol and synthetic fault-injection tests have now been added on this Draft branch, along with updated source/test pins in the grouped offline validator. The current pinned validation target is commit `d21f626b17c5e6ffa765e75c39be285001491c8d`; feed source blob is `eecd4ddaeec1431c8bb8da2e69bd0351a310807d`, feed test blob is `f7ae30712b2f888ed5e34a29c12bc7d1be93b540`, and current grouped validation script blob is `2cbd6362a9d2f0d839221f9883d8fa3d0419e2fb`. The script separately verifies the frozen config baseline (`ef438f7d939c1b1e7271ffc9342fa736c8b2789f`) and checks whitespace only across the PR base-to-target delta (`de6a2fde10f8ac52101d9db2a46e693c6fcecfcd` to the pinned target). **No test execution or PowerShell parse validation is claimed.** After the Defender issue is independently cleared, run the grouped offline validation once; only then update evidence. This note does not enable any live operations.
