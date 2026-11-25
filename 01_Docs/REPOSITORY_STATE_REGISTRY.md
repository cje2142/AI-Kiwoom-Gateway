# Repository State Registry — AI-Kiwoom-Gateway

> **Purpose:** One authoritative navigation and status index to prevent stale handoffs, stacked PRs, and historical notes from being mistaken for current completion.
>
> **Registry revision:** 2026-11-23  
> **Repository:** `cje2142/AI-Kiwoom-Gateway`  
> **Canonical Main baseline observed:** `a3e13ce97a88cf08fd91dba1431cf16d6ef0bbea`  
> **Status semantics:** This file is a sanitized evidence index. It does not make unverified runtime, production, or acceptance claims.

## 1. How to decide what is current

Use this precedence order. Never infer completion from a branch or PR merely being open, recently updated, mergeable, or having passing unit tests.

1. **Main source of truth:** current `main` HEAD and tracked source files.
2. **Current operational state:** latest dated operator-provided status evidence, with timestamp and scope.
3. **Accepted implementation:** changes actually present on Main, plus tests/evidence for that exact Main SHA.
4. **Candidate implementation:** an open PR, identified by exact base SHA, head SHA, changed-file list, and test evidence tied to that exact head.
5. **Historical record:** older handoffs, comments, closed/merged PRs, preserved worktrees, logs, and backups. Historical records explain how the project arrived here; they do not override newer evidence.

When records disagree, report **CONFLICT / NEEDS RECONCILIATION**. Do not silently choose the most optimistic result.

## 2. Required state vocabulary

Use exactly one primary state for each work item:

| State | Meaning |
|---|---|
| `NOT_STARTED` | No implementation/evidence started |
| `IN_PROGRESS` | A bounded task is actively being worked |
| `IMPLEMENTED_UNVERIFIED` | Candidate code exists, required validation is missing |
| `VALIDATED_CANDIDATE` | Exact candidate SHA passed the stated offline/static tests; not integrated |
| `READY_FOR_REVIEW` | Scope and evidence are complete for review; still not merged |
| `ACCEPTED_ON_MAIN` | Implementation is on Main and acceptance evidence matches that Main SHA |
| `RUNTIME_VERIFIED` | Exact current runtime was observed and evidence recorded |
| `BLOCKED_EXTERNAL` | Needs external provider/vendor evidence or capability |
| `BLOCKED_APPROVAL` | Needs explicit operator authorization |
| `NOT_PROVEN` | Evidence is absent or insufficient; not a failure claim |
| `SUPERSEDED` | Replaced by a newer candidate/decision; retained for history |
| `CLOSED_NO_CHANGE` | Deliberately ended without implementation; retain rationale |

**Important:** PR status (Open/Closed/Merged/Draft) is metadata, not a completion state.

## 3. Current canonical snapshot

### 3.1 Main baseline

- Observed Main HEAD: `a3e13ce97a88cf08fd91dba1431cf16d6ef0bbea`
- Main changes are outside this registry task's scope.
- Main is the only accepted code baseline unless a later verified Main SHA is explicitly recorded.
- Do not use a worktree's local HEAD, editable-install target, or PR head as the canonical baseline.

### 3.2 Operational foundation

**Primary state: `RUNTIME_VERIFIED` (bounded basic Ops Foundation only).**

Operator evidence recorded 2026-11-19:
- Ops Foundation: `overall=READY`, no reason codes.
- Adapter: RUNNING, OpenAPI Connected, PRODUCTION, realtime registered.
- Consumer: RUNNING, Health READY; five direct health checks returned READY.
- Read-only true; execution disabled; order authorization false.
- REST mode is on-demand read-only; credentials absent; retention apply disabled.

Evidence boundary:
- This proves the basic Adapter/Consumer service foundation at the observation time.
- It does **not** prove REST capture, Writer persistence, same-physical-DB Consumer attachment, authoritative Source-Time, KOSPI/KOSDAQ snapshot delivery, or N2-E/N3/N4/N5 acceptance.
- Preserve the observed READY runtime; no restart is implied.

Reference: [PR #101 operational handoff](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/101).

### 3.3 Current work registry

| Workstream | Primary state | Current candidate / evidence | What is actually proven | Remaining blocker |
|---|---|---|---|---|
| Basic Adapter + Consumer foundation | `RUNTIME_VERIFIED` | 2026-11-19 operator checkpoint, PR #101 | Bounded health/runtime readiness | No claim of market capture or end-to-end data acceptance |
| Consumer reconnect Python path | `VALIDATED_CANDIDATE` | PR #100, head `e33524271986c7da86c78a4ee33bc266e0f65aa8` | Exact-head PowerShell AST, 3 focused tests, diff check, clean isolated worktree | Not on Main; active-process import origin not proven; no reconnect performed |
| Windows Credential Manager provider | `VALIDATED_CANDIDATE` | PR #94, head last reported `eb54661c6153b18ed3459312e12ca4ad0d609266` | Mocked/offline tests only | Native credential retrieval and OAuth not verified |
| Provider selector | `VALIDATED_CANDIDATE` | PR #103, head `861dc6fd6dc8be9436e26ad3ff62a0ed020ac0d5` | Selector + mocked/offline provider construction tests | Does not by itself prove operational runtime composition |
| Runtime Provider wiring | `VALIDATED_CANDIDATE` (offline only) | Branch `feat/runtime-secret-provider-wiring-20261122`; checkpoint head `1f60374731176c5f9d1d9865f2efffddd1f97baa` | Reported 5 focused tests + 1 fake-transport issuer/token-manager contract test | Actual credential read, PowerShell runtime argument behavior, OAuth/REST, DB writes, and production capture not verified; do not execute prohibited runner |
| REST market capture | `NOT_PROVEN` | Existing on-demand capture path | Historical bounded capture/persistence evidence exists | Current credentials, OAuth/REST, fresh capture, and delivery not established |
| Source-Time for `ka90005`, `ka20001`, `ka10051` | `BLOCKED_EXTERNAL` | Issue #82 Step 19 + PR #98 fail-closed candidate | Current evidence does not establish capture-level authoritative EXACT Provider Source-Time | Need official Kiwoom field-level semantic contract/support answer |
| N2-E Writer–Consumer same DB + delivery | `NOT_PROVEN` / Source-Time gate blocked | PR #98/#99 candidate stack and Issue #22 | Prior isolated physical-DB identity test was limited PASS; Source-Time absent caused ingestion 0 | Authoritative Source-Time and separately authorized operational acceptance |
| Repository normalization / PR inventory | `IN_PROGRESS` | This registry task | Large stacked open-PR and historical-handoff problem confirmed | Needs continued branch/PR reconciliation before any closure/cleanup |

## 4. PR register — do not equate Open with Active

The following entries were observed in the recent open-PR list. The list is a navigation aid, not a claim that every branch has been independently revalidated in this registry pass.

### 4.1 Current operational / service candidates

| PR | Purpose | Base | Head | Registry disposition |
|---|---|---|---|---|
| #101 | Basic Ops READY handoff documentation | `main` | `docs/ops-normalization-handoff-20261119` | Keep as current bounded operational evidence |
| #100 | Consumer reconnect canonical PYTHONPATH restoration | `main` | `fix/consumer-reconnect-pythonpath-20261118` | Validated candidate; separate from runtime READY |
| #103 | Offline secret-provider selection | PR #94 branch | `feature/pr94-offline-provider-selection-20261122` | Selector candidate only |
| #94 | Windows Credential Manager provider | `main` | `feature/n2e-windows-credential-provider-20261116` | Provider implementation candidate only |

### 4.2 N2-E stacked candidate chain

These are dependent candidates. Do not inspect or test one as if it were a self-contained Main patch. Confirm each base/head relationship before any later review.

| PR | Purpose | Base branch |
|---|---|---|
| #99 | Explicit provider integration candidate | PR #98 branch |
| #98 | Fail-closed Source-Time candidate correction | PR #97 branch |
| #97 | Writer manifest test fixture correction | PR #93 branch |
| #96 | Production capture acknowledgement guard | PR #95 branch |
| #95 | Capture entrypoint provider selection | PR #94 branch |
| #93 | Writer–Consumer SQLite identity handshake | PR #92 branch |
| #92 | Physical DB identity test | PR #91 branch |
| #91 | Avoid Raw payload readback in bounded capture | PR #90 branch |
| #90 | N2-E identity / Source-Time candidate | PR #89 branch |
| #89 | Consumer canonical DB path / bridge isolation | Main |
| #88 | Canonical repository-relative Raw DB path | Main |

**Disposition:** retain all branches and PRs. Do not merge, retarget, close, delete, or rebase any part of this chain as part of documentation normalization. PR #90's request-date + `HHmmss` inference conflicts with the later fail-closed Source-Time decision; PR #98/#99 are the corrective candidate line, not evidence of accepted operation.

### 4.3 Historical Issue #22 / diagnostics sequence

PR #52–#68, #71–#80, and earlier PRs contain a mix of implementation, tests, approval packets, and handoffs. Their old test results remain scoped to their exact SHAs and do not prove current runtime status. Use Issue #22's latest dated checkpoint and this registry for current status; do not rerun passed historical test bundles absent changed source or a specific failed gate.

## 5. Canonical evidence links

- Main: https://github.com/cje2142/AI-Kiwoom-Gateway/tree/main
- Repository operations guide: https://github.com/cje2142/AI-Kiwoom-Gateway/blob/main/PROJECT_OPERATING_GUIDE.md
- Consumer market snapshot / N2-E evidence: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22
- Endpoint Source-Time contract review: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/82
- Basic Ops Foundation READY: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/101
- Consumer reconnect path correction: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/100
- Credential Manager provider: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/94
- Offline provider selector: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/103
- N2-E Source-Time correction: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/98
- N2-E credential/provider integration: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/99

## 6. Rules for all future work updates

Every update to an existing PR or issue must use this small status block:

```text
WORK ITEM:
PRIMARY STATE:
BASE SHA:
HEAD SHA:
CHANGED PATHS:
IMPLEMENTATION: NOT STARTED / PARTIAL / COMPLETE
VALIDATION: NOT RUN / PASS / FAIL / PARTIAL
VALIDATION SCOPE:
RUNTIME: NOT RUN / OBSERVED / VERIFIED
ACCEPTANCE: NOT PROVEN / BLOCKED / ACCEPTED
EVIDENCE LINK:
NEXT SINGLE ACTION:
SUPERSEDES:
```

Rules:
- Bind every test result to the exact commit SHA tested. If the PR head moves, the prior result is historical until the new head is revalidated.
- Separate implementation, offline tests, runtime observation, and integrated acceptance.
- Each work item has one primary state; do not write "complete" without naming the acceptance level.
- A comment is evidence only when it includes exact SHA, command/scope, result, and limitations.
- Do not create another dated handoff document unless the canonical registry cannot represent a genuine new decision or evidence item.
- Add a concise delta to the registry instead of copying the entire project history into new notes.
- Historical handoffs are immutable context; do not rewrite them to appear current.

## 7. Repository normalization plan

### Stage A — completed in this candidate
- Establish a single registry and fixed state vocabulary.
- Separate Main, runtime, candidate PR, and historical evidence.
- Record current known PR dependency chain and evidence limitations.

### Stage B — read-only reconciliation
- Independently enumerate all open PRs and branches.
- Record exact base/head SHAs and changed paths for each.
- Identify duplicate documentation-only candidates and superseded work.
- Mark uncertainty explicitly when the connector cannot fetch source metadata.

### Stage C — archival proposal only
- Propose which old handoff PRs can be closed as superseded, without deleting branches or files.
- Propose a dependency-aware PR consolidation order.
- No closure, merge, retarget, branch deletion, file movement, or Main change without separate explicit authorization.

## 8. Protected boundaries

- No GitHub Actions.
- No Main modifications or PR merges/retargets under current project governance.
- No deployment, live Gateway process lifecycle, OAuth/REST/provider request, actual credential read, production capture, DB access/write, Poller/Market Capture activation, or trading/order action.
- Do not delete branches, PRs, worktrees, logs, backups, evidence, databases, WAL/SHM files, or historical handoffs.
- Do not change the 300-second Source-Time policy or substitute receive time.
- Do not present old test results as current validation.
- Do not create a broad central governance framework or unnecessary new test infrastructure.

## 9. Update protocol

At the start of every future repository review:
1. Read this registry first.
2. Fetch current Main HEAD and relevant PR metadata.
3. Compare fetched refs against the exact SHAs in this file.
4. Inspect only changed/new evidence since the recorded checkpoint.
5. Update this registry on its dedicated branch/PR, not Main.
6. Report only the delta and any state transition; do not restate historical work.

**Final principle:** one registry, exact SHAs, one state per work item, evidence-scoped PASS, preserved history, no implicit promotion.


## 10. Basic Gateway normalization reconciliation — 2026-11-23

### Current Main and candidate relationships
- Main remains `a3e13ce97a88cf08fd91dba1431cf16d6ef0bbea` at the latest read in this pass.
- PR #100 remains the only current-Main Consumer reconnect Python-path candidate in this basic normalization scope. Exact candidate head: `e33524271986c7da86c78a4ee33bc266e0f65aa8`. Its two-file change was reviewed and the existing exact-head offline evidence is linked in [PR #100 review checkpoint](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/100#issuecomment-7082209396).
- PR #76 and PR #77 are based on obsolete Main `8f06d39a14a193ab9265caaa127bddc88b7a1715`; do not present them as current-Main candidates without a fresh rebase/review. PR #76 overlaps PR #100 on `restart_consumer.ps1` and also forwards opt-in Market Capture arguments. Do not apply both or stack them automatically.
- PR #75 is a historical plan/index based on obsolete Main `8f06d39...`; preserve it as historical context. Do not use it as current execution authority.
- PR #101 is the current operational handoff record of bounded READY state; no restart is required to retain that evidence.

### Minimal basic-normalization decision
- Basic Ops Foundation remains `RUNTIME_VERIFIED` only within its 2026-11-19 observation scope.
- PR #100 remains `VALIDATED_CANDIDATE`; its offline checks are not a live reconnect or active-process import-origin proof.
- No additional source/config change is justified by the evidence reviewed in this pass.
- Do not include REST capture, N2-E, DB delivery, Source-Time, Market Capture/Poller enablement, futures history, strategies, or dashboards in the basic-normalization scope.
- Do not restart Adapter/Consumer, run operational scripts, call OAuth/REST, access DBs, execute Actions, merge, retarget, delete, or clean up.

### Review stop condition
For the basic Gateway foundation, stop source changes unless a new specific defect is evidenced. A future reconnect runtime test requires separate explicit operation authorization and a fresh read-only status/rollback checkpoint. The registry's exact-SHA and evidence-scope rules remain controlling.

## 11. Canonical registry refresh — 2026-11-25 KST

### 11.1 Current source-of-truth snapshot
- GitHub Main HEAD: \`5d70fc8b9261b3a05bdfa68b66a04a2381320a3a\`.
- Main includes PR #110 exact Provider Source-Time enforcement: exact Provider Source-Time only; the 300-second threshold is unchanged; \`received_at\` remains an independent delivery-recency bound; do not synthesize \`ka90005\` Source-Time from request date plus \`cntr_tm\`.
- PR #110 is CLOSED / MERGED. Its implementation is accepted on Main. Do not rerun unchanged exact-head tests absent a regression.
- This registry candidate remains documentation-only. Its original base \`a3e13ce...\` is historical; do not represent the old base as current Main.
- Current evidence ledger: [Issue #87](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/87), especially comments 7156917596, 7157062803, and 7157255487.

### 11.2 Latest bounded verification evidence (2026-11-25)

| Work item | Exact scope / evidence | Primary state | Limitation |
|---|---|---|---|
| Main isolated baseline | Main \`5d70fc8...\`; Python 3.12.10; five selected Consumer source files py_compile PASS; available \`test_openapi_stock_bridge.py\` 12/12 PASS; clean detached worktree. Issue #87 comment 7156648680. | \`VALIDATED_CANDIDATE\` (limited baseline evidence) | Two requested test paths were absent. Not a full Consumer suite or runtime validation. |
| PR #111 N2-E offline implementation | Exact HEAD \`ba22b8138a1fc92cb71f06069b5cc4726498955b\`; Python 3.12.10; py_compile PASS; five focused test files 27/27 PASS; diff-check PASS; clean detached worktree. Issue #87 comment 7156739955. | \`VALIDATED_CANDIDATE\` | Separate earlier Python 3.13.15 run was 60/60; do not sum runs. Does not prove active operational DB identity. |
| PR #111 synthetic DB identity | Temporary synthetic databases: same-file MATCH, different-file mismatch, manifest round-trip PASS. | \`VALIDATED_CANDIDATE\` | No operational DB opened/read; no Writer or Provider run. |
| Bridge diagnostic fixtures | Branch \`feat/readonly-bridge-diagnostic-20261125\`, HEAD \`870559ff759a576c38dce93e34456cb83a99ce7e\`; four synthetic 0B/0D fixtures normalize; 0D depth 10/10. | \`VALIDATED_CANDIDATE\` | Synthetic only; quality remains PARTIAL due PENDING_DIRECT_RUNTIME cap. |
| Bounded 0D Adapter → Consumer sample | Issue #22 corrected sequence samples for 005930/000660; sampled event alignment and ~307ms receipt delay reported. | \`RUNTIME_VERIFIED\` (bounded sample only) | Not continuous/full-session acceptance or VERIFIED source quality. |
| Source-Time / P0 sample | OPT10080 900 rows with continuation token 2 and no follow-up; OPT10081 latest daily date 20261125; 60-second A+B sample 2,045 events, zero observed gaps/overflow polls/HTTP errors. | \`NOT_PROVEN\` for full-session/P0 acceptance | Buffer had prior drops; HHMMSS-only fields do not establish authoritative provider date or full-session completeness. |

Do not repeat the unchanged 12-test Main baseline, PR #111 27-test run, synthetic identity fixtures, four bridge fixtures, or the same bounded 0D sample. Reopen only for a changed exact SHA, a specific reproducible defect, or a newly authorized gate.

### 11.3 Current PR disposition snapshot
| PR | Current role | State / evidence disposition |
|---|---|---|
| #110 | Exact Provider Source-Time fix | CLOSED / MERGED; accepted in Main \`5d70fc8...\`. |
| #111 | N2-E Writer/Consumer physical SQLite identity handshake | OPEN / DRAFT / UNMERGED; exact-head offline validation complete (27-pass run plus separate 60-pass run); live operational identity NOT PROVEN / BLOCKED. |
| #112 | Opt-in stock realtime config for 005930/000660 | OPEN / DRAFT / UNMERGED; one-file configuration proposal only; do not apply or restart Adapter. |
| #104 | Canonical repository state registry | OPEN / DRAFT / UNMERGED; this candidate registry document. Original base is stale and requires current-base review before adoption. |
| #109 | 2026-11-23 current repository/Gateway snapshot | OPEN / DRAFT / UNMERGED; actual file content overlaps this Registry on current status, gate summary, PR inventory and preservation rules. Treat as superseded documentation candidate only after useful details are reconciled; preserve its branch and PR history. |
| #101 | 2026-11-19 basic Ops runtime checkpoint | OPEN / DRAFT / UNMERGED; unique historical operator evidence source. Preserve and cite; do not replace with later summaries. |

### 11.4 Documentation deduplication decision — exact file review
The exact changed paths and full added patches of PR #109, #104, and #101 were compared and recorded in Issue #87 comment 7157255487.

- #101 \`OPS_HANDOFF_BASIC_NORMALIZATION_2026-11-19.md\`: unique dated operational evidence (Adapter/Consumer observation, PID details, 5/5 health checks, transient DEGRADED limitation). **Historical evidence complete** for the observation date and scope. Keep the source record.
- #104 \`REPOSITORY_STATE_REGISTRY.md\`: unique registry mechanics (evidence precedence, state vocabulary, exact-SHA update protocol, candidate-vs-runtime-vs-acceptance separation). Keep as the single canonical registry candidate.
- #109 \`CURRENT_REPOSITORY_AND_GATEWAY_STATUS_2026-11-23.md\`: its current-status, N0–N6, open-PR, and preservation sections materially duplicate #104. Its valid delta is reconciled into this Registry; do not create another current-state handoff.
- This is a documentation-overlap decision, not authorization to close PRs, delete branches, or erase historical records. #109 remains Open/Draft pending separate authorized archival disposition.

### 11.5 Current integrated Gateway gate status
| Gate | State | Current disposition |
|---|---|---|
| N0 architecture/scope lock | PASS | Preserve existing contracts and safety boundaries. |
| N1 Consumer start/reconnect parity | \`VALIDATED_CANDIDATE\` / operational parity not proven | Reuse exact-head offline evidence; active-process import origin/reconnect not proven. |
| N2-C / N2-D | Historical isolated/static PASS | Reuse existing evidence; delta-only checks. |
| N2-E Writer/Consumer same physical operational DB | \`BLOCKED_APPROVAL\` / \`NOT_PROVEN\` | PR #111 offline code/tests pass; no approved operational DB path, run window, cursor/max-age tuple, Writer authorization, Consumer attachment authorization, or live physical identity evidence. |
| N3 Gate A–E | PARTIAL / NOT COMPLETE | Gate A historical bounded PASS with timing limitation; Gate B EVIDENCE_UNAVAILABLE / NOT PROVEN; C–E not accepted. Do not repeat broad Gate B searches. |
| N4 bounded Consumer delivery acceptance | NOT PROVEN | Existing bounded samples are not formal acceptance. |
| N5 same-window Adapter + Writer + Consumer integration | NOT PROVEN | Requires upstream gates and separate operation-specific approvals. |
| N6 final evidence/handoff | PARTIAL | Final closeout only after required gates accepted. |

Overall integrated Gateway normalization remains **PARTIAL — NOT COMPLETE**.

### 11.6 Non-negotiable operational preconditions
PR #111's current configuration is deliberately inactive: \`READ_ONLY\`, \`execution_enabled=false\`, \`orders_authorized=false\`, localhost binds, REST \`ON_DEMAND_READ_ONLY\`, Consumer Market Capture OFF, empty DB path, null max-age/cursor, retention Apply disabled.

No Production Writer invocation is authorized by the existence of PR #111 or its tests. The Writer requires explicit Production acknowledgement, credential/OAuth flow, six Production read-only Provider requests, and capture DB/Manifest writes. Consumer activation requires separate approval for lifecycle/config and operational DB attachment. Do not execute either without fresh, explicit, operation-specific authorization with exact target, run window, path, bounds and allowed side effects.

Preserve all existing process/worktree/dirty-file/DB/WAL/SHM/log/backup artifacts. No reset/clean/stash/delete, Main edit, merge/retarget, GitHub Actions, runtime lifecycle, REST/OAuth/provider request, Production capture, DB access/write, Poller/Market Capture activation, or real order operation is authorized by this documentation update.

### 11.7 Single-registry update rule
- Issue #87 is the detailed evidence ledger and operational handoff; this file is the compact repository navigation/status registry.
- Add only dated deltas and exact source links. Do not duplicate full Issue #87 history or create more standalone date-stamped status documents.
- Treat PR #101 as a historical source, PR #109 as an overlapping dated snapshot candidate, and this file as the canonical registry candidate.
- Do not label repository normalization complete until PR review/adoption is authorized and all N0–N6 acceptance requirements are satisfied.



## 12. Repository reconciliation delta — 2026-11-25 (continued)

### 12.1 Verified repository snapshot
- Main baseline used for this reconciliation: `5d70fc8b9261b3a05bdfa68b66a04a2381320a3a`.
- Open PR search returned 73 candidates and closed PR search returned 30 at the time of review. This is an inventory count, not proof that every diff/comment has been line-by-line audited.
- Detailed dispositions and source citations are kept in Issue #87 comments 7160167237 and 7160274414. This section records only the registry delta.

### 12.2 N2-E candidate retirement
| PR | State | Disposition |
|---|---|---|
| #88 | CLOSED / NOT MERGED | Core canonical DB path resolver/Writer-Consumer path wiring superseded by #111. |
| #90 | CLOSED / NOT MERGED | Physical SQLite identity precursor superseded by #111; its old DERIVED_DATE Source-Time inference is obsolete. |
| #92 | CLOSED / NOT MERGED | Standalone physical identity tests superseded by #111 current tests. |
| #93 | CLOSED / NOT MERGED | Earlier identity handshake implementation superseded by #111; preserve failed-test/fix history. |
| #97 | CLOSED / NOT MERGED | Fixture-only correction for #93 is historical; #111 has current test fixture and exact-head validation. |
| #98 | CLOSED / NOT MERGED | Source-Time fail-closed correction is present on Main via merged #110. |
| #96 | CLOSED / NOT MERGED | Production ACK guard test purpose covered by Main #107. |
| #99 | CLOSED / NOT MERGED | Provider selector/Writer/Shadow wiring superseded by Main #107/#108; retain unique 11/17–11/18 checkpoint history. |

No branch or historical commit was deleted. These PR closures do not assert operational N2-E acceptance.

### 12.3 Bridge opt-out consolidation
- #77 is CLOSED / NOT MERGED because its `--disable-openapi-bridges` implementation and opt-in/poller-independence tests are subsumed by the consolidated #89 candidate.
- #89 remains OPEN / DRAFT. Main and #111 still do not implement Bridge opt-out; #89 remains the single candidate. Its current operational need is unconfirmed and no runtime change/restart is authorized.
- #89 still needs a current-head review/validation before acceptance; its closure of #77 does not mean the feature is on Main.

### 12.3.1 Current-Main candidate pin clarification
- PR #112: OPEN / DRAFT / UNMERGED, base Main `5d70fc8b9261b3a05bdfa68b66a04a2381320a3a`, head `61ae795fafc1e5e9a0819edfafa70fdf28e51cd7`; one-file stock realtime configuration proposal for 005930 / 000660. The Ops launcher forwards configured stock symbols only on Adapter launch. Applying it would require an Adapter lifecycle change; keep the current running session untouched.
- PR #111: OPEN / DRAFT / UNMERGED, base Main `5d70fc8b9261b3a05bdfa68b66a04a2381320a3a`, head `ba22b8138a1fc92cb71f06069b5cc4726498955b`; offline exact-head validation is historical evidence, while production Writer/Consumer physical identity remains NOT PROVEN.

### 12.3.2 Current operational evidence references
- PR #101 exact source branch `docs/ops-normalization-handoff-20261119`, head `7e8805aa79cfa904ec76594981461046d9b0b3ac`, one changed document `01_Docs/OPS_HANDOFF_BASIC_NORMALIZATION_2026-11-19.md`. Retain as the unique historical Operator READY checkpoint (Adapter/Consumer state and five health checks at the recorded observation). It does not prove live current READY, REST persistence, or N2-E delivery.
- PR #109 dated 2026-11-23 snapshot documents operational configuration: READ_ONLY, auto start false, manual interactive login, execution/orders false, localhost endpoints, Consumer Market Capture disabled/empty DB path, REST ON_DEMAND_READ_ONLY, retention apply disabled. These safety facts are now represented in the latest Registry precondition/safety sections; the original dated source remains preserved as historical evidence.
- PR #109 also records that GitHub inspection cannot establish current local PID/ports/processes/credentials/DB identity; Registry state terms and operational evidence precedence cover this boundary. No current live process check was performed.

### 12.4 Remaining legacy Issue #22 candidates — retain pending contract comparison
| PR | State | What is distinct / why not closed |
|---|---|---|
| #76 | OPEN / DRAFT | Consumer controlled-reconnect implementation/test. Main reconnect does not currently forward optional Market Capture DB/max-age/cursor/poll tuple; reconcile argument parity before deciding. |
| #78 | OPEN / DRAFT | RawCapture/Collector market metadata contract. Current RawCaptureBuilder still stores `source_time_raw=None`, `source_time=None`, quality MISSING; not proven fully superseded. |
| #80 | OPEN / DRAFT | Market snapshot component timestamp schema contract; top-level snapshot_time alone does not establish the full component timestamp metadata contract. |
| #101 | OPEN / DRAFT | Unique 2026-11-19 operator-supplied Ops Foundation READY observation; preserve historical evidence. |
| #104 | OPEN / DRAFT | Canonical Registry candidate. Updated below; remains based on old Main and is not Main-adopted. |
| #109 | OPEN / DRAFT | Dated 2026-11-23 snapshot overlaps Registry; do not close until all unique operational/config facts are reconciled into #104. |
| #111 | OPEN / DRAFT | Current-Main N2-E candidate; offline validation exists, live operational identity remains NOT PROVEN / BLOCKED. |
| #112 | OPEN / DRAFT | Stock realtime opt-in config; do not activate or restart Adapter. |

### 12.5 Historical documentation records
- #72 and #73 both contain `REPOSITORY_NORMALIZATION_REVIEW_2026-11-05.md`; #73 is the expanded single-file version that records the exact preserved BWU-19 checklist commit/blob pin.
- #72 additionally contains unique V11 handoff and REST↔HTS value reconciliation records. Preserve these unique files; #72 is not wholly duplicate.
- #74 contains unique 2026-11-05 Adapter/Consumer identity observations and official OpenAPI+ night-session support response. Preserve as historical evidence, not current runtime truth.
- #75 and #83 are dated planning/handoff records; preserve as history and use this Registry/Issue #87 for current state. Do not repeat old handoff tasks without source delta.
- #101 is a unique runtime evidence source; keep and cite it rather than duplicating its contents in new handoffs.

### 12.6 Gate B policy and current work-state corrections
- Gate B evidence search is optional and non-blocking: one bounded check against already-preserved authoritative evidence only. If unavailable, record `EVIDENCE_UNAVAILABLE / NOT PROVEN` and stop. Do not infer that backup/VSS did not occur.
- This does not authorize Production Writer/OAuth/provider requests, Market Capture activation, operational DB access/attachment, N2-E live identity acceptance, N4 delivery or N5 integrated acceptance.
- Main #110 exact Source-Time policy remains authoritative: EXACT Provider Source-Time only, 300-second threshold unchanged, `received_at` is a separate delivery-recency bound, and no request date + `cntr_tm` synthesis.
- #91 remains OPEN as a distinct Writer evidence-contract candidate: current Main Writer still reads `payload_raw`; #111's DB identity feature does not implement no-readback. Decide separately whether the Manifest should assert persistence ACK only or also Provider return-code verification.
- #89 remains parked until a concrete operational Bridge-isolation use case is documented.

### 12.7 Registry maintenance and audit boundary
- Issue #87 is the detailed evidence ledger; this Registry remains the compact navigation/status index.
- Do not create further broad handoff documents. Add only exact-SHA deltas and links here.
- Older Issue #22 PRs remain partially audited. Continue by changed paths, exact Main code and exact PR patches; do not close based on age/title alone.
- No Actions, tests, runtime/process operations, credentials/OAuth/REST, Production Writer, operational DB access, Main edit, PR merge/retarget, branch deletion or local cleanup occurred in this reconciliation.
