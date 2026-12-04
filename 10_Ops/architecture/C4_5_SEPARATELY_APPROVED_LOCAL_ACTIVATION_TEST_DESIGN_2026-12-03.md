# C4-5 — Separately Approved Local Activation Test Design

Date: 2026-12-03
Status: DESIGN ONLY — NOT APPROVED FOR EXECUTION / NOT IMPLEMENTED
Design base: C4-2 + Storage combined validation HEAD `e96d8e7ceccb753eb75b41170d43495e725cda9e`
Related validated slices: C4-1 (#185), C4-2 (#186), Storage regression (#187), C4-3 (#188), C4-4 (#189)

## 1. Purpose and decision boundary

Define a narrowly scoped, separately approved **local synthetic activation test** for one StorageIngestionRuntime / StorageIngestionHost session using temporary local SQLite and segment paths, preconstructed synthetic dependencies, and Fake REST / Fake Realtime transports only.

This document is a test design, not an execution authorization. Creating this document, approving this document's content, passing C4-4, or changing a test fixture does not authorize the activation test. Execution requires a separate explicit operator approval recorded against an immutable test manifest and exact code/config identity.

The test must not start, probe, configure, or modify live Gateway Adapter / Consumer processes, Kiwoom OpenAPI+, real REST endpoints, real WebSocket endpoints, credentials, Production DB, collectors with real transports, or any order/execution capability.

## 2. Source baseline and verified constraints

Reviewed records and source at exact combined base `e96d8e7ceccb753eb75b41170d43495e725cda9e`:

- C4 design: `10_Ops/architecture/C4_OPS_INTEGRATION_DESIGN_2026-12-03.md`.
- Storage preflight: `runtime/storage_host_preflight.py`.
- C4-2 entrypoint: `runtime/storage_host_entrypoint.py`; it is explicitly dry-run/preflight-only and does not construct Runtime/Host/SQLite.
- Storage lifecycle: `runtime/storage_ingestion.py`, `runtime/storage_ingestion_host.py`, `runtime/synthetic_application.py`.
- Storage policy: `10_Ops/config/storage_ingestion_host_v0.1.json`.
- Fake REST / Realtime transports: `transport/fake_transport.py`, `transport/fake_realtime.py`.
- C4-4 lifecycle integration evidence: PR #189, exact tested HEAD `551069cd1460551bf7176963b28f81f8a058fc7e`, owner-reported Windows/Python 3.12: new C4-4 tests 3 passed; full `08_Tests` 574 passed, 1 skipped, 0 failed.

Verified existing policy values:
- `enabled=false`
- `activation_authorized=false`
- `mode=SYNTHETIC_ONLY`
- `production_path_allowed=false`
- `network_start_allowed=false`
- `oauth_allowed=false`
- `live_subscription_allowed=false`
- `execution_enabled=false`
- `orders_authorized=false`
- all three lifecycle ordering requirements true.

The existing C4-1 Preflight deliberately requires both activation flags remain false, requires a pre-existing DB target, and performs no DB open/create. It is not a C4-5 activation permit and must not be relaxed or repurposed. C4-2 entrypoint remains dry-run only. C4-5 does not change either.

C4-4 validates synthetic composition/Host start-stop using pytest temporary paths and fake transports. It does not validate an operator-invoked local activation wrapper, Windows process environment containment, or a separately approved run manifest. Those are the C4-5 design gaps addressed here.

## 3. Scope: the only permitted activation under this design

The test is one-shot and local, with all of the following fixed:

1. One newly created, unique temporary test root under an operator-designated non-production test directory.
2. One new SQLite file created only inside that root by the explicitly approved test run.
3. One new realtime segment directory created only inside that root.
4. One unique session ID and host instance ID tied to the immutable run manifest.
5. One explicitly constructed `StorageIngestionRuntime` and `StorageIngestionHost` (or `build_synthetic_application` composition).
6. Zero or more **preconstructed test-only** collector/runner dependencies; any transport is an instance of `FakeRestTransport` or `FakeRealtimeTransport`.
7. Bounded synthetic frames / responses and deterministic stop.
8. One orderly shutdown, post-close verification, and evidence manifest.

No long-running daemon, background service, Ops-managed role, PID file, auto-start, scheduled task, retry loop, auto-recovery, or automatic restart is in scope.

The test shall not use the repository's operational `runtime_data/storage_ingestion/` paths. It shall not reuse a previous test directory, production-like DB, Consumer DB, market-capture DB, retention evidence, or any existing session/segment path.

## 4. Approval protocol — separate and explicit

### 4.1 Required approval record

Before any test activation, an operator must explicitly approve a complete immutable run manifest containing:

- repository and exact commit SHA;
- test harness path and SHA256;
- Python executable/version and architecture;
- absolute test-root parent (not a DB/segment path to be guessed by code);
- newly generated unique run ID, session ID, and host instance ID;
- exact derived SQLite and realtime-root paths;
- schema file path and SHA256;
- immutable config snapshot and SHA256;
- queue maximum, sequence range, realtime event cap, maximum REST requests and maximum realtime frames;
- exact fake transport classes and their permitted response fixtures;
- allowed filesystem roots and expected files;
- start/stop procedure and timeout values;
- success criteria, abort conditions, cleanup policy;
- an explicit statement: no live Adapter/Consumer, OpenAPI, credentials, network transport, REST/WebSocket endpoint, Production DB, execution or orders.

The manifest is reviewed and frozen before activation. Any change to SHA, paths, config, Python environment, fixture, bounds, or approval record invalidates the approval and requires a new approval.

### 4.2 Approval evidence

Approval is recorded as a distinct signed/operator-authored approval artifact or GitHub issue/PR comment that states the exact manifest digest and explicitly authorizes **one run**. A general request to “continue C4-5”, C4-4 PASS, design review, PR approval, or a GitHub merge is not that authorization.

No credentials or secrets may be included in the manifest or approval record.

### 4.3 Default-deny behavior

- Missing approval: no directory creation, DB creation/open, Runtime/Host construction, or transport calls.
- Missing/malformed manifest: BLOCKED.
- Manifest digest mismatch or code/config SHA mismatch: BLOCKED.
- Any live/network/credential/production/order flag true or unknown: BLOCKED.
- Existing target file/directory or path alias/reparse point: BLOCKED; never reuse or overwrite.
- Existing process / competing run identity: BLOCKED; do not stop the other process.
- No interactive prompt may silently turn a missing approval into approval.

## 4.4 Authenticated operator identity — mandatory gate

A non-empty `approved_by` string is attribution only; it is not authentication and MUST NOT satisfy the approval gate.

Before C4-5B can construct Runtime/Host or create a run directory, approval MUST be authenticated by one of these separately reviewed mechanisms:

1. **Signed approval artifact (preferred):** a detached signature over the canonical approval payload, verified with a pinned operator public key whose fingerprint is supplied by an independently trusted policy/configuration source. The signed payload MUST include the exact manifest SHA256, repository, commit SHA, run ID, approval ID, action, max_runs=1, issued-at and expiry.
2. **Authenticated GitHub approval evidence:** a GitHub approval/comment event retrieved through an authenticated GitHub API identity, with the expected repository permission/role checked independently, and with an immutable reference to the exact manifest digest and one-run action. A copied comment body, username text, PR review state, merge event, or unverified webhook payload is insufficient.

The verifier MUST establish:
- signature/identity validity and trust-chain or authenticated account identity;
- operator authorization for this action (not merely account existence);
- key/identity validity at approval time and revocation/expiry policy;
- exact digest and all run bindings;
- that the approval channel itself was not supplied by the untrusted manifest;
- fail-closed behavior on missing trust roots, unavailable identity provider, ambiguous identity, stale/revoked key, or unverifiable event.

No private key, token, secret, or credential is stored in the repository, manifest, approval file, or evidence. The C4-5A validator may parse and bind approval metadata, but its current `approved_by` string check MUST be reported as **UNAUTHENTICATED ATTRIBUTION**, never as authenticated approval. The authenticated verifier belongs to a separately reviewed C4-5B boundary and is a hard prerequisite to any activation harness.

## 4.5 Atomic one-run consumption and replay prevention — mandatory gate

`max_runs=1` and an absent target path do not consume authorization. Read-only preflight may be repeated and must never claim that it has reserved or consumed the run.

C4-5B MUST implement a single-use claim protocol:
- derive a stable claim identity from the signed approval ID + manifest SHA256 + run ID;
- after authenticated approval and read-only preflight, atomically claim the run using an OS-enforced exclusive primitive (for example, exclusive directory creation or create-new file semantics) under the already verified approved parent;
- bind the claim record to the exact code SHA, manifest digest, approval ID, run ID and authenticated operator identity;
- ensure the claim is created before Runtime/Host construction, SQLite open/create, or transport interaction;
- treat an existing claim, partial claim, conflicting run root, or uncertain write outcome as consumed/blocked; never overwrite, repair, delete, or retry it;
- reject concurrent invocations so at most one process can pass the claim boundary;
- preserve the claim for both PASS and FAILED/ABORTED outcomes; a retry requires a new run ID, newly approved manifest digest, and new signed approval;
- never provide an automatic unlock, TTL-based release, retry, or cleanup path that re-enables a consumed approval.

If the process crashes during claim, the claim remains consumed and requires manual evidence review plus a new authorization. The harness must not infer “not consumed” from a missing final evidence file.

## 4.6 Actual Fake Transport dependency graph proof — mandatory gate

The manifest class-name allowlist is declarative metadata only. It does not prove that a Collector/Runner actually received a Fake transport, nor that a nested factory can create a live client.

Before Host/Runtime construction, C4-5B MUST prove the complete runtime dependency graph from the concrete objects that will be started:
- enumerate every Collector, Runner, Scheduler callback, transport adapter, client factory, and nested dependency reachable from the synthetic composition;
- require explicit constructor injection of concrete `FakeRestTransport` / `FakeRealtimeTransport` instances (or an explicitly approved in-memory fake); reject omitted/default arguments and implicit factories;
- assert concrete runtime types and object identities; bind the enumerated dependency graph and transport fixture identities to the immutable manifest digest;
- fail on any real REST/WebSocket client, URL/session client, socket, subprocess, environment credential lookup, OAuth/token provider, dynamic import/factory, or uninspectable/opaque dependency;
- prohibit transport creation or dependency replacement after graph verification; freeze the graph or re-check identity immediately before start;
- use bounded fake fixtures and assert all observed requests/frames are served by those exact injected instances;
- retain sanitized graph evidence (component role, concrete class, stable object binding/fixture ID and verification result), excluding secrets and absolute local paths.

Static source inspection or a manifest list of fake class names alone is insufficient. If any node cannot be enumerated or proven fake-only, result is BLOCKED. No real dependency may be probed “to confirm” that it is not live.

## 5. Pre-activation validation (read-only)

The pre-activation validator runs before Runtime/Host construction and before opening SQLite.

It must:

1. Verify exact repository commit and test harness hash.
2. Verify explicit one-run approval binds to the same manifest digest.
3. Verify Python version/architecture and import resolution is from the expected repository source tree/venv.
4. Validate the chosen parent root exists and is an allowed non-production test location.
5. Derive child paths from run ID; reject absolute user-supplied DB/segment paths, traversal, drive/UNC paths, aliases, symlinks, junctions and reparse points.
6. Verify all derived child paths are new and absent. The validator must not create them.
7. Verify schema file exists and its hash matches the manifest.
8. Verify the run configuration is a strict allowlisted object, with no unknown keys.
9. Verify mode is `SYNTHETIC_ONLY`; all live/network/production/OAuth/credential/order flags are exactly false.
10. Verify queue, sequence, request and frame bounds are positive and within manifest-approved ceilings.
11. Verify every collector/runner is constructed with an explicitly injected fake transport; reject default transport construction, URL clients, sockets, subprocesses, environment credential lookup and hidden dependency factories.
12. Emit a sanitized `PREFLIGHT_READY_FOR_APPROVED_TEST` or stable BLOCKED reason code.

Preflight must be side-effect-free. It may read metadata and files needed for hash verification, but must not create paths, SQLite files, capture sessions, Runtime, Host, collectors, schedulers or runners.

Important implementation distinction: the C4-1 StorageHostConfig/Preflight currently rejects enabled/authorized=true and requires DB target pre-existence. It remains unchanged and should be described as policy/dry-run validation only. C4-5 needs a distinct test-run manifest validator with a test-only permit; it must not fake the current operational policy values or treat C4-1's `allowed_to_consider_activation` as an authorization.

## 6. Activation procedure — after approval only

Execution is permitted only after Sections 4 and 5 pass against the same immutable manifest.

1. Record `ACTIVATION_APPROVED` with UTC timestamp, manifest digest, exact code SHA and run ID.
2. Create the unique run directory with exclusive-create semantics. If it already exists, abort; never clean it and retry automatically.
3. Recheck path containment and absence after directory creation to reduce time-of-check/time-of-use risk.
4. Create the SQLite DB only at the derived temporary path through the approved Runtime start. Initialize the repository schema and create one unique session.
5. Construct the Runtime using explicit config and already-constructed test-only dependencies. Do not resolve transports/tokens from environment.
6. Build Host/composition inertly, then call explicit `start()` exactly once.
7. Confirm Runtime Writer is RUNNING before any runner is allowed to start, honoring `require_writer_running_before_runner_start=true`.
8. Execute only the manifest-bounded fake REST responses and fake realtime frames. No unbounded scheduler loops: every schedule/frame count must be capped by the test harness, and the scheduler interval must prevent surprise repeat requests.
9. Record sanitized lifecycle transitions and counters only; do not store token values, request authorization headers, raw secrets, or external endpoint data.
10. Trigger orderly stop immediately when the finite fixtures are consumed or the approved maximum is reached.

No invocation from `start_gateway.ps1` or `stop_gateway.ps1` is permitted. No Ops role flag, operational JSON file, or status calculation is changed by this test.

## 7. Required lifecycle order and postconditions

### 7.1 Start order

- Composition construction is inert.
- Runtime opens only the unique temporary SQLite file.
- Schema initialization and unique session creation succeed.
- StoreSequenceAllocator, RealtimeSegmentStorageWriter and central StorageWriter use the Runtime-owned SQLiteStore/connection contract.
- Writer reaches RUNNING before Host-owned Realtime runners start.
- Host opens operation admission only after Runtime reaches RUNNING.
- Schedulers/runners start only through the explicitly invoked synthetic composition.

### 7.2 Stop order

The existing Host contract remains authoritative:

1. close normal Host intake and mark attached schedulers stopping;
2. drain already accepted Scheduler submissions;
3. cancel/finish Host-owned runner tasks;
4. close runner transports in reverse binding order;
5. wait for in-flight Host operations to reach zero;
6. stop Runtime/Writer and drain queued writes;
7. finalize all realtime segments;
8. mark capture session CLOSED for orderly shutdown (or CRASHED for forced/crashed cleanup);
9. close the sole SQLite connection;
10. verify externally through a separate read-only SQLite connection after Runtime has closed its own connection.

Do not reorder Runtime ahead of Runner/Scheduler shutdown. Do not stop Consumer as part of Storage shutdown.

### 7.3 Success postconditions

A run is PASS only when all conditions hold:

- Host state CLOSED; Runtime state CLOSED; Writer drained/closed.
- active operation count = 0; scheduler has no accepted work outstanding.
- every runner task is completed/cancelled as expected; fake realtime transport reports disconnected.
- all fake REST requests match the manifest fixture count; no unqueued/unexpected request.
- session row exists once and is CLOSED.
- no raw_segment row remains OPEN; segment files are contained under the run root and Catalog status is CLOSED.
- sequence values are unique and monotonic; expected capture counts and segment counts match fixtures.
- schema/config/test harness hashes still match the manifest.
- DB connection can be independently reopened read-only after Runtime shutdown, and no Runtime connection remains open.
- no paths/files were written outside the unique run root except the predeclared sanitized evidence output directory.
- Adapter/Consumer process identities and statuses were not read or changed by the harness.
- network/credential/execution/order counters remain zero; any inability to prove zero is BLOCKED, not PASS.

If no Realtime or REST fixtures are approved, those components are omitted rather than substituted with live transports.

## 8. Abort / failure conditions

Abort immediately and fail closed on:

- approval missing, stale, mismatched or already consumed;
- code, schema, config, Python executable or dependency identity mismatch;
- root/path creation conflict, reparse point, symlink, traversal, alias or containment uncertainty;
- Runtime/Host/Writer fails to reach its required state;
- any unexpected URL/transport/socket/subprocess/credential access;
- unexpected request count, fixture exhaustion, extra frame, queue overflow, write error, sequence conflict or segment/catalog mismatch;
- Scheduler does not drain, active operations do not reach zero, runner close fails, Writer drain fails, session finalization fails or SQLite close/reopen verification fails;
- disk free space drops below the manifest floor;
- unexpected process or external modification under the run root;
- any evidence that the test is affecting Adapter, Consumer, Production DB or other runtime.

Failure handling:
- close Host intake immediately;
- invoke Host/Runtime failure cleanup exactly once when safe;
- use the existing fail-closed cleanup semantics; preserve FAILED/CRASHED state where orderly close cannot be proven;
- do not delete, repair, truncate, overwrite, quarantine-rewrite, retry, restart, or silently reuse artifacts;
- preserve the entire run directory read-only for diagnosis;
- report BLOCKED/FAILED with sanitized reason codes;
- require a new run ID and separate approval for a retry.

Do not kill or restart Adapter/Consumer. Do not modify or clean another process's files.

## 9. Evidence package

Every attempted run, including aborted runs, produces a sanitized evidence package containing:

- approval record reference and manifest SHA256;
- repository commit / code / schema / config hashes;
- Python environment identity;
- run ID, session ID and host instance ID;
- preflight result and reason codes;
- timestamped lifecycle transitions;
- Host/Runtime/Writer state snapshots;
- bounded request/frame/capture/sequence/segment counts;
- queue high-water mark and drain result;
- session finalization result;
- segment Catalog and file verification result;
- read-only reopen result;
- unexpected side-effect scan result;
- final PASS / FAILED / BLOCKED disposition;
- operator identity and explicit approval reference.

Never include:
- access tokens, authorization headers, APP KEY/SECRET, certificate data;
- full raw payloads or private user data;
- absolute production paths or unrelated process command lines;
- credentials or local environment dumps.

Evidence may be committed only as sanitized compact metadata after review; DB, NDJSON segment payloads, temp directories and raw captures remain local and gitignored. Cleanup is a separate operator decision after evidence has been preserved and verified.

## 10. Implementation plan after design approval

C4-5 must be delivered as multiple independently reviewable slices. This document does not authorize implementation of an automatic activation route.

A. **C4-5A — Test-run manifest + validator (no activation):**
- add a strict one-run manifest schema and hash/approval binding;
- validate unique run ID, temporary-root containment, absent targets, schema/config/code identity, fake-only dependency declaration, bounds and safety flags;
- tests assert validation performs no directory or DB creation, Runtime/Host construction, transport call or network activity.

B. **C4-5B — Explicit test-only activation harness (not Ops):**
- authenticate the named operator using a signed approval artifact verified against an independently pinned trust root, or an authenticated GitHub approval event plus independently checked repository permission; non-empty `approved_by` text is never authentication;
- verify signature/identity, operator authorization, expiry/revocation, and exact binding to manifest SHA256, repository, commit SHA, run ID, approval ID, action and max_runs=1;
- consume the approval atomically before any Runtime/Host construction or DB/transport side effect using an exclusive claim; preserve the claim on PASS, failure, abort or crash, reject concurrent/replayed use, and require a new run ID + new approval for retry;
- enumerate and verify the concrete dependency graph of every Collector/Runner/Scheduler callback/factory; assert actual injected Fake transport instances and object identities, reject default/live factories and opaque/uninspectable nodes, then freeze/re-check the graph immediately before start;
- emit sanitized proof of authenticated principal, single-use claim, and fake-only graph verification without secrets or absolute local paths;
- a separately named test/validation command accepts one approved manifest and authenticated approval reference; fail closed unless all of the above and preflight pass;
- exclusive-create the unique run root, instantiate only explicit synthetic composition and Fake transports; no operational config ingestion, Ops launch integration, default transport or environment credential lookup;
- perform one-shot bounded run with deterministic shutdown.
- a separately named test/validation command accepts one approved manifest and approval reference;
- fail closed unless preflight and approval both pass;
- exclusive-create unique run root, instantiate only explicit synthetic composition and Fake transports;
- no operational config ingestion, Ops launch integration, default transport or environment credential lookup;
- one-shot bounded run with deterministic shutdown.

C. **C4-5C — Windows owner-run activation evidence:**
- exact immutable HEAD / manifest digest;
- preflight no-side-effect proof;
- one approved local run under the temporary root;
- successful stop/finalization/read-only reopen;
- path and side-effect audit;
- full relevant test regressions and clean Worktree.

D. **Separate decision after C4-5C:**
- review evidence and operational implications;
- this does not automatically authorize Production DB, live REST/WebSocket, real Collector/Scheduler, Ops integration, Adapter/Consumer lifecycle coupling, automatic recovery or service startup. Those require separate design and explicit approvals.

## 11. Approval checklist (must remain unchecked until explicitly granted)

- [ ] C4-5 design reviewed.
- [ ] Test-run manifest schema reviewed.
- [ ] Exact code/schema/config hashes frozen.
- [ ] One-run manifest generated and hash verified.
- [ ] Temporary root parent explicitly selected and approved.
- [ ] No existing DB/session/segment path collision.
- [ ] Operator approval authenticated against an independently trusted key/account and authorization policy.
- [ ] Approval atomically consumed exactly once; replay/concurrency rejected.
- [ ] Concrete Collector/Runner dependency graph enumerated; every actual injected transport instance verified Fake-only.
- [ ] Fake-only transport/dependency graph verified.
- [ ] All safety flags verified false.
- [ ] Bounds / disk floor / timeout values reviewed.
- [ ] Explicit one-run operator approval recorded against manifest digest.
- [ ] Preflight passed without side effects.
- [ ] Separate execution window authorized.

No checklist item is implicitly checked by this PR.

## 12. Decision

C4-5 is defined as a separately approved, one-shot, synthetic-only local activation under a unique temporary root. Approval is manifest-bound and single-run. Preflight must be side-effect-free; activation is explicit and bounded; shutdown and postconditions are verified independently; failures preserve artifacts and never auto-retry.

Current operational Storage policy remains `enabled=false` and `activation_authorized=false`. C4-1 remains dry-run/policy-only. C4-2 remains dry-run-only. C4-3 remains status-only. C4-4 remains validated synthetic test coverage. No operational activation or production readiness is established by this document.


## 13. Additional C4-5B hard gates added 2026-12-04

The following are implementation blockers, not advisory checklist items: (1) authenticated operator identity; (2) atomic single-use approval consumption with replay/concurrency prevention; and (3) concrete runtime Fake dependency graph proof. C4-5A's current metadata binding does not itself satisfy these controls. No C4-5B activation may begin until each gate has an independently testable implementation and evidence. Path validation must reject links/reparse points at every existing ancestor, including ancestors above the selected test-root parent and repository root.
