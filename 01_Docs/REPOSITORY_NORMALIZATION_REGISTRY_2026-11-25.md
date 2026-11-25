# AI-Kiwoom-Gateway — Repository Normalization Registry

> **Revision:** 2026-11-25 KST
> **Canonical Main SHA observed:** `b3a6c804a97ddad97cca786639d26e6b0d99eb5a`
> **Purpose:** Compact navigation/evidence index for accepted implementation, active candidates, historical evidence, and safe cleanup.
> **Status:** Canonical Main registry. This is an evidence index, not operational approval.

## 1. Evidence precedence

1. Current Main HEAD and source files define accepted implementation.
2. Dated operator evidence defines only the runtime observation window it records.
3. Merged PRs and tests apply only to their exact accepted commits/SHAs.
4. Open PRs are candidates, not accepted work.
5. Closed/unmerged PRs, historical branches and old handoffs remain evidence unless separately approved for archival.

Never infer completion from a PR title, test count, branch age, or READY health check alone. Record exact SHA, changed paths, test scope, runtime scope, and acceptance level.

## 2. Main baseline and recently accepted work

Current Main HEAD: `b3a6c804a97ddad97cca786639d26e6b0d99eb5a`.

| Work | Main evidence | State | Boundary |
|---|---|---|---|
| Consumer reconnect canonical Python path | PR #100 merged; Main commit `7438b34c90f51e8ee2af95db1ecdc2e0c5f0495b` | ACCEPTED_ON_MAIN | Does not prove live reconnect or current in-memory import origin |
| Windows Credential Manager provider | PR #94 merged; commit `9465d38833eca4dc2e334df061ccb11398078073` | ACCEPTED_ON_MAIN | Mocked/offline evidence only; do not read credentials or call OAuth |
| Offline provider selector | PR #105 merged; commit `dd1fc80ad954aa4f714ed838b67bc55efddba113` | ACCEPTED_ON_MAIN | Offline selector coverage only |
| Capture provider selection | PR #107 merged; commit `3a566e520476af3b70ff4d01d07a11fc3bcd845a` | ACCEPTED_ON_MAIN | No production capture implied |
| REST Shadow explicit provider wiring | PR #108 merged; commit `33c4e97ed1d8965cea9fda10d3932d91c166a30b` | ACCEPTED_ON_MAIN | No credential/OAuth/runtime execution implied |
| Exact Provider Source-Time before delivery | PR #110 merged; Main HEAD at acceptance `5d70fc8b9261b3a05bdfa68b66a04a2381320a3a` | ACCEPTED_ON_MAIN | Exact Provider Source-Time within 300s; received_at remains separate; no request-date + cntr_tm inference |
| Current-Main repository registry | PR #114 merged; commit `7f6cb2ac5581e6332a95d6cc2e7029e488d86a3a`; refreshed by PR #117 merged as `b3a6c804a97ddad97cca786639d26e6b0d99eb5a` | ACCEPTED_ON_MAIN | Navigation and evidence status only |

Completed implementation tracks must not be reimplemented as pending candidates.

## 3. Current active candidates

| PR | Candidate | State / disposition |
|---|---|---|
| #111 | Writer/Consumer SQLite physical identity handshake | OPEN/DRAFT. Exact candidate HEAD `ba22b8138a1fc92cb71f06069b5cc4726498955b`; 60 focused offline tests reported PASS on Windows/Python 3.13.15. Operational DB identity NOT PROVEN. |
| #112 | Stock realtime opt-in for 005930/000660 | OPEN/DRAFT. Exact HEAD `61ae795fafc1e5e9a0819edfafa70fdf28e51cd7`. Applying requires Adapter restart; do not apply without a separately authorized maintenance window. |
| #89 | Optional Consumer Bridge opt-out | OPEN/DRAFT; unique feature absent from Main. User need not established. |
| #91 | Writer no-Raw-payload-readback evidence contract | OPEN/DRAFT; distinct from #111. Main Writer still reads payload_raw. |
| #76 | Consumer reconnect Market Capture tuple parity | OPEN/DRAFT; functional difference remains. Do not run lifecycle scripts. |
| #78 | RawCapture/Collector request market metadata | OPEN/DRAFT; distinct request/storage metadata gap. |
| #80 | Component timestamp schema contract | OPEN/DRAFT; separate from #78 and runtime freshness logic. Historical exact-head validation reported 40 focused tests PASS; not current-Main acceptance. |
| #101 | 2026-11-19 Ops Foundation READY observation | OPEN/DRAFT; dated operator evidence, not current runtime status. |
| #67/#68 | BWU-17 capture and BWU-18 bounded Source-Time/cursor evidence | Preserve as dated, bounded historical evidence. |
| #116 | Read-only Consumer Bridge diagnostic | OPEN/DRAFT, offline current-head validation PASS. Exact tested HEAD `b38a7a674718d1cc2e8ff6c4f5a23ebb863132cd`; Main advanced to `b3a6c804...` by one disjoint documentation commit. Compare: 1 ahead / 1 behind, two non-overlapping validation paths. Not merged: Issue #113 contains an explicit no-Main-edit/no-merge constraint; keep Draft until that constraint is separately revised. |
| #104 | Older Registry candidate | CLOSED / NOT MERGED as superseded by #114. Original branch and five-commit history preserved. |
| #115 | Older diagnostic candidate | CLOSED / NOT MERGED as superseded by #116. Original branch and eight-commit history preserved. |

## 4. Issue status

| Issue | State | Current decision |
|---|---|---|
| #87 | OPEN | Detailed evidence ledger; append delta-only records |
| #113 | OPEN | Consumer quality diagnostics. Its original scope explicitly says no Main edits or PR merges; retain until candidate acceptance and independent runtime evidence gaps are addressed |
| #22 | OPEN | Market capture / KOSPI-KOSDAQ delivery; N2-E through N5 separately gated |
| #82 | OPEN | Source-Time semantic evidence remains BLOCKED_EXTERNAL / NOT_PROVEN |
| #86 | OPEN | Historical handoff; preserve dated evidence |
| #79 | OPEN | Schema/runtime timestamp contract; review against #80 and Main #110 before closure |
| #23 | OPEN | Historical probe continuation responsibility; do not close without exact scope completion |
| #11 | OPEN | Governance incident record; preserve as audit evidence |

No Issue is closed by this registry refresh. Completion requires evidence for that Issue's own acceptance boundary.

## 5. Historical PR dispositions — preserve refs and commits

Already CLOSED / NOT MERGED:
- #77 — standalone Bridge opt-out precursor, consolidated into #89.
- #88 — canonical DB path precursor; core identity/path portion superseded by #111, Bridge opt-out remains #89.
- #90 — physical identity precursor; superseded by #111; obsolete DERIVED_DATE Source-Time logic must not be reused.
- #92 — standalone identity test precursor; current tests in #111.
- #93 — earlier identity handshake; superseded by #111.
- #96 — ACK guard test purpose covered by Main #107.
- #97 — fixture-only correction for #93, historical.
- #98 — fail-closed Source-Time correction superseded by Main #110.
- #99 — provider/wiring track superseded by Main #107/#108; unique historical checkpoint docs remain.
- #109 — dated current-status snapshot overlaps Registry; unique date-specific facts remain historical.
- #104 — prior Registry candidate closed after #114 merged the current-Main registry; branch and five-commit history retained.
- #115 — prior diagnostic candidate closed as superseded by #116; original branch and eight-commit history retained.

These are closure states only. Do not delete their branches, commits, comments, evidence, worktrees, or artifacts.

Merged PRs:
- #100, #94, #105, #107, #108, #110, #114, #117.
Use Main source as accepted state; retain PR discussions as proof/history.

## 6. Consumer diagnostic candidate — PR #116

- Branch: `feat/readonly-bridge-diagnostic-current-main`
- Exact tested HEAD: `b38a7a674718d1cc2e8ff6c4f5a23ebb863132cd`
- PR base SHA at creation: `7f6cb2ac5581e6332a95d6cc2e7029e488d86a3a`
- Current Main: `b3a6c804a97ddad97cca786639d26e6b0d99eb5a`
- Compare: 1 ahead / 1 behind (one disjoint documentation-only Main commit); changed paths:
  - `09_Validation/README_READONLY_BRIDGE_DIAGNOSTIC.md`
  - `09_Validation/tools/diagnose_stock_bridge_readonly.py`

Safety/code properties:
- redacts process IDs, executable paths and command lines in saved output;
- allow-lists health, stock-status and quality response fields;
- distinguishes checked-out source identity from Main/running-process identity;
- labels source-to-receive latency diagnostic-only, not authoritative Provider Source-Time or freshness acceptance;
- requires `latest_sequence` from the documented Adapter `/stocks/realtime/status` contract;
- default mode is offline; live flag is separate, bounded localhost GET only, and NOT run.

Current-head validation supplied in isolated Windows worktree:
- exact HEAD `b38a7a674718d1cc2e8ff6c4f5a23ebb863132cd`;
- `python -m py_compile .\\09_Validation\\tools\\diagnose_stock_bridge_readonly.py`: PASS;
- `python .\\09_Validation\\tools\\diagnose_stock_bridge_readonly.py`: `offline_synthetic_check.status=PASS`, 4 fixtures, production_data_used=false;
- all four fixtures have normalization_status OK and raw_fid_values_emitted=false;
- `git status --short` empty (clean worktree);
- all four still report quality PARTIAL / gate action DEGRADED / source verification PENDING_DIRECT_RUNTIME;
- live_read_only status NOT_RUN.
This validates current candidate syntax and offline diagnostic behavior only. It does not establish a running Consumer Bridge, private Bridge counters, or authoritative Provider Source-Time.

Review disposition:
- No inline review threads or review submissions were present at the latest review check.
- PR remains Draft/Open/Unmerged. No Main merge is authorized under the current Issue #113 scope.
- PR #115 remains closed/superseded; its branch and eight commits are preserved.

## 7. Historical documentation and overlap

- #72 and #73 overlap on normalization review text; #72 also carries unique V11 handoff and REST↔HTS reconciliation documents. Preserve both histories.
- #69/#70 are date-specific V9/V10 handoffs; retain chronology.
- #71 contains Source-Time continuation, REST↔HTS reconciliation, and V11 handoff evidence; retain.
- #74 contains unique Adapter/Consumer identity observations and official OpenAPI+ night-session response; retain as historical.
- #75 and #83 are dated plan/handoff sources; this registry and Issue #87 are current navigation/evidence surfaces. Do not repeat old action plans without new evidence.
- #101 remains the unique 2026-11-19 READY operator observation; do not copy it into new handoffs.

## 8. Current integration gate

| Gate | State |
|---|---|
| N0 architecture/scope lock | PASS |
| N1 start/reconnect parity | Main code exists; live process/reconnect acceptance NOT PROVEN |
| N2-C/N2-D | Historical isolated/static evidence PASS only within exact prior scope |
| N2-E Writer/Consumer same physical operational DB | NOT PROVEN / BLOCKED_APPROVAL |
| N3 Gate A–E | PARTIAL; Gate B EVIDENCE_UNAVAILABLE / NOT PROVEN; C–E not accepted |
| N4 bounded Consumer delivery acceptance | NOT PROVEN |
| N5 same-window Adapter/Writer/Consumer integrated acceptance | NOT PROVEN |
| N6 final completion evidence | PARTIAL |

Overall: **PARTIAL — Gateway integration not complete**.

## 9. Protected boundaries

- No GitHub Actions.
- No direct Main edits or implicit promotion. PR merges require exact-head review, current-base comparison, and explicit authorization; never auto-merge or retarget stale branches.
- No Gateway process stop/start/restart/relogin.
- No credential reads or secret exposure.
- No REST/OAuth/provider/TR calls or production captures.
- No SQLite/operational DB/WAL/SHM access.
- Market Capture and Poller remain OFF.
- No orders or live execution.
- No local cleanup, reset, clean, stash, worktree prune/remove, or deletion.
- Preserve historical branches, commits, PRs, comments, logs, backups, and artifacts unless a separate exact preservation audit and operation-specific approval authorize archival.

## 10. Next minimal work order

1. Keep PR #116 Draft and unmerged while Issue #113's no-Main-merge instruction remains in force. Do not retarget or force-push its branch.
2. If separately authorized later, update the candidate against current Main and rerun exact-head py_compile plus four offline fixtures; do not use live mode by default.
3. Reconcile PR #111 with Main #110 exact Source-Time gate and record only remaining candidate changes; do not touch operational DB.
4. Keep #112 unapplied until a separately authorized Adapter maintenance window exists.
5. Review #76/#78/#80/#89/#91 individually by changed paths and exact SHA; no title-only closures.
6. Keep Issue #87 as detailed evidence ledger; update this registry only on material state/SHA changes.
7. N2-E/N3/N4/N5/N6 remain blocked/not proven until independent evidence and authorization conditions are satisfied.

**Final rule:** accepted Main code, candidate offline tests, runtime observations, and integrated acceptance are distinct proof levels. Never collapse them into a single “complete” label.
