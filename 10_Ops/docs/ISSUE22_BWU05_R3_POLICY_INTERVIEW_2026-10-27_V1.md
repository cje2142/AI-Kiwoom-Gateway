# Issue #22 — R3 Operations Policy Approval Interview (2026-10-27 KST)

Status: **INTERVIEW OPEN — NO OPERATIONAL APPROVAL IMPLIED**
Repository: `cje2142/AI-Kiwoom-Gateway`
Tracking branch: `docs/issue22-stepwise-plan-20261026`
Issue #22 remains OPEN.
Canonical local path to preserve: `D:\\chatgpr\\AI-Kiwoom-Gateway`

## Interview method

Record one decision at a time. A reply applies only to the stated decision; it does not approve adjacent policy, runtime activation, database access, a probe, or a local run. Recommendation text is advisory until the operator explicitly selects it. Blank/unknown input stays BLOCKED.

## Interview 1 — error, freshness and persistence stop behavior (R3-06/R3-07)

### Decision request

Choose a default response when any of the following is encountered in a future, separately authorized bounded run:
- source timestamp/received_at is missing, malformed or older than the approved max age;
- payload is malformed, schema is incompatible, or a sequence is duplicated, regresses or has an unexplained gap;
- SQLite/storage lock, persistence failure, or cursor state is uncertain;
- provider response indicates HTTP 429, authentication/authorization failure, or unclear request outcome.

### Recommended choice A — fail closed (recommended)

1. Stop the bounded run on stale/missing required timestamp, malformed payload/schema mismatch, or sequence/cursor inconsistency.
2. On HTTP 429 or authentication/authorization failure, stop without automatic retry. Preserve a redacted status/error classification only; make no provider/OAuth call as part of this approval interview.
3. On SQLite/storage lock or persistence uncertainty, stop and preserve diagnostics; do not skip data, reset/move the cursor, backfill, retry writes, or alter the database automatically.
4. Do not publish or label a stale or incomplete snapshot as fresh. Keep capture disabled until separate approvals and entry gates pass.
5. Resume only after operator review and a separate explicit approval, with evidence recorded. No automated service start/restart.
6. Preserve the official P1–P10 rules and non-waivable maximum freshness of 300 seconds.

Benefits: smallest risk of false-fresh market state, silent data loss, uncontrolled provider load, and accidental backfill. Cost: a transient problem can stop collection and require manual review.

### Alternative B — bounded automatic retry for transient storage/network faults

Would require a separately sourced retry/backoff budget, provider/OAuth budget, retryable-error list, idempotency proof and monitoring owner. It is **not recommended at this stage**, because those budgets and source semantics remain unapproved. It would still stop for stale/missing timestamp, auth failure, 429 unless authoritative guidance explicitly says otherwise, schema mismatch, sequence/cursor uncertainty and unknown persistence outcome.

### Alternative C — defer

No policy decision; R3 remains BLOCKED.

## Operator reply format

Reply with one of:
- `R3-06/07: A` — accept the fail-closed recommendation;
- `R3-06/07: B` — request design of bounded retries, without authorizing activation;
- `R3-06/07: C` — defer.

Optional note: provide the rationale or the authoritative policy/document reference. Do not include credentials, tokens, private payloads, production DB contents, or personal data.

## Scope and safety boundary

This interview records only the policy preference for the named error/freshness/persistence conditions. Selecting A does not approve the Raw SQLite path/cursor/max age (R2), source/config/runtime identity (R1), operating calendar/budgets/monitoring owner, collector activation, service lifecycle, HTTP probe or local batch. Those decisions remain separate.

No local commands, GitHub Actions, DB reads, HTTP/provider/OAuth calls, config edits, process/service/port/PID operations, PR merges/retargets, `main` changes or Issue closure were performed to create this interview record.
