# AI-Kiwoom-Gateway — Repository Normalization Registry

> **Revision:** 2026-11-25 KST
> **Canonical Main SHA observed:** `5d70fc8b9261b3a05bdfa68b66a04a2381320a3a`
> **Purpose:** A compact, current-Main-based index of accepted implementation, candidate work, historical evidence, and safe cleanup decisions.
> **Status:** Review candidate only. It does not change Main or grant operational approval.

## 1. Evidence precedence

1. Current Main HEAD and source files define accepted implementation.
2. Dated operator evidence defines only the runtime observation window it records.
3. Merged PRs and tests apply only to the exact accepted commits/SHAs.
4. Open PRs are candidates, not accepted work.
5. Closed/unmerged PRs, historical branches and old handoffs remain evidence unless explicitly archived under a separate decision.

Never infer completion from a PR title, test count, branch age, or READY health check alone. Use exact SHA, changed paths, test scope, runtime scope, and acceptance level.

## 2. Main baseline and recently accepted work

Main HEAD at this review: `5d70fc8b9261b3a05bdfa68b66a04a2381320a3a`.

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
| #104 | Older Registry candidate | OPEN/DRAFT on stale base `a3e13ce97a88cf08fd91dba1431cf16d6ef0bbea`; preserve as history. This new current-Main registry is the successor candidate; do not retarget or merge #104. |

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

These are closure states only. Do not delete their branches, commits, comments, evidence, worktrees, or artifacts.

Merged PRs that supersede older candidates:
- #100, #94, #105, #107, #108, #110.
Use Main source as accepted state; retain merged PR discussions as proof/history.

## 6. Consumer diagnostics branch

Branch: `feat/readonly-bridge-diagnostic-20261125`
Exact HEAD: `870559ff759a576c38dce93e34456cb83a99ce7e`
Parent: current Main `5d70fc8b9261b3a05bdfa68b66a04a2381320a3a`
Compare: 6 commits ahead, 0 behind; changed paths:
- `09_Validation/README_READONLY_BRIDGE_DIAGNOSTIC.md`
- `09_Validation/tools/diagnose_stock_bridge_readonly.py`

The tool is source/offline by default; optional live mode is bounded GET-only against localhost, limited to 200 Adapter events, and does not persist production payloads or access DB/SQLite/WAL/SHM. It cannot expose private in-memory Bridge counters absent from the running Consumer API.

Evidence recorded in Issue #113 comment 7155769195:
- Offline validation: isolated worktree py_compile PASS; four synthetic fixtures PASS (0B/0D × two symbols); all normalizer statuses OK; no production data used; no raw FID values emitted.
- Separate prior operator live observation: 2026-11-25 16:17:09 KST. Existing Adapter/Consumer health, stock registration and bounded sequence/event samples were read; it reported READY/Connected, registered symbols and a bounded delivery observation. This is historical operator evidence and is not a live run performed by this PR review.
- The public Consumer API still does not expose the running Bridge's private cursor/ingested/rejected/error/blocked counters. Therefore this utility cannot claim full internal Bridge-state inspection.
This PR review did not execute the optional `--live-read-only` mode. Any future live observation requires separate explicit operator approval and a bounded observation window.

Next: PR review of this dedicated diagnostic branch; retain separate from PR #111/#112. No runtime use is authorized by creating the PR.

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
- No Main direct edits, PR merges, PR retargets, or implicit promotion.
- No Gateway process stop/start/restart/relogin.
- No credential reads or secret exposure.
- No REST/OAuth/provider/TR calls or production captures.
- No SQLite/operational DB/WAL/SHM access.
- Market Capture and Poller remain OFF.
- No orders or live execution.
- No local cleanup, reset, clean, stash, worktree prune/remove, or deletion.
- Keep all historical branches, commits, PRs, comments, logs, backups, and artifacts unless a separate, exact preservation audit proves archival safety and an operation-specific approval exists.

## 10. Next minimal work order

1. Review and validate the standalone Issue #113 diagnostic PR at exact HEAD; do not run live mode.
2. Reconcile PR #111 with Main #110 exact Source-Time gate and record only remaining candidate changes; do not touch operational DB.
3. Keep #112 unapplied until a separately authorized Adapter maintenance window exists.
4. Review #76/#78/#80/#89/#91 individually by changed paths and exact SHA; no title-only closures.
5. Keep Issue #87 as the detailed evidence ledger and update this registry only when a material state/SHA changes.
6. N2-E/N3/N4/N5/N6 remain blocked/not proven until their independent evidence and authorization conditions are satisfied.

**Final rule:** accepted Main code, candidate offline tests, runtime observations, and integrated acceptance are distinct proof levels. Never collapse them into a single “complete” label.
