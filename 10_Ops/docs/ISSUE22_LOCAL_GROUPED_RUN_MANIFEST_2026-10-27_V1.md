# Issue #22 — Local Grouped Run Manifest & Operator Handoff (2026-10-27 KST)

Status: PLAN ONLY — not an authorization to operate the runtime.
Repository: `cje2142/AI-Kiwoom-Gateway`
Documentation branch: `docs/issue22-stepwise-plan-20261026`

## Entry decision
**DO NOT RUN LOCAL BATCH YET.** BWU-05 remains BLOCKED because required source/runtime identity, reviewed config, approved read-only Raw DB input and cursor, compatible freshness/cadence design, operating budgets/stops, and separate authorizations remain unrecorded. The last known preflight found no listener on `127.0.0.1:18766`; do not start/restart Consumer to enable a probe.

## One grouped local run — future manifest
When every BWU-05 entry gate is explicitly approved, run the following phases as a single operator-invoked batch in a fresh isolated clone/worktree. Use exact, reviewed refs; never mutate the canonical checkout.

### Phase A — Freeze run identity
Record:
- UTC/KST start time and unique run directory.
- Repository URL, source SHA, base SHA, dependency ancestry and exact changed-file list.
- Config revision/hash and redacted safety fields: READ_ONLY, execution_enabled=false, orders_authorized=false, capture status.
- Operator approval references for each permitted action.
- Canonical checkout HEAD/status snapshot before the isolated run.

PASS: all refs and approvals resolve to exact, reviewable evidence.
STOP: any ref drift, missing approval, or unexpected file scope.

### Phase B — Isolated repository and offline validation
- Clone/worktree into a new run folder under the user-designated working root; do not reuse or clean old run folders.
- Verify the isolated worktree points at the approved source/base SHAs and exact changed-file scope.
- Run only tests required by changed refs or a documented, specific finding. Do not rerun the unchanged successful PR #52–#56 bundles as repetition.
- Run whitespace/diff checks, and record commands, exit codes, pytest summary and warnings.
- Save an immutable transcript/result manifest.

PASS: exact refs/scope match; all required tests and diff checks pass.
STOP: required test fails, ref/scope mismatch, unexpected write, or credential/secrets appear in output. Preserve the full log; no auto-fix or blind retry.

### Phase C — Approved input metadata gate
Only if a valid Raw DB path is explicitly approved:
- Validate path exists and access mode is read-only; inspect only approved metadata/schema/timestamp information.
- Do not copy the database or dump production content.
- Record the approved non-negative `start_after_sequence`, max input age, timestamp semantics and data provenance.
- Verify the freshness design still enforces the unchanged 300-second maximum.

PASS: metadata/path/cursor are independently reviewed and all numerical limits are compatible.
STOP: path/cursor absent, unclear source timestamps, stale inputs, write-capable access, or 600-second cadence still conflicts with 300-second freshness. 240 seconds remains unapproved until separately reviewed.

### Phase D — Optional live observation (separate authorization only)
Do not enter this phase unless:
1. a fresh preflight observes an already-running listener on loopback 127.0.0.1:18766;
2. the exact running process/build identity matches the approved ref;
3. a separate explicit one-time HTTP observation approval exists; and
4. request/log fields and budget have been reviewed.

If all conditions pass, follow the existing PR #55 packet exactly: five GETs, each at most once (/health, /v1/capabilities, /v1/diagnostics/market-ingest, /v1/markets/KOSPI/snapshot, /v1/markets/KOSDAQ/snapshot); 5 seconds per request and 30 seconds total; no redirects, retries, credentials, provider/OAuth calls, writes, or process/service/port/PID actions. Allowlisted output only.

If no listener or identity mismatch: SKIP/STOP; never start/restart Consumer for the test.

### Phase E — Post-run integrity and evidence report
- Capture isolated clone/worktree status and exact refs after the run.
- Re-check canonical checkout HEAD/status without fetch/reset/checkout/clean/mutation.
- Preserve all prior logs and run folders.
- Fill E1–E12 evidence acceptance matrix with exact artifact references. Use NOT_RUN/BLOCKED where appropriate; never infer a PASS.
- Summarize pass/fail, warnings, skipped checks, observed timestamps/freshness, manifest/persistence evidence and reviewer decision.

## Non-negotiable boundaries
- No GitHub Actions.
- No merge/retarget/close of PRs #52–#56 or Issue #22.
- No `main` mutation; no changes to official P1–P10 policy or the 300-second freshness maximum.
- No service startup/restart, provider/OAuth call, Production DB content access, unapproved config write, or credential logging.
- Existing canonical local checkout has a recorded tracked change and 3,162 untracked entries; preserve them.
- Historical `events_rejected=198` remains unexplained absent original per-event evidence.
- Offline tests and prior historical normalization do not establish live recovery.

## Current work-unit status
- BWU-00 through BWU-04: complete to their recorded bounded scope.
- BWU-05: BLOCKED; do not run this manifest yet.
- BWU-06: BLOCKED; recovery NOT PROVEN until every acceptance gate passes.

Related records:
- `10_Ops/docs/ISSUE22_BIG_WORK_UNIT_LEDGER_2026-10-27_V1.md`
- `10_Ops/docs/ISSUE22_BWU05_ENTRY_GATE_CHECKLIST_2026-10-27_V1.md`
- `10_Ops/docs/ISSUE22_BWU06_EVIDENCE_ACCEPTANCE_MATRIX_2026-10-27_V1.md`
- `10_Ops/docs/ISSUE22_RUNTIME_ACCEPTANCE_AUTHORIZATION_PACKET_2026-10-27_V1.md`
