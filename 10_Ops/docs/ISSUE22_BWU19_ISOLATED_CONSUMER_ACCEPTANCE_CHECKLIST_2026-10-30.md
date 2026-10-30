# Issue #22 — BWU-19 Isolated Consumer Acceptance Checklist (2026-10-30)

## Status

**Stage C — CHECKLIST DESIGN COMPLETE; no Consumer was launched and no endpoint was queried.**

This checklist is for a future isolated acceptance run only. It is not authorization to operate the shared Gateway, Adapter, Consumer, Provider/OAuth, or production databases.

## Preconditions — all mandatory

1. BWU-17 must have completed in its expressly approved 2026-11-02 09:05–09:10 KST window. The exact six-capture manifest must pass and a new run-scoped evidence bundle must exist.
2. BWU-18 must review that new bundle only. Record the verifier result separately for each market and endpoint. Do not substitute received_at for source_time. Under current contracts ka20001/ka10051 are UNVERIFIED, so do not describe a full six-input Fresh Input Gate as passed.
3. The isolated Consumer candidate must be pinned to an exact reviewed commit and clean isolated clone. Record commit, base, allowed file list, Python environment, config hash and test evidence.
4. A separate explicit user authorization must cover the precise Consumer execution, DB input path, bind/port, duration, allowed endpoints and teardown. Existing BWU-17 capture authorization does not authorize Consumer execution or HTTP probes.
5. The approved input must be a new, dedicated run-scoped DB. Do not use canonical runtime DB, existing/partial/stale historical DB, or any shared production DB.
6. Check that selected bind address is loopback only. Confirm the port is unused; if occupied, stop without terminating/reusing the process. Do not change firewall/network exposure.
7. Confirm Gateway global invariants: READ_ONLY, execution_enabled=false, orders_authorized=false, auto-promotion disabled, manual login policy unchanged, max freshness 300 seconds.
8. Confirm no overlapping protected downstream checkpoint or lifecycle maintenance window. Do not restart shared Adapter/OpenAPI+ or perform relogin.

## Isolation and execution controls

- Run only from a new isolated checkout/worktree at a pinned exact SHA. Never run from canonical `D:\chatgpr\AI-Kiwoom-Gateway`.
- Use dedicated local loopback port and temporary process scope. No shared service registration, scheduled task, auto-start, or permanent environment change.
- Pass only the approved new run-scoped DB path, explicit non-negative starting cursor, and reviewed max-age/poll arguments. Do not infer a cursor from old rows or silently start at zero for a non-empty DB.
- Input DB access by the Consumer poller must remain read-only. The validation harness/verifier must retain original DB hash before and after the run; hash mismatch is a stop/fail condition and requires investigation, not repair.
- No Provider/OAuth, TR calls, account/order/amend/cancel endpoints, auto-promotion, external bind, or Adapter lifecycle.
- Preserve stdout/stderr, process identity, timestamps, config hash, exact command argument names (but never credentials), endpoint response metadata and run manifest.

## Acceptance gates — evaluate each KOSPI and KOSDAQ independently

### Gate A — runtime identity and safety
- Exact expected Consumer candidate commit and config hash are present.
- Localhost-only bind and dedicated unused port confirmed.
- READ_ONLY true; execution_enabled false; orders_authorized false; auto-promotion false.
- No Adapter restart, OpenAPI+ login, Provider/OAuth, account/order operation.

### Gate B — poller and ingestion
- Market-capture poller is explicitly present and reports enabled for this isolated run.
- Ingest diagnostics show the selected DB path identifier (path redacted or normalized), explicit cursor, max age, poll interval, and no sensitive values.
- Each of the three event types is traced to the corresponding approved capture lineage:
  - `PROGRAM_FLOW` from `ka90005`
  - `MARKET_INDEX_BREADTH` from `ka20001`
  - `MARKET_INVESTOR_FLOW` from `ka10051`
- Market keys are exactly KOSPI/KOSDAQ; gate_action and data_quality are retained; store_sequence lineage is visible.
- No inference from futures callback counts, generic /health, or advertised capabilities.

### Gate C — Snapshot and component completeness
- `GET /v1/markets/KOSPI/snapshot` and `GET /v1/markets/KOSDAQ/snapshot` each return the expected response.
- Each snapshot identifies its own market; no cross-market contamination.
- All required event components are present. Readiness lists no missing or BLOCKed required event.
- Expected completeness is checked using the actual component contract; a partial snapshot is not silently counted COMPLETE.
- Bundles and WebSocket delivery (only if separately included in authorization) must agree with REST snapshot generation/market identity.

### Gate D — freshness / decision eligibility
- Read freshness status, reason, age, and decision-eligible fields/headers from the exact pinned candidate contract.
- Source-time age must not exceed the unchanged 300-second maximum.
- RECEIVED_AT_ONLY, MISSING, future, invalid, stale, or otherwise UNVERIFIED source time is display-only / not decision-eligible.
- Current source contracts for ka20001/ka10051 produce MISSING source time. Unless a formally reviewed upstream time contract is implemented and separately accepted, any output dependent on these inputs must remain NOT_PROVEN / not decision-eligible even if a snapshot is displayed.
- A successful API HTTP status is not freshness proof. A fresh received_at is not source-time proof.

### Gate E — stability and stop conditions
- Observe only within the separately authorized bounded duration.
- Capture repeated snapshot generations and store_sequence progress only if expressly included in the approval; do not create a polling loop outside the bounded plan.
- Stop on any unexpected endpoint, non-loopback binding, process/port conflict, DB hash change, missing/mismatched lineage, out-of-order sequence, credential/log exposure, unexpected network request, or safety flag change.
- No automatic retry/restart. Preserve evidence and diagnose before requesting a new authorization.

## Required final result vocabulary

Per market and aggregate:
- `PASS`: all expressly required criteria supported by preserved evidence.
- `FAIL`: a required criterion demonstrably failed.
- `UNVERIFIED`: required source evidence or trustworthy timestamp unavailable.
- `NOT_RUN`: no authorized attempt was made.
- `NOT_PROVEN`: the overall end-to-end claim is unsupported or blocked by an upstream UNVERIFIED gate.

Never convert a per-market failure into a warning-only state. Never call operational recovery complete while any mandatory gate remains UNVERIFIED, NOT_RUN, or FAIL.

## Evidence packet

Preserve:
- authorization reference and exact scope;
- official session/time gate evidence;
- exact repo/commit/base and clean status;
- isolated config hash with secrets removed;
- DB file hash before/after (no DB content dump);
- Consumer PID/executable/command provenance with secret-safe redaction;
- poller diagnostics and exact cursor;
- REST snapshot status and allowlisted metadata for each market;
- readiness/quality/component status and source/receipt timestamp provenance;
- per-market/aggregate acceptance table;
- stdout/stderr, timestamps, exit codes, stop reason;
- evidence root and immutable file hashes.

## Stage C disposition

**PASS — checklist design only.** The checklist deliberately separates runtime liveness, market ingestion, Snapshot completeness, freshness/decision eligibility, and end-to-end acceptance. It preserves the shared-runtime ownership boundary: no downstream project or isolated Consumer test may restart/relogin the shared Adapter/OpenAPI+ session.

No code, tests, local files, DB, service, endpoint, PR, branch, or main ref changed during Stage C. Stage D will consolidate Stage A–C results into the handoff record and cross-link them from Issue #22.