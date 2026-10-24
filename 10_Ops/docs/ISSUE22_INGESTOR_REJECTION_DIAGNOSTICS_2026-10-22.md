# Issue #22 — market ingestion rejection diagnostics (2026-10-22)

Status: draft implementation on a dependent review branch; not merged, not deployed, not production-enabled.

## Problem addressed

The existing persisted-market ingestor exposed aggregate counters such as events_rejected and captures_failed, plus one last_error value. That did not show which ingestion layer rejected individual events. The prior shadow run reported 198 event rejections; that count must not be presumed harmless or assigned a cause without evidence.

## Proposed stable counters

- event_rejection_reasons: `NO_MARKET_AGGREGATE_EVENT`, `RUNTIME_REJECTED_EVENT`.
- capture_failure_reasons: stable categories for unsupported endpoint, missing lineage, invalid timestamps/context/payload/market, absent or rejecting freshness gate, normalization failure, and fallback ingestion failure.
- poller ingestion_failure_reasons: counts stable failure categories that the poller observed during a row's ingestion.
- poller integrity_failure_reasons: e.g. `PAYLOAD_SIZE_MISMATCH`, `PAYLOAD_SHA256_MISMATCH`, invalid stored payload JSON, invalid request-context shape/encoding, and safe exception-type fallback.

Reason buckets contain codes only; they must never include raw provider payloads, tokens, secrets, or account information. Diagnostics are process-local counters and reset on restart; this change does not claim durable telemetry.

`RUNTIME_REJECTED_EVENT` identifies the boundary where ConsumerRuntime returned false, not the internal business-rule reason for that return. Additional runtime-level reason instrumentation may be required to fully explain a count such as 198.

## Offline coverage added in this branch

- Six synthetic combinations: KOSPI/KOSDAQ × ka90005/ka20001/ka10051; both structural snapshots become COMPLETE with no BLOCK component action.
- Read-only poller invariance: compares source Raw count, sequence allocator state, capture-session status and count before/after poll.
- Runtime rejection has a stable `RUNTIME_REJECTED_EVENT` counter.
- Provider return_code failure is surfaced as `NORMALIZATION_FAILED` without a snapshot promotion.
- Stale rows are surfaced as `FRESHNESS_GATE_REJECTED` in poller-level ingestion diagnostics.
- Same-length payload tampering is surfaced as `PAYLOAD_SHA256_MISMATCH`.

These tests still require operator-run Windows validation. The current tested baseline on the prior commit had 26 passed; expected test count after this change is 30, but no result should be claimed until the grouped script completes.

## Deliberate non-goals / operational gates

- No persistent Producer/Writer runner was implemented in this patch.
- No Production requests, credential access, recurring polling, configuration changes, or live service actions.
- No GitHub Actions, main updates, or PR merges.
- Current official `consumer.market_capture.enabled` must remain false.
- Request/hour budget, token issuance/refresh budget, operating window, maximum run duration, error burst policy, 429/backoff behavior, stop behavior, stale policy and monitoring owner require explicit approval.
- A separate explicit maintenance authorization is required before enabling the official config or touching Consumer PID 21216 / port 18766.
- Issue #22 remains open until fresh live KOSPI/KOSDAQ snapshots, freshness/quality state and route diagnostics are verified.


## ConsumerRuntime false-return reason counters — follow-on Draft (2026-10-24)

The runtime previously exposed only the boolean result of `ConsumerRuntime.ingest_event()`; the persisted-capture ingestor could therefore count `RUNTIME_REJECTED_EVENT` but could not distinguish the runtime branch that returned `False`. This follow-on adds sanitized process-local counters and exposes them as `consumer_runtime` on the existing read-only `/v1/diagnostics/market-ingest` route.

Current false-return reason codes include `UNSUPPORTED_EVENT_TYPE`, `MARKET_IDENTITY_MISSING`, `SECTOR_MARKET_IDENTITY_MISSING`, `SECTOR_SYMBOL_MISSING`, `SYMBOL_MISSING`, `QUALITY_GATE_BLOCKED`, `MARKET_EVENT_NOT_NEWER`, `SECTOR_EVENT_NOT_NEWER`, `MARKET_SNAPSHOT_NOT_BUILT`, `SECTOR_SNAPSHOT_NOT_BUILT`, and `LATEST_EVENT_STATE_REJECTED`. Unknown input event types are normalized to `UNSUPPORTED`. Raw payloads or arbitrary unknown event-type text are not exposed.

Counters are in-memory and reset when ConsumerRuntime restarts. They classify normal boolean returns only; exceptions remain in existing bridge failure diagnostics. They cannot retrospectively assign reasons to historical 198 rejections. This instrumentation does not change event acceptance, snapshot response codes, capture settings, or Production permissions.


## Follow-on reason-code branch coverage — Draft PR #54 (2026-10-24)

PR #54 adds synthetic coverage for six branches not directly exercised by the initial PR #53 focused tests: missing sector symbol, missing stock symbol, market snapshot builder returning no snapshot, sector snapshot builder returning no snapshot, stale/non-monotonic sector event, and latest-event state rejecting an event. The last two are isolated with a deterministic fake/monkeypatch; these tests verify the reason counter contract rather than a live data path.

This is test hardening only; PR #54 does not change the diagnostics implementation. Do not infer live readiness or historical root cause from the suite. A local result must be recorded only after the single grouped run reports its actual count/exit code.
