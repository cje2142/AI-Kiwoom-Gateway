# AI-Kiwoom-Gateway — Repository Normalization Registry

> **Revision:** 2026-11-25 KST
> **Canonical Main SHA observed:** `7f6cb2ac5581e6332a95d6cc2e7029e488d86a3a`
> **Purpose:** A compact, current-Main-based index of accepted implementation, candidate work, historical evidence, and safe cleanup decisions.
> **Status:** Canonical Main registry. It is a navigation/evidence index, not operational approval.

## 1. Evidence precedence

1. Current Main HEAD and source files define accepted implementation.
2. Dated operator evidence defines only the runtime observation window it records.
3. Merged PRs and tests apply only to the exact accepted commits/SHAs.
4. Open PRs are candidates, not accepted work.
5. Closed/unmerged PRs, historical branches and old handoffs remain evidence unless explicitly archived under a separate decision.

Never infer completion from a PR title, test count, branch age, or READY health check alone. Use exact SHA, changed paths, test scope, runtime scope, and acceptance level.

## 2. Main baseline and recently accepted work

Main HEAD at this review: `7f6cb2ac5581e6332a95d6cc2e7029e488d86a3a`.

| Work | Main evidence | State | Boundary |
|---|---|---|---|
| Consumer reconnect canonical Python path | PR #100 merged; Main commit `7438b34c90f51e8ee2af95db1ecdc2e0c5f0495b` | ACCEPTED_ON_MAIN | Does not prove a live reconnect or current in-memory import origin |
| Windows Credential Manager provider | PR #94 merged; commit `9465d38833eca4dc2e334df061ccb11398078073` | ACCEPTED_ON_MAIN | Mocked/offline evidence only; do not read credentials or call OAuth |
| Offline provider selector | PR #105 merged; commit `dd1fc80ad954aa4f714ed838b67bc55efddba113` | ACCEPTED_ON_MAIN | Offline selector coverage; no provider execution implied |
| Capture provider selection | PR #107 merged; commit `3a566e520476af3b70ff4d01d07a11fc3bcd845a` | ACCEPTED_ON_MAIN | No production capture implied |
| REST Shadow explicit provider wiring | PR #108 merged; commit `33c4e97ed1d8965cea9fda10d3932d91c166a30b` | ACCEPTED_ON_MAIN | No credential/OAuth/runtime execution implied |
| Exact Provider Source-Time before delivery | PR #110 merged; Main HEAD `5d70fc8b9261b3a05bdfa68b66a04a2381320a3a` | ACCEPTED_ON_MAIN | EXACT Provider Source-Time within 300s; received_at remains separate; no request-date + cntr_tm inference |

These completed implementation tracks must not be reimplemented or treated as pending candidates.

## 3. Current active candidates

| PR | Candidate | State / disposition |
|---|---|---|
| #111 | Writer/Consumer SQLite physical identity handshake | OPEN/DRAFT. Exact candidate HEAD `ba22b8138a1fc92cb71f06069b5cc4726498955b`; 60 focused offline tests reported PASS on Windows/Python 3.13.15. Operational DB identity is NOT PROVEN. |
| #112 | Stock realtime opt-in for 005930/000660 | OPEN/DRAFT. Exact HEAD `61ae795fafc1e5e9a0819edfafa70fdf28e51cd7`. Applying requires Adapter restart; do not apply or restart as part of this registry work. |
| #89 | Optional Consumer Bridge opt-out | OPEN/DRAFT; unique feature absent from Main. User need is not established. |
| #91 | Writer no-Raw-payload-readback evidence contract | OPEN/DRAFT; distinct from #111. Main Writer still reads payload_raw. |
| #76 | Consumer reconnect Market Capture tuple parity | OPEN/DRAFT; functional difference remains. Do not run lifecycle scripts. |
| #78 | RawCapture/Collector request market metadata | OPEN/DRAFT; distinct request/storage metadata gap, not solved by Source-Time policy. |
| #80 | Component timestamp schema contract | OPEN/DRAFT; separate from #78 and runtime freshness logic. Historical exact-head validation reported 40 focused tests PASS; not current-Main acceptance. |
| #101 | 2026-11-19 Ops Foundation READY observation | OPEN/DRAFT; unique dated operator evidence, not current runtime status. |
| #67/#68 | BWU-17 capture and BWU-18 bounded Source-Time/cursor evidence | Keep as dated, bounded historical evidence. Do not rerun expired capture or infer current freshness. |
| #116 | Read-only Consumer Bridge diagnostic | OPEN/DRAFT on current Main `7f6cb2ac5581e6332a95d6cc2e7029e488d86a3a`; exact candidate HEAD `b38a7a674718d1cc2e8ff6c4f5a23ebb863132cd`. Prior PASS belongs to predecessor HEAD `870559ff...`; this current HEAD still needs py_compile + synthetic revalidation. |
| #104 | Older Registry candidate | CLOSED / NOT MERGED as superseded by merged #114. Original branch and five-commit history preserved; no branch or commit deleted. |

## 4. Issue status

| Issue | State | Current decision |
|---|---|---|
| #87 | OPEN | Continuing detailed evidence ledger; append delta-only records |
| #113 | OPEN | Consumer quality diagnostics; keep until diagnostic candidate/review and evidence gaps are closed |
| #22 | OPEN | Market capture / KOSPI-KOSDAQ delivery; N2-E through N5 remain independently gated |
| #82 | OPEN | Source-Time semantic evidence remains BLOCKED_EXTERNAL / NOT_PROVEN |
| #86 | OPEN | Historical handoff; preserve dated evidence, do not use as current state |
| #79 | OPEN | Schema/runtime timestamp contract tracking; review against #80 and Main #110 before any closure |
| #23 | OPEN | Historical probe continuation responsibility; do not close without exact scope completion |
| #11 | OPEN | Governance incident record; preserve as audit evidence, no Gateway code change |

No Issue is closed by this normalization pass. Completion requires evidence for that Issue's own acceptance boundary.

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
- #104 — prior Registry candidate closed after #114 merged the current-Main registry; its branch and five-commit history remain preserved.
- #115 — diagnostic PR closed as superseded by current-Main-based #116; original branch and eight-commit history remain preserved.
- #114 — current-Main Registry PR merged by squash as commit `7f6cb2ac5581e6332a95d6cc2e7029e488d86a3a`.

These are closure states only. Do not delete their branches, commits, comments, evidence, worktrees, or artifacts.

Merged PRs that supersede older candidates:
- #100, #94, #105, #107, #108, #110.
Use Main source as accepted state; retain merged PR discussions as proof/history.

## 6. Consumer diagnostics candidate

Current candidate PR: #116
Branch: `feat/readonly-bridge-diagnostic-current-main`
Exact HEAD: `b38a7a674718d1cc2e8ff6c4f5a23ebb863132cd`
Parent/current Main: `7f6cb2ac5581e6332a95d6cc2e7029e488d86a3a`
Compare: 1 commit ahead, 0 behind; changed paths:
- `09_Validation/README_READONLY_BRIDGE_DIAGNOSTIC.md`
- `09_Validation/tools/diagnose_stock_bridge_readonly.py`

The candidate includes privacy/output-scope corrections:
- redacts PIDs, executable paths and command lines in the saved report;
- allow-lists health, stock-status and quality response fields;
- marks checked-out-source identity separately from Main/running-process source identity;
- labels source-to-receive latency as diagnostic-only, not Provider Source-Time or freshness acceptance;
- requires `latest_sequence` from the documented Adapter `/stocks/realtime/status` contract.

Validation boundary:
- Predecessor HEAD `870559ff759a576c38dce93e34456cb83a99ce7e` has historical Windows/Python 3.12.10 py_compile PASS and four synthetic fixtures PASS, recorded in Issue #113 comment 7155769195.
- The privacy/output changes were added after that run. Current candidate HEAD `b38a7a674718d1cc2e8ff6c4f5a23ebb863132cd` has NOT been rerun through py_compile or the four synthetic fixtures. Do not attribute predecessor PASS to this HEAD.
- The historical bounded live GET observation at 2026-11-25 16:17:09 KST is a separate operator observation; it is not validation of current candidate code.
- Private Bridge counters remain UNAVAILABLE through the current Consumer GET API.

PR #115 is CLOSED / NOT MERGED as superseded by #116. Its original branch and eight-commit history are preserved. No branch or commit was deleted.

Next: operator runs py_compile and the four synthetic checks at the exact #116 HEAD in the isolated worktree. Do not execute the optional live mode without separate explicit approval.
## 7. Historical documentation and overlap

- #72 and #73 overlap on normalization review text; #72 also carries unique V11 handoff and REST↔HTS reconciliation documents. Preserve both histories; #72 is not wholly duplicate.
- #69/#70 are date-specific V9/V10 handoffs; retain chronology.
- #71 contains Source-Time continuation, REST↔HTS reconciliation, and V11 handoff evidence; retain.
- #74 contains unique Adapter/Consumer identity observations and official OpenAPI+ night-session response; retain as historical, not current runtime state.
- #75 and #83 are dated plan/handoff sources; this registry and Issue #87 are current navigation/evidence surfaces. Do not repeat their old action plans without new evidence.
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
- No direct Main edits or implicit promotion. PR merges require exact-head review, current-base comparison and explicit operator authorization; never auto-merge or retarget a stale branch.
- No Gateway process stop/start/restart/relogin.
- No credential reads or secret exposure.
- No REST/OAuth/provider/TR calls or production captures.
- No SQLite/operational DB/WAL/SHM access.
- Market Capture and Poller remain OFF.
- No orders or live execution.
- No local cleanup, reset, clean, stash, worktree prune/remove, or deletion.
- Keep all historical branches, commits, PRs, comments, logs, backups, and artifacts unless a separate, exact preservation audit proves archival safety and an operation-specific approval exists.

## 10. Next minimal work order

1. Re-run py_compile and four synthetic diagnostic fixtures at PR #116 exact HEAD `b38a7a674718d1cc2e8ff6c4f5a23ebb863132cd`; do not run live mode.
2. Reconcile PR #111 with Main #110 exact Source-Time gate and record only remaining candidate changes; do not touch operational DB.
3. Keep #112 unapplied until a separately authorized Adapter maintenance window exists.
4. Review #76/#78/#80/#89/#91 individually by changed paths and exact SHA; no title-only closures.
5. Keep Issue #87 as the detailed evidence ledger and update this registry only when a material state/SHA changes.
6. N2-E/N3/N4/N5/N6 remain blocked/not proven until their independent evidence and authorization conditions are satisfied.

**Final rule:** accepted Main code, candidate offline tests, runtime observations, and integrated acceptance are distinct proof levels. Never collapse them into a single “complete” label.
