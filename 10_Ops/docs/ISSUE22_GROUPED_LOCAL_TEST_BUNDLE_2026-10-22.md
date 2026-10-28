# Issue #22 grouped local test bundle — 2026-10-22

Target test branch: `test/issue22-shared-writer-poller-synthetic-20261022`
New test file: `08_Tests/unit/consumer/test_issue22_shared_writer_poller.py`
Existing test file: `08_Tests/unit/consumer/test_market_rest_bridge.py`
Scope: synthetic/offline only; no Production requests; no live process action; no config change.

Run from a separate isolated worktree for PR #30 only after verifying branch and HEAD. Do not checkout/switch refs automatically. The current issue22 main-verification worktree does not contain PR #30 test yet. Never use the primary checkout, and do not merge or modify main.

Requirements:
- Verify branch exactly `test/issue22-shared-writer-poller-synthetic-20261022` and verified HEAD from PR #30.
- Verify tracked tree clean; preserve all untracked paths.
- Set PYTHONPATH only for the separate worktree's `04_Core/src`.
- Run `python -m pytest -q 08_Tests/unit/consumer/test_issue22_shared_writer_poller.py 08_Tests/unit/consumer/test_market_rest_bridge.py`.
- Restore the caller's prior working directory and PYTHONPATH.
- Do not run Actions, Production capture, or access credentials.
- Do not start/stop Consumer PID 21216, touch Adapter port 18765, or access ports 18766/18767 for control actions.
- Do not make Git writes from the local runner.
- Record the pytest result in a sanitized temporary report, excluding credentials/environment values.
- If any test fails, do not claim PASS and do not make code changes in the same run. Report exact failed test names; fixes require a subsequent reviewed isolated commit.

Acceptance is limited to synthetic shared-writer/poller tests. Passing tests do not validate recurring Production data, request budgets, provider availability, live Consumer integration, or Issue #22 recovery.

## Retry3 verified outcome — 2026-10-22

Operator-run Windows PowerShell execution on exact head
`d548a3ec7a6d781ab73dd178e090d460c3f8e7d7`:
- `git diff --check=PASS`
- `pytest_exit_code=0`
- `26 passed, 1 warning in 1.09s`
- wrapper exit code 0; `SYNTHETIC_LOCAL_TESTS_PASS`
- no live mutations, Production requests, GitHub Actions, or live Consumer/Adapter actions.

This evidence applies only to the isolated synthetic shared-writer/poller plus existing Consumer bridge regression tests. It does not prove the live Consumer is fixed or that the persistent Production feed is operational.

## Consolidated preflight for any future work — no live launch

The next grouped local validation should run only against a fresh isolated clone of the intended PR commit and verify:
1. expected branch/HEAD and clean tracked tree;
2. schema/test/source hashes against reviewed GitHub refs;
3. `git diff --check` and the focused pytest set;
4. the feed contract guardrails: config remains disabled, no production runner is started, Production request and token budgets remain unapproved, no credentials are read, no process/port controls run, no Actions are triggered;
5. a sanitized result manifest recording exact HEAD, test exit, and summary.

A green preflight is not permission to enable the feed or restart the live Consumer. Before any Production poller exists, explicit decisions are still required for requests/hour, token issue/refresh budget, operating window, maximum run duration, error/429 backoff and stop policy, and monitoring ownership. A separate explicit maintenance authorization is required before changing the official config or touching Consumer PID 21216 / port 18766. Issue #22 must remain open until live GETs verify fresh KOSPI and KOSDAQ snapshots and their quality/freshness evidence.

## Rejection diagnostics and expanded synthetic acceptance — 2026-10-22

A follow-on draft branch based on this test branch adds a proposed diagnostics patch and synthetic tests. The new branch is intentionally separate from the existing PR #30 branch pending review.

Expected extra offline checks (not yet run at authoring time):
- both KOSPI and KOSDAQ each receive `ka90005`, `ka20001`, `ka10051` and assemble a COMPLETE structural snapshot without BLOCK component actions;
- read-only poller leaves Raw row count, sequence allocator state, and capture-session metadata unchanged;
- runtime rejection increments a stable `RUNTIME_REJECTED_EVENT` bucket;
- non-zero provider return code increments `NORMALIZATION_FAILED`;
- stale data increments `FRESHNESS_GATE_REJECTED` at the poller ingestion-failure layer;
- a same-size payload tamper increments `PAYLOAD_SHA256_MISMATCH`.

The new diagnostics are process-local counters. They identify the pipeline rejection stage/category and intentionally avoid raw payload/secret content. They do not by themselves explain the internal business-rule cause of a false result from `ConsumerRuntime.ingest_event`, nor can they retroactively identify the cause of the previously observed 198 rejected events without running a reviewed version against comparable synthetic/live evidence.

This patch is not a durable writer, not a Production poller, and does not approve Production requests. The single grouped local test bundle must pin the follow-on branch commit, confirm the #29 contract branch head independently, verify official config remains disabled, and run the focused pytest pair. Any failure means STOP and report exact failing test names; do not auto-fix in the same run.

## WAL visibility and poller stop lifecycle acceptance — follow-on Draft branch

Dependent test branch: `test/issue22-wal-lifecycle-acceptance-20261024`
Base: PR #31 head `b3429b19cd35396c4d44ac76efb7409c586a7562`
Scope: synthetic SQLite fixture and in-process poller only. No provider calls, production DB, config mutation, service lifecycle or Actions.

Two more offline checks are added:
- a second SQLite connection holds an uncommitted Raw row inside a WAL transaction; the read-only poller must not see or advance across it until commit, then must ingest it on the next pass;
- the poller's bounded `stop()` signal exits its loop without production I/O or Raw writes.

Expected focused suite count on this dependent branch: 32 tests (PR #31 baseline 30 + these 2 new cases). This is an expectation, not a pass claim. Run `git diff --check` against PR #31 base and then:
`python -m pytest -q 08_Tests/unit/consumer/test_issue22_shared_writer_poller.py 08_Tests/unit/consumer/test_market_rest_bridge.py`

If any case fails, stop and report exact failure; do not change code in the same run. This does not test a production writer, OS-level termination, restart cursor durability, 429/backoff, full-disk behavior or live Consumer wiring. It does not authorize recurring requests or config enablement.

## Explicit cursor restart and database schema guard acceptance — follow-on Draft branch

Dependent test branch: `test/issue22-poller-restart-schema-20261024`
Base: PR #41 head `327dfec4f77c4871fa4050e97ae48d0b022fe836`
Scope: synthetic SQLite fixtures only; no provider requests, production DB access, config mutation, service lifecycle or Actions.

Three more offline tests are added:
- a fresh poller/runtime initialized with an explicitly supplied sequence cursor reads only later rows and does not replay the earlier row; this proves caller-supplied cursor semantics only, **not durable cursor checkpointing**;
- a missing DB is refused without creating a file;
- an incompatible existing schema is refused without modifying the DB bytes.

Expected focused suite count on this branch: 35 tests (PR #41's 32-test baseline plus 3 new tests). This is an expectation, not a pass claim. Run `git diff --check` against PR #41 head and then:
`python -m pytest -q 08_Tests/unit/consumer/test_issue22_shared_writer_poller.py 08_Tests/unit/consumer/test_market_rest_bridge.py`

On failure, stop and report exact failing tests; do not edit code in the same run. Durable restart checkpoints, writer crash/session finalization, locked/full disk behavior and live Consumer recovery remain outside this patch.

## Writer lock failure and session finalization acceptance — follow-on Draft branch

Dependent test branch: `test/issue22-writer-lock-session-finalization-20261024`
Base: PR #42 head `955630cadae14e14bb3a7f02782ab36d116d9f5f`
Scope: synthetic SQLite only; no provider requests, Production DB access, config writes, process lifecycle or Actions.

Three additional test instances are added:
- session finalization persists each supported terminal state (`CLOSED` and `CRASHED`) and rejects a second finalization;
- when a separate writer holds a SQLite WAL write reservation, the StorageWriter returns `COLLECTED_NOT_PERSISTED` with no Raw row persisted, then the lock is released in test cleanup;
- local test uses a bounded connection busy timeout and only temporary test DBs.

Expected focused suite count: 38 tests (PR #42's 35-test baseline plus 3 instances). This is an expectation, not a pass claim. Run `git diff --check` against PR #42 head and then:
`python -m pytest -q 08_Tests/unit/consumer/test_issue22_shared_writer_poller.py 08_Tests/unit/consumer/test_market_rest_bridge.py`

If a test fails, stop and report exact failures without auto-fixing during the run. These tests check low-level store/writer behavior only; they do not implement the durable Production collector, process crash handler, restart checkpoint, full-disk behavior or live Consumer feed.


## Durable market-feed state and Consumer cursor checkpoint — follow-on Draft implementation

Implementation branch: `feat/issue22-durable-feed-state-synthetic-20261024`
Parent / test baseline: PR #43 head `55957e3003fb1e764b4b313e47aaf344ebd4e669`

This branch adds a sidecar SQLite state store for:
- atomic request-attempt reservations under an active producer lease;
- a global rolling-window attempt limit that survives reopening the state DB;
- single-producer lease ownership and lease-expiry recovery;
- a persisted Consumer cursor checkpoint in a database separate from the source Raw-capture DB;
- fail-closed behaviour when the sidecar DB disappears or has an incompatible schema;
- an enforced Consumer freshness ceiling of 300 seconds.

The source Raw-capture database remains opened `mode=ro` and `PRAGMA query_only=ON`. The poller only writes its resume cursor to the separate sidecar state DB. The checkpoint is advanced after each row is ingested or explicitly rejected; a crash after an ingest side effect but before the checkpoint commit may replay the row. This is **at-least-once** processing, not an exactly-once guarantee.

The new state API has no provider client and performs no network I/O. Request reservations are a building block only; there is not yet a Production collector, scheduler, OAuth request budget, or authorized operating-session calendar. A caller must acquire the producer lease and reserve a unique attempt ID before dispatch. All reservations are conservatively counted, including attempts whose network dispatch might not occur after a crash.

Expected focused suite count: **49** (the verified PR #43 baseline of 38 plus 8 new state-store tests and 3 new poller/checkpoint tests). This is an expectation only; it is not a pass claim.

For a later operator-approved single batch, use a **fresh isolated clone** pinned to the final PR head SHA. Verify the expected base `55957e3003fb1e764b4b313e47aaf344ebd4e669`, exact five-file scope, frozen official config, and `git diff --check`, then run:

```powershell
python -m pytest -q 08_Tests/unit/consumer/test_issue22_shared_writer_poller.py 08_Tests/unit/consumer/test_market_rest_bridge.py 08_Tests/unit/consumer/test_issue22_durable_feed_state.py
```

Do not run this bundle until the implementation has been reviewed and the local-validation step is separately approved. Do not use Actions, live provider endpoints, actual capture databases, Consumer/Adapter lifecycle, official config writes, or port/PID controls. If any test fails, stop and report the exact failure rather than auto-fixing during the same run. Preserve the clone and logs on either pass or failure.

## Integrated synthetic feed lifecycle acceptance — follow-on Draft (2026-10-24)

Dependent implementation/test branch: `test/issue22-synthetic-feed-lifecycle-20261024`
Parent pinned PR #46 HEAD: `be356a3c885526e82c50d04d0002de339126bf99`
Scope: synthetic-only integration acceptance of the PR #46 state ledger/producer lease/durable cursor with the existing single `StorageWriter`, `StoreSequenceAllocator`, SQLite Raw store, and read-only Consumer poller. No provider client or scheduler is introduced by this test.

The added test function in `08_Tests/unit/consumer/test_issue22_shared_writer_poller.py` simulates two full capture cycles (12 local fixtures total):
- reserves each market-data request attempt durably before the injected synthetic dispatcher returns a local fixture;
- reconstructs the state-store object between cycles and confirms the ledger/producer lease do not reset;
- uses one capture session, one Raw SQLite file, one allocator, and one serialized writer across both cycles;
- checks strictly increasing unique persisted sequences, 12 durable request reservations, and both KOSPI/KOSDAQ structural snapshots complete after the six required endpoint/market combinations;
- checks the read-only poller does not mutate Raw row count, sequence allocator value, or session metadata, and its cursor is stored in the sidecar state DB;
- verifies producer lease release and terminal session status `CLOSED`.

**Expected suite count on this follow-on head: 50** (the exact PR #46 head above previously verified 49 passed, 1 warning + this one additional integrated test). This 50-test count is a prediction until a local operator-run bundle confirms the result.

### Grouped operator-run validation

Use one fresh, uniquely named isolated clone pinned to the exact current head of this Draft PR. Keep the exact PR #46 parent SHA above as the base dependency. Require the expected changed-file scope against PR #46 base to be exactly the existing test file and this updated grouped-bundle document; run `git diff --check`; then run:

```powershell
python -m pytest -q 08_Tests/unit/consumer/test_issue22_shared_writer_poller.py 08_Tests/unit/consumer/test_market_rest_bridge.py 08_Tests/unit/consumer/test_issue22_durable_feed_state.py
```

Tests use only `tmp_path` SQLite files and synthetic captures. The injected dispatcher never performs I/O. No network/provider requests, credentials, Production database, official config writes, Consumer/Adapter lifecycle actions, port/PID controls, or GitHub Actions are part of this validation. Preserve the clone/logs on failure; do not auto-fix or retry in the same run.

### Explicitly out of scope / still blocked

This test proves only local composition of existing primitives for synthetic fixtures. It does not add or validate a Production collector, provider client, scheduler, market-session/holiday calendar, OAuth issuance/refresh budget, live HTTP 429/backoff handling, monitoring/owner handoff, or live Consumer integration. Official config remains disabled, both execution flags remain false, and Issue #22 must remain open. PR must remain Draft/unmerged pending review and the single grouped local validation result.

## Bounded run supervisor policy guard — synthetic-only follow-on (2026-10-24)

Dependent branch: `feat/issue22-bounded-run-policy-guard-20261024`
Parent / base branch: `test/issue22-synthetic-feed-lifecycle-20261024`
Parent pinned HEAD: `8f964c733f4a9ed53458006256ac8a58523c0113`

Added pure policy module `04_Core/src/ai_kiwoom_gateway/consumer/market_feed_supervisor.py`, new tests `08_Tests/unit/consumer/test_issue22_market_feed_supervisor.py`, and design note `10_Ops/docs/ISSUE22_BOUNDED_RUN_SUPERVISOR_GUARD_2026-10-24.md`.

The module has no provider client, scheduler, background task, credentials, database, config or service/port/PID capability. It models:
- six eligible pass offsets (0, +10, +20, +30, +40, +50 minutes), with a 60-minute hard deadline and no seventh pass;
- exactly six read-only market/endpoint targets per pass and invariant agreement with the durable 36-attempt ledger constant;
- fail-closed stop transitions for HTTP 429, authentication failure, storage lock, unavailable request ledger, cancellation and deadline;
- stop after two consecutive incomplete passes; a complete pass resets the incomplete streak; stopped progress is terminal;
- a pure Production gate checklist that returns stable blockers by default, including the missing OAuth numeric budget/approval, unverified official market calendar, unapproved run window, missing monitoring owner, unvalidated Production scheduler, unreviewed historical rejection count, stale-window acceptance, synthetic acceptance, request authorization, and live-maintenance authorization.

This is a pure planner/policy model. It does not schedule work, call provider APIs, issue/refesh tokens, implement or enable Production, verify the official Korean market calendar, explain the historical 198 rejected events, or resolve the live Consumer 404. A clear checklist does not itself authorize an operation.

### One grouped local validation bundle

For the current branch head, pin the exact HEAD and this parent SHA, verify exactly these four files changed relative to the parent and run `git diff --check` before tests:
- `04_Core/src/ai_kiwoom_gateway/consumer/market_feed_supervisor.py`
- `08_Tests/unit/consumer/test_issue22_market_feed_supervisor.py`
- `10_Ops/docs/ISSUE22_BOUNDED_RUN_SUPERVISOR_GUARD_2026-10-24.md`
- `10_Ops/docs/ISSUE22_GROUPED_LOCAL_TEST_BUNDLE_2026-10-22.md`

Run once in the isolated clone, with that clone's `04_Core/src` on `PYTHONPATH`:

```powershell
python -m pytest -q 08_Tests/unit/consumer/test_issue22_shared_writer_poller.py 08_Tests/unit/consumer/test_market_rest_bridge.py 08_Tests/unit/consumer/test_issue22_durable_feed_state.py 08_Tests/unit/consumer/test_issue22_market_feed_supervisor.py
```

Expected focused test count: **85** = prior PR #47 evidence (50 passed) plus 35 parametrized/counted test cases in the new policy-guard file. This is an expectation, not a pass claim. Preserve the clone/logs on success or failure; no auto-fix or retry in the same run.

Safety: synthetic/offline only; no GitHub Actions, provider requests, OAuth, Production DB/config access, Consumer/Adapter lifecycle, ports/PIDs or main changes. Keep this Draft PR and its dependencies open/unmerged, and keep Issue #22 open.


## Strict Production-gate evidence type guard — follow-on Draft (2026-10-24)

Dependent implementation branch: `fix/issue22-gate-evidence-types-20261024`
Parent / base: PR #48 head `b5c198d9d0a5f108abf91eb6d9e8314caa3e9f87`
Scope: pure policy checklist type-checking and synthetic unit tests only; no scheduler, provider client, OAuth, database, config mutation, service lifecycle or Actions.

The next change hardens `production_gate_blockers` so that:
- each approval/evidence field requires an actual Python `bool`; values such as `1`, `None`, or `"false"` cannot satisfy a gate;
- malformed boolean fields report a stable field-specific invalid-evidence code **and** the normal missing/unapproved blocker;
- invalid evidence objects fail closed with `PRODUCTION_GATE_EVIDENCE_INVALID`;
- invalid/missing OAuth attempt budget remains blocked.

### One grouped local validation run

Pin PR #49's final head SHA and exact parent/base SHA `b5c198d9d0a5f108abf91eb6d9e8314caa3e9f87`. Verify that exactly these four files differ from that base, `git diff --check` passes, the isolated tracked tree is clean before tests, and the canonical local repository's HEAD/status are unchanged after testing.

Run once in a fresh isolated clone with only that clone's `04_Core/src` on `PYTHONPATH`:

```powershell
python -m pytest -q 08_Tests/unit/consumer/test_issue22_shared_writer_poller.py 08_Tests/unit/consumer/test_market_rest_bridge.py 08_Tests/unit/consumer/test_issue22_durable_feed_state.py 08_Tests/unit/consumer/test_issue22_market_feed_supervisor.py
```

Expected focused count: **118 tests** (85 verified on the exact PR #48 head plus 33 new parameterized cases: 30 malformed boolean evidence combinations and 3 invalid evidence-object cases). This is an expectation, not a pass claim; record the real test summary and exit code.

Do not use Actions, provider requests, credentials, Production DB/config access, Consumer/Adapter lifecycle controls, ports/PIDs, or main changes. Preserve the clone and logs on success or failure; no automatic fixes or retries in the same run. A passing local suite proves only the targeted synthetic/unit behavior. The Production gate, Issue #22 live Consumer 404, OAuth/session/monitoring approvals, and historical 198 rejections remain unresolved.


## Cadence/freshness policy compatibility guard — follow-on Draft (2026-10-24)

Dependent branch: `fix/issue22-cadence-freshness-gate-20261024`
Parent / base: PR #49 exact HEAD `d1b4881ac1b5dec647423051693561aa4893c0d8`
Scope: pure gate evidence model, synthetic tests, policy note and grouped test instructions only.

The candidate cadence is `MARKET_DATA_CADENCE_SECONDS = 600` while the maximum freshness age is `MAX_FRESHNESS_AGE_SECONDS = 300`. The gate now uses a non-waivable numeric guard: whenever cadence exceeds freshness it emits `CADENCE_EXCEEDS_FRESHNESS_LIMIT`, even if `cadence_freshness_policy_resolved=True`. When explicit resolution evidence is absent it additionally emits `CADENCE_FRESHNESS_POLICY_UNRESOLVED`; malformed values remain invalid and fail closed. Tests cover the `True` flag not bypassing the mismatch and clearing the numeric blocker only in a compatible test configuration.

### Single grouped local validation

Pin the PR #50 head and base `d1b4881ac1b5dec647423051693561aa4893c0d8`. Confirm exactly the four expected files changed relative to the base, verify `git diff --check`, confirm the isolated tracked tree is clean before testing, and run the focused synthetic/unit test set once:

```powershell
python -m pytest -q 08_Tests/unit/consumer/test_issue22_shared_writer_poller.py 08_Tests/unit/consumer/test_market_rest_bridge.py 08_Tests/unit/consumer/test_issue22_durable_feed_state.py 08_Tests/unit/consumer/test_issue22_market_feed_supervisor.py
```

Expected count: **123 tests** = PR #49 verified 118 plus 3 malformed-value combinations for the new evidence field and 2 explicit unresolved/resolved parameter cases. This is an expectation only; do not mark PASS until the actual local summary and exit code match.

Preserve the isolated clone and log on either outcome. No auto-fix/retry, GitHub Actions, provider requests, credentials, Production DB/config, Consumer/Adapter lifecycle, ports/PIDs, or main changes. This remains offline/synthetic acceptance, not evidence the live Consumer 404 is fixed or authorization to run Production.


## Non-waivable cadence/freshness mismatch guard — follow-on Draft (2026-10-24)

Dependent branch: `fix/issue22-nonwaivable-cadence-freshness-20261024`
Parent / base: PR #50 exact HEAD `81e3c73a6fedf6b094b3eadc593683b0355984ae`
Scope: pure policy module, synthetic regression tests, design note and grouped local validation instructions only.

The prior boolean `cadence_freshness_policy_resolved=True` could remove the unresolved-evidence code while the numerical candidate still remained 600 seconds cadence versus 300 seconds maximum freshness. That flag is not proof that the numeric mismatch has been eliminated. A hard blocker `CADENCE_EXCEEDS_FRESHNESS_LIMIT` now remains whenever cadence exceeds the configured freshness age, regardless of the evidence checkbox. `CADENCE_FRESHNESS_POLICY_UNRESOLVED` is an additional blocker when no explicit resolution is recorded. Tests cover both flag values under mismatch and a compatible boundary configuration.

### Single grouped local validation

Pin PR #51 HEAD and exact base `81e3c73a6fedf6b094b3eadc593683b0355984ae`. Verify exactly the four expected changed files, run `git diff --check`, confirm the isolated tracked tree is clean before tests, then run once:

```powershell
python -m pytest -q 08_Tests/unit/consumer/test_issue22_shared_writer_poller.py 08_Tests/unit/consumer/test_market_rest_bridge.py 08_Tests/unit/consumer/test_issue22_durable_feed_state.py 08_Tests/unit/consumer/test_issue22_market_feed_supervisor.py
```

Expected count: **126 tests** = PR #50 verified 123 plus three parametrized hard-guard cases. This count is an expectation, not a pass claim.

Preserve the isolated clone and log on either outcome. No auto-fix/retry, Actions, provider requests, credentials, Production DB/config, Consumer/Adapter lifecycle, ports/PIDs, or main changes. Do not change cadence/freshness constants in the implementation as part of this test patch. Issue #22 remains open and Production remains unauthorized.


## Consumer 404 triage — runtime market-state diagnostics — follow-on Draft (2026-10-24)

Dependent branch: `feat/issue22-runtime-market-state-diagnostics-20261024`
Parent / base: PR #51 corrected exact HEAD `27e7d2cac11ffaeb123c62f031fff922c2ac9f2a`
Scope: additive `/v1/diagnostics/market-ingest` runtime snapshot summary, tests in the already-included focused bridge test file, and documentation only. No live runtime wiring changes are required to existing snapshot routes, and HTTP 404 semantics remain unchanged.

The diagnostics response adds `runtime_market_snapshots.markets.KOSPI` and `...KOSDAQ`, including:
- whether a snapshot is present and, if present, its timestamp, completeness and component statuses;
- a small allowlist of latest observed event fields (never payloads);
- whether a Consumer bundle exists, readiness state and generation counters;
- conservative reason codes: `NO_MARKET_EVENTS_OBSERVED`, `OBSERVED_EVENTS_WITHOUT_SNAPSHOT`, or `SNAPSHOT_AVAILABLE`.

This makes disabled capture ingestion distinguishable from an empty runtime and from observed event state without a snapshot. It is diagnostic context, not a root-cause verdict: `OBSERVED_EVENTS_WITHOUT_SNAPSHOT` still requires checking gate actions, timestamps and component completeness.

### Single grouped local validation

Pin PR #52 HEAD and exact base `27e7d2cac11ffaeb123c62f031fff922c2ac9f2a`. Verify the expected four-file scope, run `git diff --check`, then run once in a new isolated clone:

```powershell
python -m pytest -q 08_Tests/unit/consumer/test_issue22_shared_writer_poller.py 08_Tests/unit/consumer/test_market_rest_bridge.py 08_Tests/unit/consumer/test_issue22_durable_feed_state.py 08_Tests/unit/consumer/test_issue22_market_feed_supervisor.py
```

Expected total: **129 tests** = PR #51 corrected head locally verified 126 plus three new synthetic API-diagnostics cases. Treat the count as an expectation, not a pass claim. Preserve clone/logs on any result and do not auto-fix/retry during the same run.

No GitHub Actions, provider calls, credentials, production DB/config access, service lifecycle, ports/PIDs, main changes or merge. Issue #22 remains open until live route/snapshot and freshness evidence is obtained through separately authorized operations.


## Runtime false-return reasons — follow-on Draft PR #53 (2026-10-24)

Dependent PR: #52
Base / exact parent HEAD: `6f13694b61706d4b23973e2088183614921ab58a`
Implementation branch: `feat/issue22-runtime-rejection-reasons-20261024`

This branch adds process-local, payload-free ConsumerRuntime counters for normal `ingest_event()` boolean results: true/false returns, stable false-return reason counts, grouped counts by known event type, KOSPI/KOSDAQ reason totals, and the last false-return reason. The existing read-only `/v1/diagnostics/market-ingest` response includes the summary under `consumer_runtime`.

False-return reason codes include `UNSUPPORTED_EVENT_TYPE`, `MARKET_IDENTITY_MISSING`, `SECTOR_MARKET_IDENTITY_MISSING`, `SECTOR_SYMBOL_MISSING`, `SYMBOL_MISSING`, `QUALITY_GATE_BLOCKED`, `MARKET_EVENT_NOT_NEWER`, `SECTOR_EVENT_NOT_NEWER`, `MARKET_SNAPSHOT_NOT_BUILT`, `SECTOR_SNAPSHOT_NOT_BUILT`, and `LATEST_EVENT_STATE_REJECTED`. Unknown event-type strings are not echoed; they enter the `UNSUPPORTED` bucket. Exceptions remain part of existing bridge failure diagnostics.

Counters reset on runtime restart. This change cannot retrospectively explain the historic 198 events and is not live Consumer recovery proof.

### Single grouped operator-run validation

Pin exact PR #53 HEAD and base `6f13694b61706d4b23973e2088183614921ab58a`; verify exactly these five files differ and `git diff --check` passes, then run once in an isolated clone with that clone's `04_Core/src` on `PYTHONPATH`:

```powershell
python -m pytest -q 08_Tests/unit/consumer/test_issue22_shared_writer_poller.py 08_Tests/unit/consumer/test_market_rest_bridge.py 08_Tests/unit/consumer/test_issue22_durable_feed_state.py 08_Tests/unit/consumer/test_issue22_market_feed_supervisor.py
```

Expected count: **135 tests** = PR #52 verified 129 plus six new reason-counter/API tests. This is an expectation, not a pass claim. Preserve clone/logs on either result, do not retry or auto-fix in the same run, and verify the canonical repo HEAD/status remain unchanged.

No Actions, provider requests, credentials, Production DB/config, service lifecycle, ports/PIDs, main changes or merge. Keep dependent PRs Draft/open/unmerged and Issue #22 open.


## Remaining ConsumerRuntime false-return branch coverage — follow-on Draft PR #54 (2026-10-24)

Dependent Draft PR: #53
Exact base / PR #53 head: `0bfae4f62baaf96134619878a8978697e0a86ab0`
Branch: `test/issue22-runtime-rejection-reason-coverage-20261024`

This test-only follow-on adds six synthetic tests for reason branches not directly exercised by PR #53's original six tests:
- `SECTOR_SYMBOL_MISSING`
- `SYMBOL_MISSING`
- `MARKET_SNAPSHOT_NOT_BUILT`
- `SECTOR_SNAPSHOT_NOT_BUILT`
- `SECTOR_EVENT_NOT_NEWER`
- `LATEST_EVENT_STATE_REJECTED`

Builder outputs and the state rejection are controlled with local monkeypatches/fakes; no provider, database, live Consumer, service lifecycle, ports/PIDs or production configuration are involved. Tests also assert safe market grouping and that arbitrary payload details are not returned by the diagnostics counters.

### One grouped operator-run validation

Pin the exact PR #54 head SHA provided by the PR metadata and the exact base above. Verify exactly these three files differ from the base:
- `08_Tests/unit/consumer/test_market_rest_bridge.py`
- `10_Ops/docs/ISSUE22_INGESTOR_REJECTION_DIAGNOSTICS_2026-10-22.md`
- `10_Ops/docs/ISSUE22_GROUPED_LOCAL_TEST_BUNDLE_2026-10-22.md`

Run `git diff --check`, confirm the isolated tracked tree is clean before pytest, and run the focused bundle once from the isolated repository root with its `04_Core/src` on `PYTHONPATH`:

```powershell
python -m pytest -q 08_Tests/unit/consumer/test_issue22_shared_writer_poller.py 08_Tests/unit/consumer/test_market_rest_bridge.py 08_Tests/unit/consumer/test_issue22_durable_feed_state.py 08_Tests/unit/consumer/test_issue22_market_feed_supervisor.py
```

Expected count: **141 tests** = the previously operator-verified 135 on PR #53 plus six new reason-branch tests. This is an expectation only, not a pass claim. Preserve the clone and logs on either result; do not auto-fix or retry during the same run. Confirm the canonical local repository HEAD/status remain unchanged.

This remains offline/synthetic test evidence only. It does not prove live Consumer 404 recovery or explain historical `events_rejected=198`. No Actions, live calls, production configuration writes, main changes, or merges. Keep PR #54 Draft/open/unmerged, its dependency PR #53 open, and Issue #22 open.


## Follow-on test review — identified test-gap notes (2026-10-24)

After reviewing current PR #52–#54 diffs against the historical log evidence, the runtime market-capture logic already has a substantial synthetic foundation: mappings for `ka90005`, `ka20001`, `ka10051` in both markets; fail-closed freshness-gate tests; partial/complete snapshot tests; explicit cursor/no-backfill tests; and raw-payload integrity checks.

The existing PR chain is still open and Draft:
- PR #52: add runtime market snapshot status to the read-only diagnostics endpoint; previously operator-verified 129 tests.
- PR #53: add process-local, payload-free ConsumerRuntime false-return reason counters; previously operator-verified 135 tests.
- PR #54: test-only follow-on covers six remaining false-return branches; operator-verified 141 tests.
- PR #55: bounded live-observation approval packet; remains documentation-only and unmerged.

The recent log triage established a likely old-runtime source mismatch for `/v1/diagnostics/market-ingest` returning 404, plus snapshot 404 behavior consistent with missing in-memory snapshots. It does not resolve `events_rejected=198`.

### Review gaps to cover in the next offline test-only follow-on
1. Diagnostics no-payload guarantee: ensure nested `component_status` and all emitted diagnostic fields are reduced to a documented allowlist; current snapshot diagnostic copies `snapshot.component_status` wholesale, so payload-safety relies on that builder's current shape and is not as strong as the event-field allowlist.
2. Poller rejection accounting: verify stale rows, normalization failures, non-target/no-market aggregate events, runtime false returns, and integrity mismatches are reflected in distinct counters and sanitized last-error codes without payload values.
3. Explicit cursor semantics: verify rows at or below the start cursor are not replayed and later eligible sequence rows are processed in order; separately retain the documented fact that the current poller has no durable checkpoint.
4. Freshness policy: use deterministic time/freshness tests for future received timestamps, over-age captures, just-inside/at-boundary values, and missing or naive timestamps. Do not infer source-time freshness; current implementation explicitly uses RECEIVED_AT age only.
5. Market coverage: mirror required positive and negative cases for both KOSPI and KOSDAQ and validate completeness remains PARTIAL unless the required component set has usable accepted events.
6. Runtime/source contract: add an explicit route contract test proving the diagnostics endpoint exists in the tested candidate app, while keeping the production config default capture-disabled and unchanged.
7. `events_rejected=198`: synthetic tests cannot retroactively explain it. Do not assign a reason without retained per-event evidence from the original run; log this as historically not recoverable if evidence was not persisted.

These are follow-on test/review items, not verified defects or permissions to alter production behavior. No runtime implementation or official config should be changed as part of this test-only follow-on.


## Current PR #54 head validation correction

Current PR #54 HEAD is `2ddd5350c58adc72b7f4c9b637426890649746d6`, with exact base `0bfae4f62baaf96134619878a8978697e0a86ab0` and the same three-file scope. The isolated grouped validation was rerun against this HEAD on 2026-10-24: ref pin, base ancestry, scope and `git diff --check` all PASS; pytest returned **141 passed, 1 warning in 4.06s**, exit code 0. Run root: `D:\\chatgpr\\AI-Kiwoom-Gateway-PR54-grouped-validation-20261024-183734-516`; log: `D:\\chatgpr\\AI-Kiwoom-Gateway-PR54-grouped-validation-20261024-183734-516\\validation.log`. This establishes offline/synthetic coverage only, not live Consumer recovery or the historical `events_rejected=198` cause.


## Follow-on: nested diagnostic component-status allowlist (2026-10-24)

Review identified that the earlier runtime diagnostic helper copied `snapshot.component_status` wholesale even though the response contract said it should expose only allowlisted metadata. The follow-on branch replaces that pass-through with four fixed component names, fixed source endpoint identifiers, a bounded status vocabulary (unknown values become `UNKNOWN`), and a bounded gate-action vocabulary. Arbitrary extra nested keys and values are omitted.

A hostile synthetic test injects unknown component names, unknown status/gate strings, and private marker values; it asserts that none escape into the diagnostics response. No snapshot route behavior, event acceptance, runtime configuration, capture cadence/freshness policy, or production path is changed.

### Single grouped local validation for this follow-on

- Base / PR #54 HEAD: `2ddd5350c58adc72b7f4c9b637426890649746d6`
- Expected scope: exactly the Consumer API helper, its focused unit-test file, and this grouped-validation note (three files).
- Run in a fresh isolated clone after verifying the exact PR head, changed-file scope and `git diff --check`:

```powershell
python -m pytest -q 08_Tests/unit/consumer/test_issue22_shared_writer_poller.py 08_Tests/unit/consumer/test_market_rest_bridge.py 08_Tests/unit/consumer/test_issue22_durable_feed_state.py 08_Tests/unit/consumer/test_issue22_market_feed_supervisor.py
```

Expected count: **142 tests** (the previously observed 141 on PR #54 HEAD plus one new sanitization regression test). This is an expectation until a new local run reports it. Preserve the clone and log on either result; do not use GitHub Actions or automatically retry/fix in the same run.

## PR #57 test-only diagnostics contract hardening (2026-10-28)

Branch: `test/issue22-diagnostics-contract-hardening-20261028`  
Base: PR #56 tested HEAD `ed7ea78b59f5dcc1bf8aac8559140b5f275d2192`.

This test-only follow-on covers three gaps from the S2 matrix:
- whole-response diagnostics schema and hostile top-level event metadata across disabled/enabled branches;
- KOSDAQ blocked-without-snapshot and partial-snapshot cases;
- existing timestamp metadata are checked for allowlisting without changing current RECEIVED_AT-based freshness semantics.

No implementation or runtime policy changes. Preserve snapshot route 404 semantics, P1–P10, 300-second max freshness, default capture disabled, READ_ONLY, execution disabled, and orders unauthorized.

Expected scope: exactly the existing diagnostic unit-test file plus this grouped-validation note, relative to PR #56 HEAD `ed7ea78b59f5dcc1bf8aac8559140b5f275d2192`. The branch contains two commits and two changed files relative to that base; no app implementation file is changed. Baseline PR #56 had 142 passing tests; this branch adds four parametrized cases, so **expected total is 146 tests**. This is an expectation only and is not a validation result. Before running, verify exact head/base ancestry, these two changed paths, `git diff --check`, and preserve run/log artifacts. No GitHub Actions. One grouped offline validation in a fresh isolated clone is permitted only after explicit project authorization for local execution.


## PR #58 follow-on — deterministic received_at freshness boundary tests (2026-10-28)

Candidate branch: `test/issue22-diagnostics-freshness-boundaries-20261028`
Base / exact PR #58 HEAD: `302939d355a518ddca5b00aeafe13bb03a3432cb`

This test-only follow-on adds eight parameter cases to `08_Tests/unit/consumer/test_market_rest_bridge.py`:
- received_at ages 0, 0.001, 299.999, 300.0, and 300.001 seconds against the current 300-second policy ceiling;
- future, malformed and timezone-naive received_at inputs fail closed.

The test freezes the poller's clock and asserts the current inclusive policy `0 <= age <= max_age_seconds`, using `RECEIVED_AT` as the age basis. It does not change implementation, timestamp precedence, cadence, route semantics, official P1–P10, or the 300-second maximum.

Expected scope relative to the exact base: the focused test file and this grouped-validation note only. Tests have **NOT RUN**. Do not infer a pass or test count until a single approved offline run reports it. No Actions; no local execution until separate exact-scope approval. Preserve the isolated-clone-only validation plan and all existing guardrails.


## PR #60 — invalid explicit-cursor constructor contract (2026-10-28 KST)

Candidate branch: `test/issue22-explicit-cursor-contract-20261028`  
Exact base: PR #59 tested HEAD `0628475a6d5d0f378379279a5a8176d9a60e954d`

This test-only follow-on adds five parameter cases for invalid `start_after_sequence` inputs: `None`, `-1`, `True`, `"1"`, and `1.5`. It asserts that the poller raises the existing `ValueError` contract before inspecting the supplied source database path. Existing tests remain the valid-zero-cursor control and cover restart/checkpoint semantics.

Expected scope relative to the exact base: exactly:
- `08_Tests/unit/consumer/test_issue22_shared_writer_poller.py`
- `10_Ops/docs/ISSUE22_GROUPED_LOCAL_TEST_BUNDLE_2026-10-22.md`

No runtime implementation, configuration, route status, cadence, freshness policy, P1–P10, capture-default, read-only, execution, or order-authorization change. This candidate has **NOT BEEN EXECUTED**. The five cases are a proposed regression assertion, not a test result.

Before any local execution: verify the PR base/head SHAs and ancestry, exact two-file changed-path list, and `git diff --check`. Then, only after separate exact-scope authorization, run the existing grouped offline pytest bundle once in a fresh isolated clone and retain the transcript, exit code and SHA-256. No GitHub Actions, retries, live probe, source DB access outside synthetic fixtures, or canonical checkout access/modification. Passing this test cannot establish live snapshot 404 root cause or E1–E12 recovery.
