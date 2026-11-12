# Minimum Operational Gateway Completion Plan

Date: 2026-11-10 (KST)
Status: ACTIVE WORKING PLAN — narrow scope
Repository: cje2142/AI-Kiwoom-Gateway
Base Main: 8f06d39a14a193ab9265caaa127bddc88b7a1715
Plan branch: docs/gateway-normalization-3-stage-plan-20261105
Supersedes: the previous three-stage normalization sequence for the immediate completion objective only.
Historical records remain in Issue #22 / #23 / #82 and existing PRs; they are not deleted.

## 1. Single project goal

Complete the **minimum real-use integrated Kiwoom Gateway** on the existing Windows PC and repository.

The required outcome is that OpenAPI+ real-time data and REST read-only market data can both be obtained in the same Gateway operating environment, while remaining isolated in separate processes where appropriate, and that the existing Consumer can receive both data paths.

This is one operational product with process isolation, not two newly created Gateway projects.

Do not expand this goal into Source-Time research, Futures history continuation, strategy, dashboard, scheduler, watchdog, or long-duration platform work.

## 2. Claude diagnosis — adopted as the working diagnosis, not an unproven fact

The independent Claude review identified implementation/wiring gaps rather than evidence of a Kiwoom API-to-API conflict:

1. The Consumer does not call Kiwoom REST directly. It reads persisted REST Raw captures from SQLite through an optional read-only poller.
2. The default ops_config_v0.1.json sets consumer.market_capture.enabled=false and leaves the database path, max age and cursor unset. With that configuration, Consumer REST Snapshot ingestion is not active.
3. start_gateway.ps1 starts the OpenAPI+ Adapter and Consumer, forwards the optional market-capture arguments only when configured, and then records REST credential presence. It does not itself execute a REST market-data request.
4. A separate REST capture path already exists: capture_market_snapshot_production_readonly.py uses the existing OAuth issuer, REST collector, HTTP transport and SQLite writer. run_rest_shadow_series.ps1 starts that tool in a separate Python process for each probe.
5. run_combined_production_shadow.ps1 can run REST shadow probes and OpenAPI+ shadow observation concurrently as separate processes. This proves an orchestration path exists; it does not prove that the resulting REST captures are delivered to the Consumer.
6. run_rest_shadow_series.ps1 currently assigns a separate SQLite database to each probe. That is not automatically the same stable DB path that the Consumer poller reads.
7. restart_consumer.ps1 on Main does not pass the optional market-capture arguments or set the Core PYTHONPATH, unlike start_gateway.ps1. Existing Draft PR #76 supplies this parity fix; its exact-head SafeOffline evidence is 3 focused tests passed. Reuse that work; do not duplicate it.

**Current diagnosis:** the clearest evidenced issue is a broken/incomplete REST acquisition → persistent Raw DB → Consumer ingestion operating path and inconsistent Consumer start/restart configuration. There is no evidence that OpenAPI+ OCX and REST HTTP inherently conflict. This does not rule out an undiscovered runtime conflict, but that is not the current leading explanation.

## 3. Target operating layout — reuse existing components

~~~
One Windows PC / one AI-Kiwoom-Gateway operations boundary
|
+-- OpenAPI+ Adapter process (existing C# x86 / OCX)
|     - manual login
|     - localhost 127.0.0.1:18765
|     - real-time callback/event buffer
|
+-- REST read-only capture process (existing Python collector/tool)
|     - separate process from OCX
|     - existing OAuth issuer + HTTP transport
|     - writes to one explicitly selected Raw SQLite DB
|
+-- Consumer API process (existing Python Consumer)
      - localhost 127.0.0.1:18766
      - existing OpenAPI+ bridges read Adapter API
      - existing SQLite poller reads the same REST Raw DB read-only
      - exposes the existing Consumer Snapshot/diagnostic API
~~~

Keep one repository, one operational owner and the existing safety model. Process separation is intentional isolation of OCX and REST execution; it is not a redesign or a second repository.

## 4. Minimum work only

### Work 1 — preserve existing Consumer configuration across start and reconnect

- Reuse Draft PR #76 (fix: preserve opt-in market capture on Consumer reconnect).
- It forwards the same configured market-capture DB, max-age, start-after-sequence and poll interval arguments as the normal start path, and restores the Core source path for the child process.
- Existing focused validation: PowerShell AST parse PASS; `git diff --check` PASS; `08_Tests/unit/ops/test_controlled_gateway_action.py` 3 passed in 0.08s at exact PR #76 HEAD `a77ca97c2cbd8a9cd571c02147ac29508d5cf7f7` (recorded in PR #76 comment `6656020585`). No review submissions or additional validation evidence were found during the 2026-11-11 recheck.
- N1 disposition: COMPLETE for the existing reconnect-parity implementation and its offline SafeOffline evidence. Live reconnect behavior and Market Capture ingestion remain unproven and are not N1 acceptance criteria.
- Do not recreate the fix or rerun the unchanged test bundle. PR #76 remains Draft/Open/Unmerged under the repository's no-merge rule.

### Work 2 — connect the existing REST capture output to the existing Consumer

- Use the existing REST capture tool and existing Raw SQLite schema/writer. Do not create a new REST client, OAuth system, DB schema, API service or Gateway repository.
- Select one explicit Raw DB path for the operational capture and configure the Consumer poller to read that exact same file in read-only mode.
- Provide the Consumer's required --market-capture-db, --market-capture-max-age-sec, --market-capture-start-after-sequence and optional --market-capture-poll-sec values through the existing configuration/start path.
- Do not guess a DB path, cursor, max-age or poll interval. Reuse an already-approved operational value where available; otherwise record only the missing configuration value and stop before live operation.
- Do not use the per-probe DBs produced by the REST shadow-series runner as if they were a shared Consumer database. The shadow runner remains a separate diagnostic path, not the basic data-delivery path.

### Work 3 — one bounded end-to-end acceptance

Use existing components once; do not create a new harness or repeat previous broad tests.

Acceptance requires all of the following in the same operating window:
1. Existing OpenAPI+ Adapter remains connected and registered; where the market is open, its real-time sequence/callback advances.
2. Existing REST capture tool completes its allowlisted read-only requests and persists the required records to the configured Raw DB.
3. Consumer is running with the exact same DB path and explicit cursor/max-age arguments.
4. Consumer market-ingest diagnostics show the poller enabled and the required KOSPI/KOSDAQ Snapshot endpoints return their expected data.
5. Adapter and Consumer remain healthy while the REST capture runs; no second OCX/Adapter is launched and no process lifecycle workaround is used.

A REST OAuth token success, a six-record DB persistence result by itself, an Adapter READY state by itself, an HTTP 200 health response, or an offline test is not end-to-end acceptance.

If the bounded acceptance fails, fix only the first failing link in this chain. Do not add adjacent projects or new workstreams.

## 5. Current evidence and exact outstanding items

| Item | Current evidence | Disposition |
|---|---|---|
| OpenAPI+ Adapter | Existing C# x86/OCX implementation; historical READY/PRODUCTION/Connected evidence; actual market-time callback is not proven by the 10/9 record | Implemented; live state must be observed in the final acceptance window |
| REST collector | Existing OAuth/HTTP collector and one-shot read-only capture tool; 2026-11-10 BWU-17 persisted six allowlisted KOSPI/KOSDAQ records | Collector path exists; standalone capture persistence is proven for that run |
| REST-to-Consumer link | Consumer has a read-only SQLite poller; default config is disabled and DB path/cursor/max-age are unset | Not operationally wired by default |
| Start/reconnect parity | Main start_gateway.ps1 forwards configured poller arguments; Main restart_consumer.ps1 omits them | Targeted correction already exists in PR #76; not merged/applied |
| Concurrent orchestration | Existing run_combined_production_shadow.ps1 starts REST series and OpenAPI+ observation separately | Existing concurrent shadow path; not proof of Consumer ingestion |
| Integrated real-use acceptance | No same-window evidence proves Adapter + REST capture + Consumer delivery together | NOT PROVEN |

## 6. Explicitly deferred — not part of this completion target

The following work is retained historically but must not block minimum Gateway operation:

- ALL_MARKETS_FRESH_INPUT_GATE / provider Source-Time semantics / 300-second freshness research (Issue #82). Keep existing fail-closed behavior; do not alter the threshold or infer timestamps.
- OPT50011/OPT50029 live continuation and Futures Collector acceptance (Issue #23 / PR #24 and Futures PR #25).
- Cross-project Stage 3 operational hardening, watchdog, recurring scheduler, automatic recovery, and long-duration shadow campaigns.
- PR #77 bridge opt-out, PR #78 Raw metadata, PR #80 Snapshot schema changes except where a concrete minimum-path failure demonstrates they are required. Do not bundle them automatically.

These items are not cancelled; they are outside the minimum operational Gateway completion scope.

## 7. Non-negotiable safety and repository rules

- No GitHub Actions.
- No direct Main update, PR merge, PR retarget, deployment, or branch cleanup.
- Keep OpenAPI+ manual login, one Adapter/OCX owner, localhost-only listeners.
- Keep read_only=true, execution_enabled=false, orders_authorized=false.
- No order/account/transaction execution path.
- No credentials, tokens, account identifiers, raw private payloads, or local DB content in GitHub.
- No live REST capture, OAuth/provider request, Consumer lifecycle action, DB/config/cursor change, or process start/stop unless covered by the applicable explicit operation authorization.
- Preserve existing worktrees, local logs, databases and evidence.
- Do not repeat completed investigations or unchanged test bundles.

## 8. Completion definition

**Minimum operational integrated Gateway = PASS only when the bounded same-window acceptance in Work 3 passes.**

Until then the truthful status remains PARTIAL / NOT PROVEN. Documentation, code presence, historical isolated captures and offline tests do not change that status.

## 9. Historical source references

- Issue #22 — REST capture, Consumer ingestion, BWU-17/BWU-19 evidence and historical operating observations.
- Issue #82 — Source-Time/Freshness investigation, deferred from this target.
- Issue #23, Gateway PR #24 and Futures PR #25 — Futures history continuation, deferred from this target.
- PR #76 — existing Consumer reconnect configuration parity correction.
- PR #77 — optional OpenAPI bridge isolation switch; not required automatically.
- PR #67 — existing 2026-11-10 one-shot capture evidence.

## 10. Execution checkpoint — 2026-11-10 KST (GitHub-only)

### Scope lock and architecture confirmation
- Confirmed target remains one AI-Kiwoom-Gateway operating system/repository boundary with three intentionally isolated processes: existing OpenAPI+ Adapter (C# x86/OCX), existing REST read-only capture process (Python/OAuth/HTTP → Raw SQLite), and existing Consumer (Python; Adapter bridge + read-only poller of the same Raw SQLite).
- Process isolation is intentional; this is not two Gateway products and does not require a new repository, API platform, OAuth client, or DB schema.
- No code, Main config, operational DB, credentials, process, or runtime was changed in this checkpoint.

### Static wiring findings
- Main `10_Ops/config/ops_config_v0.1.json` currently has `consumer.market_capture.enabled=false`, empty `database_relative_path`, null `max_age_sec` and `start_after_sequence`, and `poll_sec=1.0`.
- Main `10_Ops/scripts/start_gateway.ps1` already validates the opt-in relative DB path, positive max-age, non-negative sequence cursor, poll interval >=0.2 sec, and requires the DB file to exist before passing Consumer arguments.
- Main `10_Ops/scripts/restart_consumer.ps1` does not forward those optional args. Reuse the existing Draft PR #76 parity correction at exact head `a77ca97c2cbd8a9cd571c02147ac29508d5cf7f7`; do not duplicate it or rerun its unchanged focused test bundle.
- Existing capture tool `09_Validation/tools/capture_market_snapshot_production_readonly.py` accepts `--db` and writes using the existing SQLite Raw writer/schema.
- Existing `run_rest_shadow_series.ps1` deliberately assigns a different `.sqlite3` file to each probe. Those per-probe DBs are diagnostic artifacts and are not a stable shared Consumer DB.
- Therefore the code paths needed for a shared DB are present, but the approved operational DB path and cursor/max-age values are not established by the current Main config or the static source findings. Do not infer them from the shadow runner.

### Operational gate reconciliation
- A historical approved capture is evidence of that historical run only; it is not a current fresh-input source for a new BWU-19 acceptance.
- Existing Issue #22 Gate A–E checklist and approval/provenance restrictions remain authoritative. No duplicate checklist is created.
- Prior checkpoint records say a fresh BWU-17 capture is required only when pursuing a current-input acceptance and only after operation-specific approval plus contemporaneous provenance are present before execution. Exact-run BWU-18 must then be bound to that new run.
- BWU-19 remains separately authorized and isolated; general project autonomy does not authorize provider/OAuth calls, a new capture, Consumer HTTP probes, process lifecycle, or DB/config/cursor changes.
- Do not bypass the unchanged fail-closed 300-second freshness policy or treat `received_at` as `source_time`.

### Ordered minimum normalization stages
| Step | Work | Exit condition | Current state |
|---|---|---|---|
| N0 | Preserve one-Gateway/three-process architecture and scope lock | This section and Sections 1–9 remain the sole active minimum objective | PASS |
| N1 | Consumer start/reconnect config parity | Reuse PR #76 exact tested candidate; no duplicate fix | Candidate exists; Draft/Open |
| N2 | Establish one approved shared Raw DB path and explicit cursor/max-age/poll settings | Same exact DB path supplied to existing capture writer and Consumer read-only poller; all values have existing approval/evidence | BLOCKED — approved operational values not evidenced |
| N3 | Prepare current-input evidence chain | Existing Gate A–E provenance conditions satisfied; operation-specific approval exists before any new capture; exact-run BWU-17 then exact-run BWU-18 | BLOCKED — no current authorization/provenance packet established |
| N4 | Bounded isolated Consumer delivery acceptance (BWU-19) | Separately authorized loopback-only Consumer observation on pinned isolated candidate with dedicated run-scoped DB/cursor/port, endpoint allowlist, bounded timeouts and teardown; no process startup/restart | BLOCKED / NOT RUN |
| N5 | Integrated minimum Gateway acceptance | In one approved same-window run: Adapter identity/connection/callback evidence, REST persistence, Consumer same-DB ingestion, KOSPI/KOSDAQ Snapshot results, Adapter and Consumer health | NOT PROVEN |
| N6 | Completion record | All N5 criteria pass; record exact source pins and bounded evidence; no Main merge/deploy implied | NOT STARTED |

### Immediate next action and stop rule
1. Keep PR #75 and PR #76 Draft/Open/Unmerged and Main unchanged.
2. Do not change Main/default Ops config or invent DB/cursor/max-age values. Do not convert per-probe DBs into the shared operational DB by assumption.
3. Continue only with existing GitHub evidence and the canonical Issue #22 Gate A–E packet. If any required original approval/provenance binding is missing, stop at N3 and record the exact missing item; do not create replacement approval evidence or run capture/HTTP/DB actions.
4. Once N2 values are backed by an already-approved operational record and N3 has a valid operation-specific approval/provenance packet, proceed to the existing bounded sequence without creating a new harness or repeating completed offline tests.
5. Fix only the first failing link in the REST capture → shared Raw DB → Consumer poller → Snapshot chain. Keep Futures, Source-Time research beyond its existing gate, dashboards, schedulers, watchdogs, recovery and long-duration campaigns outside this minimum completion work.

### Current status
- Architecture decision: CONFIRMED.
- Static capture-to-poller plumbing: EXISTS.
- Consumer reconnect parity: EXISTING PR #76 candidate; not applied to Main.
- Shared operational DB and explicit poller values: NOT ESTABLISHED.
- Fresh approval/provenance chain: BLOCKED pending operation-specific conditions.
- BWU-19: BLOCKED / NOT RUN.
- Minimum integrated Gateway: PARTIAL / NOT PROVEN.

### Safety reaffirmation
No GitHub Actions; no Main update, merge, PR promotion/retarget, deployment, branch cleanup, runtime/process lifecycle, OAuth/provider/API/TR request, capture, Consumer HTTP probe, DB/config/cursor mutation, credential or private payload publication, or order/account/transaction execution was performed.

## 11. Canonical navigation and related-document precedence (2026-11-10)

For new project work and new ChatGPT sessions, use the dedicated navigation index:
- `01_Docs/GATEWAY_NORMALIZATION_PROJECT_INDEX.md`
- Direct link: https://github.com/cje2142/AI-Kiwoom-Gateway/blob/docs/gateway-normalization-3-stage-plan-20261105/01_Docs/GATEWAY_NORMALIZATION_PROJECT_INDEX.md

The index links this working plan and the authoritative related Issues/PRs, distinguishes Draft proposals from applied Main behavior, records the Main/plan-base SHA difference, and gives the reading order. It does not replace this plan, alter Main, promote any Draft PR, or authorize runtime activity.

**Authority clarification:** this plan is the active working plan for the immediate minimum integrated Gateway objective on its own Draft branch. Approved safety/frozen contracts and the canonical ownership/runtime documents remain controlling. Issue #22 supplies capture provenance and Gate A–E evidence; Issue #82 is deferred Source-Time work; Issue #23 is deferred Futures history work. PR #76/#77/#78/#80 are separate implementation candidates and are not implicitly adopted by this document.

## N2 evidence reconciliation — shared Raw DB and Consumer poller parameters (2026-11-10 KST)

### Result: PARTIAL REVIEW COMPLETE / N2 BLOCKED — DO NOT CONFIGURE OR OPERATE

This is a GitHub-only evidence review under the current PROJECT_OPERATING_GUIDE.md. No local/runtime or database access was performed. Completed tests and captures were not repeated.

### Scope and acceptance
N2 requires one already-approved operational Raw SQLite DB path, an explicit non-negative Consumer starting sequence cursor, an approved positive max-age value, and an approved poll interval. The exact same DB path must be used by the existing REST capture writer and the Consumer's existing read-only poller. A value merely present as a default or inferred from a diagnostic/shadow run does not satisfy the approved-operational-value requirement.

### Main configuration read-back
Main file: `10_Ops/config/ops_config_v0.1.json`
Blob: `b285cd9077bd4435a627eb8cdad07ad77c58c061`

Observed values:
- `consumer.market_capture.enabled = false`
- `consumer.market_capture.database_relative_path = ""`
- `consumer.market_capture.max_age_sec = null`
- `consumer.market_capture.start_after_sequence = null`
- `consumer.market_capture.poll_sec = 1.0`

Interpretation:
- Market Capture is intentionally default-OFF.
- No DB path, cursor, or max-age is configured.
- `poll_sec=1.0` is a code/config default only; no approved operational configuration record was found binding it to an intended shared DB/run.
- Do not enable the feature or change these values as part of N2 evidence review.

### Capture tool and shadow DB distinction
Main capture tool: `09_Validation/tools/capture_market_snapshot_production_readonly.py`, blob `b1f66e1f205e44cf61e81b898c67b99e44efb71e`.
- Supports an explicit `--db`; without one, creates a unique run-scoped DB under `runtime_data/validation/market_snapshot_production_<timestamp>/raw.sqlite3`.
- This establishes a tool capability, not an already-approved stable shared operational DB path.
- Prior run-specific six-record capture evidence is historical persistence evidence only. Do not inspect raw SQLite contents, reuse old RunRoots as new fresh input, or infer a stable DB path from the run tool's default.

Shadow-series behavior is already recorded in the working plan: each probe gets its own DB. Per-probe DBs are diagnostic artifacts, not a shared Consumer DB. They cannot satisfy N2 by assumption.

### Issue #22 evidence reconciliation
Read the existing Issue #22 Gate A–E timeline and the latest relevant capture/Consumer checkpoint records. Existing records state:
- Main capture configuration is OFF and no approved shared DB/cursor/max-age exists.
- A 2026-11-06 RunRoot's exact BWU-18 provenance binding was BLOCKED because original contemporaneous approval/launch artifacts did not bind the approval/window, harness/base pins, capture branch and invocation start to that exact RunRoot.
- Historical 11/02 or 11/04 approvals are not reusable for a later capture run.
- BWU-19 is BLOCKED / NOT RUN; isolated Consumer runtime requires its own separately approved exact candidate, dedicated DB/cursor/loopback port, allowlisted requests, bounded duration/watchdog/teardown, and operation-specific authorization.
- The 2026-11-10 six-record capture may be cited for the exact persistence/read-only result already recorded, but it does not by itself create an approved shared DB configuration, source-time proof, or Consumer delivery acceptance.
- No new live capture, provider/OAuth request, Consumer HTTP probe, or raw DB access was made for this N2 review.

### N2 parameter disposition
| Parameter | Evidence found | N2 result |
|---|---|---|
| Shared Raw DB path | Capture tool accepts `--db`, but no existing approved stable shared DB path is recorded | MISSING / BLOCKING |
| Consumer start cursor | Main config is null; no approved cursor binding for a shared DB found | MISSING / BLOCKING |
| Consumer Max Age | Main config is null; no approved operational max-age found | MISSING / BLOCKING |
| Poll interval | Main config default is 1.0 sec; not established as approved operating value for a selected shared DB | DEFAULT ONLY / NOT APPROVED |

### Final N2 decision
**N2 remains BLOCKED.** This review completed the evidence reconciliation and confirms the exact missing items; it does not satisfy N2's parameter-approval exit condition.

Do not:
- invent or choose DB path, cursor, max-age, or operational poll interval;
- enable `consumer.market_capture` or edit Main/default Ops config;
- repurpose per-probe Shadow DBs;
- reuse historical RunRoot/approval artifacts as new input;
- open or inspect raw SQLite;
- run BWU-17/BWU-18/BWU-19, Consumer HTTP probes, OAuth/provider/API/TR calls, or process lifecycle operations.

### Next prerequisite
Only resume the blocked N2 parameter-selection gate when an already-approved operational record explicitly identifies the shared DB path and compatible cursor/max-age/poll settings, or when the project owner supplies the missing decisions through the prescribed approval process. If no such record exists, retain the fail-closed defaults and stop before N3/live execution.

### Unchanged invariants
- Main, PR #75, PR #76, PR #77 unchanged by this evidence review.
- GitHub Actions not used.
- No local work, runtime/process, DB, credential, capture, Provider/OAuth/API/TR, Consumer HTTP, config/cursor/scheduler mutation, deployment, merge, or order operation.
- `read_only=true`; `execution_enabled=false`; `orders_authorized=false`.
- 300-second Source-Time policy unchanged; `received_at` is not Source-Time.

## N2 follow-up — canonical ownership/policy documents checked (2026-11-10 KST)

A final read-only check of the two canonical runtime/ownership documents was completed after the N2 parameter reconciliation:
- `01_Docs/SHARED_GATEWAY_RUNTIME_POLICY_v0.1.md`, blob `86eb330c209fd8727b0590f601bb8282b5c13ce9`.
- `10_Ops/architecture/GATEWAY_OPERATING_MODEL.md`, blob `1dd81fb00cffab91d2d73be2fa0c0317442bbfa0`.

These documents confirm the Gateway's shared Adapter/Consumer ownership boundary, downstream consumer separation, and controlled lifecycle requirements. They do not supply an approved shared REST Raw SQLite path, initial sequence cursor, Market Capture max-age, or operational poll interval. They therefore do not close any missing N2 parameter.

**N2 remains BLOCKED; GitHub-only source review is now exhausted for the identified canonical policy/config/plan/Issue #22 sources.** No further repository-only change can legitimately select the four values. Do not create a default path, infer a cursor from historical sequences, treat `poll_sec=1.0` as operational approval, or use per-probe Shadow DBs.

Next prerequisite is an existing approved operational record that binds all four settings to the same shared capture-writer/Consumer-reader DB. If no such record exists, the project owner must establish those values through the project's approval process before N2 can pass. Until then preserve Main config default-OFF and do not proceed to N3 or any runtime action.

No code/config/Main/PR change, local work, Actions, process lifecycle, DB access/mutation, credentials, capture, provider/OAuth/API/TR, Consumer HTTP, deployment, merge, or order action occurred.

## N2 final repository-wide approval-record search (2026-11-10 KST)

A further GitHub-only search was performed for the exact N2 configuration keys and approval wording:
- Issue search: `database_relative_path`.
- Issue search: `approved` + `Consumer` + `SQLite`.
- Repository code search: `database_relative_path`, `start_after_sequence`, and `max_age_sec poll_sec shared Raw SQLite`.

Search returned only the already-known Consumer market-snapshot 404 issue and no additional qualifying approval record or code-search result. This is a negative search result, not proof that no record exists outside the indexed repository material. The canonical config, policy, plan and Issue #22 evidence already read remain controlling.

**Decision unchanged: N2 BLOCKED.** No approved shared DB path, cursor, max-age or operational poll binding was found. No code/configuration values are selected. No runtime or live operation is authorized by this search.

This completes the current GitHub-only N2 evidence-search pass. Further work cannot advance to N3/N4 without the missing owner-approved four-value record. Preserve default-OFF, READ_ONLY, execution-disabled, order-disabled and the 300-second Source-Time policy. Do not repeat broad searches or historical captures absent genuinely new evidence.

No Main/PR state change, Actions, local work, DB/runtime/process, credential, capture, API/OAuth/TR, Consumer HTTP, deployment, merge or order operation occurred.


## N2-A / N2-B static implementation review after operator interview (2026-11-11 KST)

### Operator decisions received (Issue #22)
- Dedicated project-owned operational data folder; exact relative path to be selected from repository storage/retention conventions.
- `start_after_sequence=0`, conditional on a new empty operational DB.
- `max_age_sec=300`.
- `poll_sec=1.0`.
- These are operator decisions, not permission to create/modify a DB, enable configuration, run capture, make provider/OAuth requests, or start/restart processes.

### N2-A — path and retention review
Main `.gitignore` blob `4138accb41a4a08beeb307505ce0317af2089cda` ignores all `runtime_data/`, so runtime DBs are not intended to be committed.
Main `ops_config_v0.1.json` blob `b285cd9077bd4435a627eb8cdad07ad77c58c061` sets `runtime.data_root=runtime_data`, `runtime.ops_root=runtime_data/ops`, and 7-day retention with apply disabled.
Existing retention policy `01_Docs/RETENTION_ARCHIVE_POLICY_v0.1.md`, blob `c311c94924db55fda9332d588dedd0c8bf0889ee`, allows cleanup under `runtime_data/raw`, `runtime_data/ops`, and `runtime_data/shadow_*`; protects `runtime_data/validation`, `runtime_data/ops/pids`, `runtime_data/ops/state`, and unknown future top-level roots by default.
Therefore do NOT place a long-lived shared Consumer DB under `runtime_data/raw` or general `runtime_data/ops`, because those roots are eligible for the 7-day cleanup allowlist.
**Recommended exact relative-path candidate:** `runtime_data/market_capture/market_raw.sqlite3`. It is project-owned, inside the existing ignored runtime data root, separate from diagnostic `validation` and cleanup-eligible `raw/ops/shadow_*` roots, and the current retention policy's unknown-root default is PROTECT. This is a candidate derived from existing conventions, not yet applied to Main or created on disk. Keep the path out of Git as a DB artifact; only its config string may be tracked if later explicitly applied.
N2-A static review: COMPLETE; recommended path candidate identified. Filesystem existence and DB creation intentionally NOT checked/performed.

### N2-B — poller/capture static contract
Main poller `04_Core/src/ai_kiwoom_gateway/consumer/market_rest_bridge.py`, blob `4114662d8a9710a722aff8b6dbc66c7225c17495`:
- Requires an explicit non-negative integer `start_after_sequence`; no implicit default cursor.
- Query is `store_sequence > cursor`, ordered ascending; `start_after_sequence=0` therefore selects rows beginning at sequence 1 or the first stored sequence greater than zero.
- Poller opens SQLite with URI `mode=ro` and `PRAGMA query_only=ON`; required `raw_capture` schema is checked before polling.
- Freshness gate uses timezone-aware `received_at`, computes age against UTC now, and accepts only `0 <= age <= max_age_seconds`. This is `RECEIVED_AT_AGE_ONLY`, not provider Source-Time. The existing 300-second ceiling is unchanged.
- Poll interval must be finite and at least 0.2 seconds; 1.0 seconds is valid.
- Stale/poison rows are advanced past in the in-memory cursor; no durable restart checkpoint is implemented. Restart behavior must therefore be treated as a new explicitly configured cursor, not as a persisted offset.
Main capture tool `09_Validation/tools/capture_market_snapshot_production_readonly.py`, blob `b1f66e1f205e44cf61e81b898c67b99e44efb71e`:
- Accepts explicit `--db`, initializes the existing SQLite schema, and writes through the existing StorageWriter/StoreSequenceAllocator.
- Without `--db`, uses a run-scoped DB under `runtime_data/validation/...`; do not use that default as the shared operational path.
- A capture with explicit `--db` still defaults its manifest under the run-scoped validation directory.
Main `start_gateway.ps1`, blob `d893c63218ecd51630cbb39309f53653a7a3dbe5`, forwards configured DB/max-age/cursor/poll arguments only when Market Capture is enabled and requires the DB file already exists.
Main `restart_consumer.ps1`, blob `c5c3349273f3adc3cda5354d7a9540efa8a7f499`, does not forward Market Capture arguments. Reuse existing Draft PR #76 parity candidate; do not duplicate the fix.
N2-B static review: COMPLETE for the inspected contracts. No tests were rerun because no code changed and the prior exact-head focused evidence is retained.

### N2 implementation gate — still pending
The operator-approved values and code contracts are compatible in principle, but do not yet authorize runtime changes. Before any configuration application:
1. Confirm/accept the recommended relative path `runtime_data/market_capture/market_raw.sqlite3` as the project-owned shared DB path. The user approved the folder policy, not this exact path string.
2. Confirm that the initial DB is new/empty when cursor 0 is used; no existing DB was opened or inspected in this review.
3. Prepare the exact configuration delta on a non-Main candidate only if permitted by the project's branch/PR rules; keep `market_capture.enabled=false` until separate operation approval and N3 provenance gates are satisfied.
4. Ensure the writer and read-only Consumer use the exact same file.
5. Do not claim N2 operational PASS until the approved path and configuration are bound to the same DB and required evidence exists.

### Scope and safety
This was GitHub-only static source review. No Main/default config change, PR merge/retarget, local work, Actions, DB/filesystem access, DB creation, capture, OAuth/provider/API/TR call, Consumer HTTP, process lifecycle, deployment, credentials, or order operation occurred. READ_ONLY, execution-disabled, order-disabled, default-OFF, and the 300-second freshness policy remain unchanged.

## N2-C — exact shared Raw DB path approved (2026-11-11 KST)

### Operator decision
The operator explicitly approved this exact project-root-relative path:

`runtime_data/market_capture/market_raw.sqlite3`

Resolved local location under the documented project root:
`D:\\chatgpr\\AI-Kiwoom-Gateway\\runtime_data\\market_capture\\market_raw.sqlite3`

This is a path decision only. It does not authorize directory/database creation, database inspection or mutation, configuration/cursor changes, Market Capture enablement, capture/OAuth/provider/API/TR calls, Consumer HTTP, process lifecycle, or runtime acceptance.

### N2 status after N2-C
- N2-A retention/path static review: COMPLETE.
- N2-B poller/capture static contract review: COMPLETE.
- N2 operator parameter decisions: 4/4 COMPLETE (`start_after_sequence=0`, `max_age_sec=300`, `poll_sec=1.0`, exact DB path now approved).
- N2-C exact path decision: APPROVED.
- N2 operational PASS: NOT YET. The new/empty DB condition has not been verified; the path has not been bound in a candidate config to both the existing capture writer and Consumer reader; no DB has been created or inspected.
- Main/default Ops config remains unchanged and Market Capture remains default-OFF.
- PR #75 and PR #76 remain Draft/Open/Unmerged. No PR merge/retarget or Main update.

### Next bounded work
Proceed with GitHub-only static preparation/reconciliation of the exact config contract on the existing non-Main candidate path only if repository scope permits. Keep `enabled=false`. Do not create or inspect the operational DB, change cursor/config, or perform runtime activity. N3 Gate A–E provenance and operation-specific authorization remain separate prerequisites; BWU-17/BWU-18/BWU-19 are not authorized by this path decision.

No Actions, local work, database/filesystem access, config mutation, provider/OAuth/API/TR call, Consumer HTTP, process lifecycle, deployment, merge, or order operation was performed.

## N3 gate review after N2-C path approval (2026-11-11 KST)

### Existing approval/provenance evidence reviewed
Issue #22 records a BWU-17 one-shot approval window for 2026-11-11 10:20–10:30 KST (comment 6754549766), with exact harness/runbook pins and six read-only KOSPI/KOSDAQ requests. The same record explicitly states that day-of KRX session confirmation, local checkpoint exclusion, isolated checkout/pin/ancestry/cleanliness, offline self-test/import readiness, credential provenance/presence, and fresh RunRoot were NOT YET VERIFIED. A follow-up review (comment 6754677021) likewise records isolated preparation, offline self-test, credential provenance, checkpoint exclusion, fresh RunRoot and actual BWU-17 capture as not executed/not verified.

At this checkpoint the recorded approval window has elapsed. The historical approval window is not a current authorization and must not be used for a late invocation, rescheduled run, retry, or substitute capture. No assumption is made that any day-of gate passed.

### Gate disposition
- BWU-17: NOT EXECUTED in the reviewed records; the 2026-11-11 approval window is elapsed and its required day-of gates were not evidenced. Do not invoke under that expired window.
- BWU-18: BLOCKED / NOT RUN; no qualifying exact-RunRoot contemporaneous provenance binding was established by the reviewed records.
- BWU-19: BLOCKED / NOT RUN; it remains separately authorized and requires its own exact candidate pin, isolated DB/cursor/loopback setup, allowlisted Consumer GETs, bounded timeout/teardown and operation-specific authorization.
- N3: BLOCKED. No valid current operation-specific authorization/provenance packet is established.
- N4/N5: unchanged — BWU-19 not run; integrated same-window Gateway acceptance NOT PROVEN.

### N2-C does not waive the runtime gate
The newly approved shared DB path and the previously approved cursor/max-age/poll values are operator configuration decisions only. They do not authorize DB creation/access, config/cursor mutation, Market Capture enablement, OAuth/provider/API/TR, Consumer HTTP, process lifecycle, or runtime operation. Main remains default-OFF. PR #75/#76 remain Draft/Open/Unmerged.

No Actions, local work, DB/filesystem access, capture, OAuth/provider/API/TR, Consumer HTTP, process lifecycle, deployment, Main update, merge/retarget, or order operation was performed in this review.


## N2-D — shared Raw DB static wiring contract (2026-11-11 KST)

### Result: STATIC CONTRACT CONSISTENT / OPERATIONAL BINDING NOT APPLIED

This is a repository-only source review. No operational configuration, database, filesystem, process, or runtime was accessed or changed.

Approved values (Issue #22 N2-C and preceding parameter decisions):
- Shared project-root-relative Raw DB path: `runtime_data/market_capture/market_raw.sqlite3`.
- Consumer `start_after_sequence=0`, valid only when the target DB is independently verified to be new and empty.
- Consumer `max_age_sec=300`.
- Consumer `poll_sec=1.0`.

Static writer/reader contract:
- Existing REST writer: `09_Validation/tools/capture_market_snapshot_production_readonly.py`, Main blob `b1f66e1f205e44cf61e81b898c67b99e44efb71e`. Its existing `--db` argument selects the SQLite file opened by the existing `SQLiteStore` and `StorageWriter`; when omitted, it selects a run-scoped validation DB and therefore does not implicitly target the shared Consumer DB.
- Consumer configuration: `consumer.market_capture.database_relative_path` is repository-relative and is resolved by the existing Ops start/reconnect scripts to the absolute `--market-capture-db` argument. To bind both sides to one file, the REST writer's explicit `--db` target must resolve to exactly the same project-root file as this Consumer setting.
- Consumer parameters: the existing start path forwards `--market-capture-db`, `--market-capture-max-age-sec`, `--market-capture-start-after-sequence`, and `--market-capture-poll-sec` from `consumer.market_capture`. The PR #76 reconnect candidate forwards the same four arguments and restores Core `PYTHONPATH`; reuse this candidate without duplicating its change.
- Consumer reader remains read-only (`mode=ro` and `PRAGMA query_only=ON`). Its freshness calculation is based on timezone-aware `received_at` age, not provider Source-Time; the 300-second Source-Time fail-closed policy is not changed by this transport-age setting.
- Cursor zero is only a safe first-sequence starting point for a separately verified new/empty DB. The poller cursor is in-memory, not a durable restart checkpoint; reconnect reuses the explicitly configured cursor and can therefore replay rows. Do not claim exactly-once or durable resume semantics.

### Candidate contract — NOT APPLIED

| Contract field | Candidate value / rule | Current operational state |
|---|---|---|
| REST writer `--db` | Resolve to `runtime_data/market_capture/market_raw.sqlite3` under the project root | Not invoked / not applied |
| Consumer `database_relative_path` | `runtime_data/market_capture/market_raw.sqlite3` | Main remains empty string |
| Consumer `start_after_sequence` | `0`, only after independently proving a new empty DB | Main remains null |
| Consumer `max_age_sec` | `300` | Main remains null |
| Consumer `poll_sec` | `1.0` | Main remains 1.0 default |
| Consumer `enabled` | `false` | Main remains false / default-OFF |

No candidate config file or enabled sample was added: the existing canonical config already expresses the required fail-closed default, and a second config artifact would risk being mistaken for an applied operational profile. The approved values above are a static handoff contract only.

### N2-D disposition

- Static path/argument compatibility: **PASS** — the existing writer accepts an explicit DB target; normal Consumer start and the PR #76 reconnect candidate accept the same resolved DB path and four explicit poller arguments.
- Candidate-to-operational configuration binding: **NOT APPLIED** — no configuration mutation is permitted in this task.
- New/empty DB precondition for cursor zero: **UNVERIFIED** — no DB or filesystem access was performed.
- N2 operational PASS: **NOT GRANTED**. It requires separately permitted application of the approved configuration and independent evidence that the target is a new/empty DB, while still keeping Market Capture disabled until its separate operation authorization.
- PR #76 exact-head SafeOffline evidence remains reusable (3 focused tests passed at `a77ca97c2cbd8a9cd571c02147ac29508d5cf7f7)); no source change was made to PR #76, so its tests were not rerun.

### Safety / scope

Main Ops config remains unchanged: `consumer.market_capture.enabled=false`, empty DB path, null max-age/cursor, and `poll_sec=1.0`. No Actions, local work, DB/filesystem access, config mutation, capture, OAuth/provider/API/TR, Consumer HTTP, process lifecycle, credentials, deployment, Main update, PR merge/retarget, or order action occurred. Keep `read_only=true`, `execution_enabled=false`, `orders_authorized=false`, Market Capture default-OFF, and the existing 300-second fail-closed Source-Time policy.


## N2-E — operational same-file / empty-DB proof disposition (2026-11-11 KST)

### Result: BLOCKED BY CURRENT EXECUTION BOUNDARY — NO OPERATION PERFORMED

The next acceptance item after N2-D requires evidence that (1) the approved target file `runtime_data/market_capture/market_raw.sqlite3` is a genuinely new/empty DB before cursor 0 is used, and (2) the REST writer's explicit `--db` runtime argument and the Consumer's resolved `database_relative_path` resolve to exactly the same file.

Current GitHub evidence:
- Main Ops config blob `b285cd9077bd4435a627eb8cdad07ad77c58c061` remains fail-closed: `consumer.market_capture.enabled=false`, `database_relative_path=""`, `max_age_sec=null`, `start_after_sequence=null`, and `poll_sec=1.0`.
- N2-D static contract is documented in this plan; it proves code-path compatibility only, not a physical DB's existence/emptiness or a runtime writer/reader invocation binding.
- PR #76 remains the existing Draft/Open/Unmerged reconnect-argument parity candidate at exact head `a77ca97c2cbd8a9cd571c02147ac29508d5cf7f7`; its already-recorded focused SafeOffline evidence (3 tests passed) is reused. No code changed and tests were not repeated.
- PR #75 remains Draft/Open/Unmerged and contains only the working plan/index documentation; no PR lifecycle action was taken.

The current task boundary explicitly prohibits local work, filesystem/DB access, database creation/inspection/change, configuration activation, capture, OAuth/provider/API/TR, Consumer HTTP, process control, Actions, Main edits and PR merge/retarget. Therefore this step cannot legitimately prove the empty-DB precondition or the actual runtime same-file binding. No PowerShell or runtime action was attempted.

### N2-E disposition

- Approved path/value decisions: **COMPLETE**.
- Static writer/reader argument compatibility (N2-D): **PASS**.
- Physical target DB new/empty condition: **UNVERIFIED / BLOCKED**.
- Runtime writer `--db` and Consumer config same-file binding: **NOT EXECUTED / BLOCKED**.
- Configuration application: **NOT APPLIED**; Market Capture remains default-OFF.
- N2 operational exit condition: **NOT MET**.

### Exact remaining prerequisite

N2-E can resume only in a separately permitted operator session that explicitly allows the minimum local filesystem/DB existence-and-emptiness verification and approved configuration-binding step. That work must not enable Market Capture, perform capture, call OAuth/provider/API/TR, access Consumer HTTP, or control processes unless separately authorized. Until then keep the canonical Main config unchanged and do not promote N2 to PASS.

### Safety / repository status

No local work, filesystem/DB access, DB creation/inspection/change, config mutation or enablement, capture, OAuth/provider/API/TR, Consumer HTTP, process/service/scheduler lifecycle, Actions, Main update, PR merge/retarget, deployment, or order action occurred. Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`, Market Capture default-OFF, and the existing 300-second fail-closed policy.


## N2-E follow-up — local configuration drift diagnosis (2026-11-11 KST)

### Operator-provided local evidence

The operator supplied a read-only PowerShell transcript for:
`D:\chatgpr\AI-Kiwoom-Gateway\10_Ops\config\ops_config_v0.1.json`

Observed:
- File length: 1886 bytes.
- LastWriteTimeUtc shown by PowerShell: 2026-10-14 08:04:00.
- JSON parses successfully.
- `safety.execution_enabled=false` and `safety.orders_authorized=false`.
- The parsed local `consumer` object contains `enabled`, `bind_host`, `port`, and `runner_relative_path`, but no `market_capture` property.

### GitHub Main comparison

Main `10_Ops/config/ops_config_v0.1.json`, blob `b285cd9077bd4435a627eb8cdad07ad77c58c061`, contains `consumer.market_capture` with:
- `enabled=false`
- `database_relative_path=""`
- `max_age_sec=null`
- `start_after_sequence=null`
- `poll_sec=1.0`

**Diagnosis: CONFIRMED — the local config is an older revision than current Main.** This explains why PowerShell returned no object for `$config.consumer.market_capture`. It is not evidence of malformed JSON.

### Disposition and boundary

- Local/Main config drift diagnosis: **CONFIRMED**.
- Local config synchronization or overwrite: **NOT PERFORMED**.
- Main config: **UNCHANGED**; Market Capture remains default-OFF.
- N2-E: **BLOCKED / NOT EXECUTED**. The drift diagnosis does not prove that the approved DB exists or is empty, and does not prove actual Writer `--db` / Consumer resolved-path identity.
- The operator's earlier path string `runtime_data\market_capture\market_raw\.sqlite3` is incorrect. The approved exact relative path remains `runtime_data/market_capture/market_raw.sqlite3`.

Canonical evidence: Issue #22 comment [#6773613789](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6773613789).

### Next action

A local synchronization operation is a separate step because it modifies a tracked operational config file and must not be performed implicitly. First use a non-mutating local preflight to verify repository root, current branch, worktree status, and fetched Main config revision. Do not overwrite the local config, access/create/inspect the DB, enable Market Capture, run capture, call OAuth/provider/API/TR, access Consumer HTTP, or control processes as part of that preflight.

N2-E can advance only after a separately permitted local config synchronization and the still-separate DB/new-empty and actual same-file proof. N3 authorization/provenance, N4, N5 and N6 remain blocked/not proven as previously recorded.

No Actions, Main edit, PR merge/retarget, deployment, database operation, capture, provider request, Consumer HTTP, process lifecycle, or order action occurred.


## 2026-11-12 execution checkpoint — N2 operational preparation and N3 provenance review

### Evidence added from the canonical local execution (2026-11-12 KST)
This checkpoint supersedes earlier 2026-11-11 statements that N2 DB creation/config application were not performed. Those older statements remain historical snapshots.

**Approval A — new operational DB provisioning: PASS**
- Exact local repository HEAD at operation: 090c5c8ac04bc4c7ddb7325d1df31e26abc5338f.
- Schema file `04_Core/storage/schema_v0.1.sql` HEAD/worktree blob: 81da0de5e727e8df61a6590558b6d837754018d5.
- Target before creation and its sidecars: absent; parent reparse point checks passed.
- New exact target: `runtime_data/market_capture/market_raw.sqlite3`.
- Schema v0.1; eight required tables present.
- `raw_capture=0`; `capture_session=0`; `sequence_allocator.store_sequence.next_value=1`.
- `integrity_check=ok`; foreign-key errors=0; WAL mode.
- Size 114688 bytes; SHA-256 `61df5605222f1c2b2a524759d0e459770e72345fee9030bc54c897258638fd27`.
- Independent verification used SQLite read-only mode after initialization.
- No capture/OAuth/provider/API/TR/Consumer HTTP or process lifecycle.

**Approval B — narrow local config update: PASS**
- Original config hash `222FF9B87BF417401BD818BD925F2CB942A79B99DF592437E09D197F143BC6A6`.
- The first File.Replace attempt failed and left the original config unchanged; this is historical and superseded by the guarded retry.
- Guarded retry verified the original config, temp candidate, DB hash/size, exact approved JSON leaf delta, and then completed File.Replace with a distinct backup path.
- Backup: `10_Ops/config/ops_config_v0.1.json.pre-approvalB-20261112.bak`, SHA-256 matches the original config exactly.
- Final config SHA-256 `85A6D070437BDEF7BBEBE0650D7793A6EF92048157706D93A5712D249FB7937E`, matches the validated temp candidate.
- Only three leaf paths changed:
  - `consumer.market_capture.database_relative_path=runtime_data/market_capture/market_raw.sqlite3`
  - `consumer.market_capture.max_age_sec=300`
  - `consumer.market_capture.start_after_sequence=0`
- `poll_sec=1.0` and `enabled=false` preserved. JSON parse and `git diff --check` PASS. Existing local config remains a dirty modification (72 additions / 63 deletions); no staging/commit, all unrelated local content preserved.
- No DB writes or runtime/API actions during Approval B.

### Current N2 disposition
- N2-A/B/C/D: PASS / operator decisions and static source contract retained.
- Approval A DB creation and new/empty proof: PASS.
- Approval B local config application: PASS.
- N2-E actual operational Writer invocation + actual Consumer process binding to the same physical path: **NOT PROVEN**. The static source path resolvers and local config align, but no actual Writer invocation/Consumer runtime argument inspection has been carried out. Do not label N2 full operational acceptance PASS.
- Consumer market capture remains disabled. No process was launched/restarted by A/B.

### 2026-11-12 N3 offline provenance reconciliation
- BWU-17 approval in Issue #22 comment #6754549766 was a one-time 2026-11-11 10:20–10:30 KST window, maximum one invocation and zero retries; all required day-of gates were initially unverified. That window has expired and cannot authorize a later operation.
- Comment #6754677021 recorded isolated preparation/offline self-test, credential provenance, checkpoint exclusion, fresh RunRoot and capture not executed/not verified at that checkpoint.
- Exact isolated BWU-17 capture evidence #6788980694/#6788991499 is reusable only for that historical RunRoot/run: six persisted records and Manifest/DB audit PASS, but all six Raw records had `source_time=NULL / MISSING`. Do not infer current input or substitute `received_at`.
- Exact-run BWU-18 provenance/source-time/cursor disposition for that capture is not recorded; other RunRoot verdicts cannot be reused.
- BWU-19 remains BLOCKED / NOT RUN and requires its own exact candidate, isolated DB/cursor/loopback setup, allowlisted GETs, bounded timeout/watchdog/teardown and operation-specific approval.
- The 2026-11-12 credential re-entry only proved the values were set in one PowerShell Process scope. It does not prove source provenance for a new operation or inheritance by already-running processes.
- N3 remains BLOCKED: no fresh contemporaneous Gate A–E packet or exact operation-specific authorization for a new capture/Consumer operation exists.

### Current N0–N6 status
| Gate | Status |
|---|---|
| N0 | PASS |
| N1 | Existing PR #76 exact candidate evidence retained; Draft/Open/Unmerged |
| N2-A/B/C/D + Approval A/B | PASS |
| N2-E live Writer/Consumer same-file binding | NOT PROVEN |
| N3 | BLOCKED |
| N4 / BWU-19 | NOT RUN |
| N5 same-window integration | NOT PROVEN |
| N6 | NOT STARTED |

Minimum Integrated Gateway remains **PARTIAL / NOT COMPLETE**.

### Next bounded work
1. Reconcile N2-E without launching processes: an explicitly authorized read-only observation of existing process command lines/environment and actual process executable/source root may establish whether any current Writer/Consumer process is bound to the canonical target. Do not infer live state from config alone; do not restart/start/stop any process.
2. If no live Writer/Consumer exists or arguments do not bind the approved target, stop and request a separate exact process/operation authorization rather than starting anything.
3. Continue N3 offline evidence accounting only; a new capture requires a new contemporaneous approval packet with day-of session/checkpoint gates, exact isolated pins/RunRoot, offline readiness, credential provenance and operation-specific authorization.
4. Preserve `enabled=false`, `read_only=true`, `execution_enabled=false`, `orders_authorized=false`, localhost-only and the existing 300-second Source-Time fail-closed policy.
5. Keep PR #75/#76 Draft/Open/Unmerged, Main unchanged, and do not use Actions.

No runtime process, capture, OAuth/provider/API/TR, Consumer HTTP, Adapter lifecycle, Main edit, PR merge/retarget, Git staging/commit, or worktree cleanup was performed in this checkpoint.

## N2-E follow-up — live Consumer process identified, shared DB binding not established (2026-11-12 KST)

### Operator-provided read-only process evidence
The operator inspected existing Windows process PID 3040 using `Win32_Process`; no process lifecycle or runtime connection was performed.

- PID 1912: existing `AI.Kiwoom.OpenApi.WindowsAdapter.exe` under this repository's Adapter Release path.
- PID 3040: `python.exe`, executable `C:\Users\CJE\AppData\Local\Programs\Python\Python312\python.exe`.
- PID 3040 checks: `HasConsumerRunner=true`, `HasConsumerModule=true`, `HasWriterScript=false`, `HasDBArgument=false`, `HasConsumerDBArgument=false`, `ReferencesApprovedDB=false`.
- The Python process is therefore identified as a Consumer API-related runner, but not as a Writer process and not as a Consumer process demonstrably bound to `runtime_data/market_capture/market_raw.sqlite3`.
- Its executable is Python 3.12, not the expected Python 3.13.15 runtime.
- The local approved configuration still keeps `consumer.market_capture.enabled=false`; no process was changed to activate it.

### N2-E disposition
- Existing Adapter process presence: OBSERVED; does not prove Writer/Consumer integration.
- Consumer API process identity: OBSERVED.
- Writer process bound to the approved operational DB: NOT OBSERVED.
- Consumer argument/path binding to the approved DB: NOT OBSERVED.
- Same-physical-file Writer → Consumer runtime integration: **NOT PROVEN**.
- N2-E remains **NOT PROVEN**. N2-A/B/C/D and Approval A/B retain their prior PASS evidence; this observation does not promote overall N2 to operational acceptance.

No full command line, credentials, environment values, DB content, or private payload was recorded. No process was started/stopped/restarted; no HTTP, OAuth, REST, or DB connection was made. Keep Market Capture disabled and do not take a lifecycle or runtime action without a separate exact authorization.

## N2-E source-code diagnosis refinement — missing DB args under opt-in OFF (2026-11-12 KST)

A read-only default-branch source review refines the PID 3040 process observation; it does not promote N2-E.

- `Ops.Common.ps1` blob `5ad636116b62fe42c047bb65ee9d0fdb541f2560`: `Get-OpsConfig` reads the repository's `10_Ops/config/ops_config_v0.1.json`; `Get-PythonExecutable` uses `(Get-Command python).Source`, with no Python version pin.
- `start_gateway.ps1` blob `d893c63218ecd51630cbb39309f53653a7a3dbe5`: Market Capture CLI args are forwarded only if `consumer.market_capture.enabled=true`. The operator-approved local value intentionally remains `false`, so no `--market-capture-db` argument is expected through this path. Absence of the argument alone is not proof of a config-load defect.
- Main `restart_consumer.ps1` blob `c5c3349273f3adc3cda5354d7a9540efa8a7f499` does not forward those optional args or set Core PYTHONPATH. PR #76 contains the parity correction, remains Draft/Open/Unmerged, and is not applied to Main.
- `run_consumer_api.py` blob `1f21c3fdd3b7a06c6107735dc4db6ef73c79d9fd` creates no REST poller when `--market-capture-db` is absent.

Refined findings:
- PID 3040's Python 3.12 path is consistent with the helper's PATH-based resolution, but launch-time PATH and launcher identity are not established.
- With `enabled=false`, the optional Consumer REST poller is intentionally inactive.
- Actual launcher, config provenance, and Python environment at PID launch still require Approval C's read-only local inspection.
- No Writer is identified; Writer → shared DB → Consumer poller integration is not running/proven. N2-E remains **NOT PROVEN**.

No local inspection, process lifecycle, DB access, HTTP/OAuth/REST/capture, config mutation, or Actions occurred. The opt-in switch stays OFF.

## Approval C — accepted, local execution blocked by offline PC connector (2026-11-12 KST)

- Operator explicitly approved the exact read-only diagnostic package in Issue #22 comment #6810776082.
- Remote Desktop Commander device inventory identified `DESKTOP-OP59I5G` as **Offline**, last seen approximately 688 hours ago.
- Therefore Approval C is **APPROVED / NOT EXECUTED** in this session. No alternate route was used to access or control the PC.
- No PID/parent/launcher/config/Python runtime evidence beyond the previously supplied transcripts was obtained in this step.
- No process lifecycle, file/config/environment mutation, DB access, HTTP/Consumer endpoint, OAuth, REST, provider/API/TR, or capture occurred.
- Keep `consumer.market_capture.enabled=false`; N2-E remains **NOT PROVEN**.
- Resume only the same read-only Approval C scope when the PC connector is online or when the operator supplies its sanitized PowerShell output. Do not infer approval for process restart, Python switching, config enablement, DB/HTTP/API operations, or capture.

Canonical record: [Issue #22 comment #6810982463](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6810982463).

## Approval C — local read-only process/config diagnosis (2026-11-12 KST, partial)

Operator transcript is recorded in [Issue #22 comment #6811072900](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6811072900).

### Confirmed
- PID 3040 executable: Python 3.12.10 at `C:\Users\CJE\AppData\Local\Programs\Python\Python312\python.exe`.
- Process start: 2026-11-12 08:40:57.4316 KST.
- Script: repository-local `09_Validation/tools/run_consumer_api.py`; file exists.
- PID record matches 3040.
- Matching `ops_20261112.log` entry records `consumer started pid=3040`, classified as `start_gateway`. Parent PID 13004 could not be resolved to process metadata; parent-derived launcher remains UNKNOWN.
- Scheduled-task and service searches returned no matching definitions.
- Current config LastWriteTimeUtc 2026-11-12 00:08:15.5934032Z (09:08:15.5934 KST), approximately 27m18s after PID start. Current values: Market Capture enabled=false; approved DB relative path; max-age 300; cursor 0; poll 1.0; execution_enabled=false; orders_authorized=false.
- Python candidate list: current PATH `python` resolves to Python 3.12.10; Python 3.13.15 also exists at the standard LocalAppData Python313 path. Ops helper source uses `Get-Command python` with no version pin.

### Important limitations
- The interactive PowerShell expression that assigned `$LauncherFile` failed because `if` was parsed as a command. The variable remained null. Consequently launcher-source booleans were evaluated against a missing source string, and the hash command failed on the null path. Those launcher booleans are INVALID/INDETERMINATE, not negative findings.
- The transcript reports `RunnerAcceptsMarketCaptureDB=False`, but no local runner hash was produced. Verify local runner source/hash with a corrected narrow read-only check before relying on it.
- The target process stability check completed without a STOP result; PID/executable/command/start-time remained stable.
- No process lifecycle, config/environment/file change, DB access, HTTP/Consumer endpoint, OAuth, REST, provider/API/TR request, or capture occurred.

### Disposition
- Approval C: **APPROVED / PARTIALLY EXECUTED**.
- Current config post-dates PID 3040's launch; the existing PID cannot be presumed to have loaded later config. Market Capture stays disabled.
- N2-E same-file Writer/Consumer poller integration: **NOT PROVEN**.
- Next work remains a corrected read-only inspection of exact local launcher/runner paths and hashes only. No process restart, Python switch, configuration change, capture, or runtime request is authorized.

## Approval C follow-up — local source drift warning and hash proof pending (2026-11-12 KST)

Operator's second local source inspection is recorded in [Issue #22 comment #6811130694](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6811130694).

- Local checks confirm Ops.Common reads the Ops config and resolves Python through PATH.
- The local string checks report no Market Capture gate/DB-argument token in `start_gateway.ps1` and no `--market-capture-db` token in `run_consumer_api.py`.
- Local config values remain the approved path, max-age 300, cursor 0, poll 1.0, with `enabled=false`.
- This strongly suggests local source drift relative to reviewed default-branch files, but exact local file identity is not proven because the attempted SHA-256 output failed with a PowerShell parser error.

### Hash comparison correction
GitHub Contents `sha` values previously recorded for source files are Git blob SHA-1 values, not SHA-256. To compare exact source identity, use a read-only local `git hash-object --path=<repo-relative-path> -- <repo-relative-path>` result (after Git filters) against the known remote blob SHA:
- Ops.Common: `5ad636116b62fe42c047bb65ee9d0fdb541f2560`
- start_gateway: `d893c63218ecd51630cbb39309f53653a7a3dbe5`
- run_consumer_api: `1f21c3fdd3b7a06c6107735dc4db6ef73c79d9fd`

The local Ops config is intentionally a private uncommitted operational config with approved values; do not overwrite or compare it to Main config blob `b285cd9077bd4435a627eb8cdad07ad77c58c061`.

No local files, worktree, PATH, Python installation, process, config, or DB were changed. Do not stage/commit or perform lifecycle/runtime actions. Approval C remains read-only; N2-E remains **NOT PROVEN**.

## Approval C — exact source identity and divergent local history (2026-11-12 KST)

Canonical operator evidence: [Issue #22 comment #6811130694](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6811130694) (local file hashes) and the follow-up exact comparison recorded in Issue #22.

### Exact source identity
At local HEAD `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`, operator verified:
- `Ops.Common.ps1` local working blob equals local HEAD and Main blob `5ad636116b62fe42c047bb65ee9d0fdb541f2560`.
- `start_gateway.ps1` local working blob `213f174687450f9505d9b8dfd52972762445fc16` equals local HEAD; current Main blob is `d893c63218ecd51630cbb39309f53653a7a3dbe5`.
- `run_consumer_api.py` local working blob `f1b35ee269d83d95a2d3e1d829c216e6ac716f52` equals local HEAD; current Main blob is `1f21c3fdd3b7a06c6107735dc4db6ef73c79d9fd`.
- `git status --short` was empty for each source path. The differing files are committed local-HEAD content, not worktree modifications.

### History relationship
GitHub compare `090c5c8...` (base) to `main` (head) returned:
- status `diverged`
- Main HEAD `eb45cc59485a76607a383d8f36345c63a0f6871b`
- merge base `9e54f43635755af4313607a24f01db46265c1901`
- main-only commits 19; local-only commits 157.

This is not a simple fast-forward or uncommitted drift situation. Local source files are clean relative to a divergent local history. The current Main source contains Market Capture gate/argument/poller support absent from the local commit's versions of `start_gateway.ps1` and `run_consumer_api.py`.

### Disposition
Do not merge, rebase, fast-forward, reset, checkout, cherry-pick, overwrite files, or clean branches yet. First read the exact local branch name, upstream, and local remote refs. Preserve all local uncommitted config changes and the Approval B backup. N2-E remains NOT PROVEN; Market Capture remains disabled. No local/Git mutation or runtime action was performed.

## 2026-11-12 — local checkout identity and worktree preservation checkpoint

Canonical evidence: [Issue #22 comment #6811395201](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6811395201).

### Local checkout and remote refs
- Current local branch: `tooling/safe-offline-local-validation-20261014`; HEAD `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`.
- Configured upstream: `origin/tooling/safe-offline-local-validation-20261014`.
- User's local `branch -vv` showed behind 2 against its cached remote-tracking ref. Live GitHub branch SHA is `453490fe5c55e5acf16e6f3be1520d0a0ae0f304`; remote compare shows 3 commits ahead and 0 behind. Cached remote-tracking ref is stale relative to live GitHub. No fetch/ref update was performed.
- Local `main` = `1a0bf835b62666ef189fe60dc90795ca4d437d23`; local `origin/main` = `eb45cc59485a76607a383d8f36345c63a0f6871b`. Live compare confirms local main is 32 commits behind.
- Prior compare local tooling HEAD → current GitHub Main remains divergent (19 Main-only, 157 local-only, merge base `9e54f43635755af4313607a24f01db46265c1901`).

### Preservation requirements
- Tracked modifications reported: `10_Ops/SAFE_OFFLINE_LOCAL_VALIDATION.md`, `10_Ops/config/ops_config_v0.1.json`.
- Numerous untracked evidence/build/run/diagnostic/backup paths reported under `05_Adapters`, `09_Validation`, `10_Ops`, repository root and preserved verification directories.
- Multiple linked worktrees are registered (branch list `+` markers). Preserve all local branches, refs, worktrees, files, directories, backups, and local config.
- No `reset`, `clean`, `stash`, branch checkout/switch, worktree prune/remove, fetch/ref refresh, merge/rebase/cherry-pick, overwrite, Main write, or PR lifecycle action as an incidental synchronization operation.

### Next bounded investigation
Inspect the exact three commits on the live upstream tooling branch relative to local HEAD, and compare only the relevant source files against current Main. Then formulate a non-destructive isolated candidate; do not modify local refs/files or operational runtime during this review.

N2-E remains **NOT PROVEN**; Market Capture stays OFF. No runtime/process lifecycle or DB/HTTP/OAuth/REST/capture activity occurred.

## Main-only Market Capture implementation provenance (2026-11-12 KST)

Canonical source review and history evidence: [Issue #22 comment #6811426365](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6811426365); timestamp correction: [comment #6811435427](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6811440190).

- Commit `0925c64d4edab206b783d97ae1f3b9a40344bf97` (2026-10-20 01:56:19 KST) introduced the Consumer read-only SQLite Raw capture bridge, optional CLI arguments, and market-ingest diagnostics.
- Commit `a4ec8aa26018800acd0450ebe774b6f369e882dc` (2026-10-20 22:17:42 KST) introduced disabled-by-default `consumer.market_capture` configuration and conditional launcher validation/argument forwarding in `start_gateway.ps1`.
- These two Main-only commits are absent from local tooling HEAD `090c5c8...`, explaining why its local `run_consumer_api.py` and `start_gateway.ps1` lack Market Capture support.
- The three newer commits on the live remote tooling branch are about SafeOffline documentation/tests/validation and futures cursor test work; they do not modify the two Market Capture source files.
- This is a committed historical branch difference; no local worktree edit or file corruption was found.
- Do not merge divergent histories or overwrite the local worktree. If source restoration is required, prepare a narrow isolated candidate and preserve all dirty/untracked artifacts.
- Market Capture remains OFF. No process restart, Writer invocation, DB operation, HTTP/OAuth/REST/capture is authorized by this source diagnosis. N2-E stays **NOT PROVEN**.


## 2026-11-12 independent review — Main/Tooling reconciliation and Source-Time gate

This section records the read-only review performed after the operator supplied the independent technical assessment. It supplements the historical local-branch checkpoint above; it does not change Main or authorize runtime activity.

### 1. Branch and commit classification

Reviewed refs:
- Main: `eb45cc59485a76607a383d8f36345c63a0f6871b`.
- Local Tooling checkout reported by the operator: `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`.
- Live remote Tooling branch: `453490fe5c55e5acf16e6f3be1520d0a0ae0f304`.
- Merge base between local Tooling HEAD and Main: `9e54f43635755af4313607a24f01db46265c1901`.
- Main has 19 commits not in the local Tooling HEAD; the local Tooling line has 157 commits not in Main. The histories are divergent, not a fast-forward relationship.

Main's 19-commit delta is broader than the two Market Capture wiring commits:
- Stock realtime Adapter/Consumer ingestion and its SafeOffline prerequisites/tests (including `4fa7be5ba623c63dbc80773ba953090573d82a6d`).
- Consumer read-only SQLite Raw poller/ingestor (`0925c64d4edab206b783d97ae1f3b9a40344bf97`), capture-session finalization (`96cc9978d3d50314bd5d1ed257790026145e2bdd`), and disabled-by-default launcher/config wiring (`a4ec8aa26018800acd0450ebe774b6f369e882dc`).
- Diagnostic subscriber correction and documentation/governance commits.

The three commits on the live remote Tooling branch were reviewed individually:
- `9bd311596e4d800324d5bd8af09fac1bd394f98c`: historical handoff documentation.
- `a96bf9c0c239566dc2bf6486bd41fc35dc2cc66b`: SafeOffline documentation wording.
- `453490fe5c55e5acf16e6f3be1520d0a0ae0f304`: futures cursor query correction, related tests, and SafeOffline test/documentation updates.

The relevant Tooling improvements are already present in Main. Exact blob comparisons found Main and live Tooling identical for:
- `openapi_futures_bridge.py`
- `test_openapi_futures_bridge.py`
- `test_ops_foundation.py`
- `validate_local.ps1`

Main's `test_start_gateway_stock_symbols.py` contains the three additional Market Capture default-OFF/launcher contract tests absent from Tooling. Its SafeOffline report differs only in historical evidence wording. Therefore no cherry-pick of the three remote Tooling commits is required for the reviewed SafeOffline/futures fixes. Do not merge the divergent histories or copy old-tree artifacts into the candidate wholesale.

### 2. Reconnect parity remains a separate candidate

PR #76 remains Draft/Open/Unmerged:
- Base: `8f06d39a14a193ab9265caaa127bddc88b7a1715`.
- Tested head: `a77ca97c2cbd8a9cd571c02147ac29508d5cf7f7`.
- Scope: `restart_consumer.ps1` plus focused reconnect contract tests.

Main is now at `eb45cc5...`; the commit after PR #76's base is the governance documentation update. This reduces source-overlap concern but does not replace testing the patch on the exact new candidate. Reuse PR #76's narrow patch only in the isolated candidate, then run its relevant offline validation. Never invoke the reconnect script as part of this review; it contains a Consumer stop/start lifecycle.

### 3. Material source-level acceptance gap — do not use receive time as Source-Time

The current Main implementation does not establish the frozen Source-Time freshness contract:
- `market_rest_bridge.py` Poller freshness calculation uses `received_at` only and reports `freshness_basis=RECEIVED_AT_AGE_ONLY`.
- `capture/raw_builder.py` stores REST Raw rows with `source_time_raw=None`, `source_time=None`, and `source_time_quality=MISSING`.
- `ka90005` normalizer derives a timestamp by combining request `date` with row `cntr_tm`; Issue #82 classifies this endpoint/field as HOLD because authoritative row-date binding and event/aggregate semantics remain unproven.
- `ka20001` normalizer retains `source_time=None` / `MISSING`; Issue #82 classifies `tm_n` as unsupported for the current 300-second Source-Time gate.
- `ka10051` normalizer retains `source_time=None` / `MISSING`; Issue #82 classifies it as unsupported because the approved response contract has no provider timestamp/date field.

Issue #82 Steps 16–19 conclude that no endpoint currently meets the evidence threshold for Source-Time extraction. The synthetic 46-test result is only a fail-closed contract test; it does not authorize extraction or establish a live source timestamp. The 300-second ceiling is unchanged, and `received_at` remains transport receive-time only.

Consequently:
- Keep Market Capture OFF.
- Do not extract/derive Source-Time, substitute `received_at`, alter the 300-second threshold, or describe a receive-time-only Poller result as Source-Time freshness.
- Offline plumbing tests may prove parsing, storage, read-only access and diagnostics, but cannot pass the frozen fresh-input gate.
- A new authoritative field-level contract or a separately reviewed/approved freshness policy is required before a live freshness acceptance can pass. Until then, minimum integrated Gateway remains PARTIAL / NOT PROVEN.

### 4. Operational evidence boundary

The operator's Approval A/B evidence applies to the existing canonical local checkout only:
- Approved DB: `D:\\chatgpr\\AI-Kiwoom-Gateway\\runtime_data\\market_capture\\market_raw.sqlite3`, provisioned empty.
- Approved local config values: path `runtime_data/market_capture/market_raw.sqlite3`, max-age 300, cursor 0, poll 1.0, with `enabled=false`.
- The DB and private config are local operational artifacts; neither is to be committed or copied into a new worktree by assumption.
- PID 3040 is an existing Consumer process, launched before the approved config edit; no Writer binding or active Market Capture Poller is proven. PID 1912 Adapter is not to be disturbed.

A new Main-based worktree resolves repository-relative paths against its own root. It therefore cannot be assumed to share the old checkout's DB merely because the relative path string is the same. Do not copy, recreate, or attach the approved DB to the new worktree without a separate exact approval. Do not change processes, Consumer HTTP state, credentials, or the `enabled=false` setting.

### 5. Safe next implementation boundary

The read-only classification is complete. The viable engineering route remains a new isolated worktree based on the exact Main commit `eb45cc59485a76607a383d8f36345c63a0f6871b`; preserve the existing Tooling checkout, local changes, untracked evidence, branches and linked worktrees. The already-merged SafeOffline/futures fixes need no cherry-pick. Apply PR #76 reconnect parity only as a separate reviewed candidate patch and validate it locally against the exact new worktree HEAD.

The Windows PC connector was unavailable during this session, so no local worktree, file, branch, test or process operation was executed. No GitHub Actions, Main update, PR merge/retarget/close, capture, OAuth/provider/API/TR call, DB access, Consumer HTTP probe or process lifecycle action was performed.
