# AI-Kiwoom-Gateway — Current Repository and Gateway Status

Date: 2026-11-23 KST
Baseline: `main` @ `33c4e97ed1d8965cea9fda10d3932d91c166a30b`
Scope: Documentation-only repository state and operations handoff.
Authority: This record summarizes evidence available on the stated date. It does not supersede frozen architecture/data contracts, Issue #82 Source-Time policy, Issue #87 handoff constraints, or explicit operation-specific approvals.

## 1. Current main and repository housekeeping

- Default branch: `main`.
- Main HEAD: `33c4e97ed1d8965cea9fda10d3932d91c166a30b` (PR #108 squash merge).
- Repository tree at this baseline: 593 entries; recursive Git tree was not truncated.
- PR #108 is merged and its exact-main focused regression was operator-verified: 8 passed; `git diff --check` PASS; isolated worktree clean.
- PR #108 adds explicit SecretProvider selection to the REST Shadow launchers. `environment` remains default; `windows-credential-manager` is explicit opt-in. Unknown providers fail closed in the existing selector. Environment variables are only cleared by the combined launcher when the environment provider path was selected.
- PRs #95, #103, and #106 were closed without merge on 2026-11-23 because their Provider/Capture selection changes are stale or duplicate candidates relative to merged #107/#108. Their branches and commits are intentionally retained as historical references; no branch deletion was performed.
- PR #98 (Source-Time fail-closed candidate), PR #99 (N2-E credential-provider integration candidate), and PR #104 (repository state registry candidate) remain open and unmerged. Do not treat them as accepted main functionality.
- PR #106 was not merged. Its former purpose is now covered by main's merged #107 capture CLI selector and #108 REST Shadow launcher wiring, subject to the exact three-file implementation/validation scope of those PRs.
- Remote branch inventory contains many historical backup, feature, test, docs, and integration refs. No branch deletion is included in this cleanup: names alone do not establish that a branch is obsolete, and several are referenced by open PRs or historical evidence.
- Canonical local checkout was previously reported with two tracked modifications and multiple untracked validation artifacts/worktrees. Those local paths are outside this GitHub-only documentation change and must be preserved. Do not reset, clean, stash, overwrite, move, or delete them.

## 2. Current operational configuration on main

Source: `10_Ops/config/ops_config_v0.1.json` at the baseline above.

| Area | Main configuration | Interpretation |
|---|---|---|
| Mode | `READ_ONLY` | Read-only operation |
| Auto start | `false` | Manual start |
| OpenAPI+ login | `MANUAL_INTERACTIVE` | Operator login only |
| Execution / orders | `false / false` | Disabled / unauthorized |
| Adapter | enabled, localhost `127.0.0.1:18765` | Configured, not proof of running process |
| Consumer | enabled, localhost `127.0.0.1:18766` | Configured, not proof of running process |
| Consumer Market Capture | `enabled=false`, DB path empty | No configured poller attachment |
| REST | `ON_DEMAND_READ_ONLY` | On-demand only |
| REST Shadow | `enabled=true`, 600-sec probe cadence | Manual explicit runner is available; does not mean running |
| Monitor | enabled, 15-sec sampling | Automatic recovery disabled |
| Shadow | enabled, 1800-sec default | Production READY gate required |
| Retention | 7 days; Apply disabled | No automatic deletion |

Security invariants remain: localhost-only, manual interactive login, `execution_enabled=false`, `orders_authorized=false`, automatic recovery disabled, Retention Apply disabled, and Market Capture default OFF.

The current repository configuration does not expose a configured canonical shared Raw DB path or Consumer cursor/max-age tuple. The optional Consumer poller requires an explicit existing DB path, positive max age, and non-negative starting sequence. It reads an existing DB; it is not a Writer.

The explicit REST Shadow invocation path is:
`run_combined_production_shadow.ps1` → `run_rest_shadow_series.ps1` → `capture_market_snapshot_production_readonly.py` → OAuth/REST read-only Collector → per-probe SQLite.
This is a manual Production-capable path, not part of default `start_gateway.ps1` startup. Do not invoke it as a routine status check. It requires Production acknowledgment and will perform credential use, OAuth/REST requests, and per-run DB writes.

## 3. Current Gateway process state — evidence boundary

- Latest user-provided live Gateway observation in the conversation (2026-11-18): Adapter RUNNING, OpenAPI Connected true, ServerType PRODUCTION, realtime registered true; Consumer RUNNING / Health READY; execution disabled; REST credentials not present in environment; overall READY.
- That is historical operator evidence, not a live status check at 2026-11-23.
- GitHub inspection cannot establish current local PID, port listeners, running processes, login session, active callbacks, current credential environment, or current operational DB identity.
- Therefore current live status as of this record: **NOT RECHECKED / UNKNOWN**. Do not label the Gateway currently READY without a new operator-provided read-only status snapshot.

Read-only status command when the operator chooses to check the machine:
```powershell
Set-Location 'D:\\chatgpr\\AI-Kiwoom-Gateway'
& .\\10_Ops\\scripts\\status_gateway.ps1 -Json
```
This command is observational according to the Ops design. Do not start, stop, restart, relogin, or perform HTTP/provider probes as part of this check.

## 4. Integrated Gateway normalization acceptance — remaining gates

Primary handoff: Issue #87 (updated 2026-11-19). Source-Time freeze: Issue #82 (updated 2026-11-18). These remain controlling for the integrated Gateway normalization work.

| Gate | Current evidence status | What remains |
|---|---|---|
| N0 Scope / architecture lock | PASS | Preserve ownership boundaries and frozen contracts |
| N1 Consumer start/reconnect parity | Candidate implementation exists; current exact-head operational acceptance needs confirmation | Reuse exact candidate and evidence; no blind promotion |
| N2-C / N2-D | Earlier isolated/static passes recorded | Reuse evidence; check only deltas |
| N2-E Writer/Consumer shared physical DB identity | **NOT PROVEN / BLOCKED** | Explicit canonical DB path, cursor, max-age, poll tuple, Writer/Consumer same physical SQLite identity and evidence |
| N3 Gate A–E | **NOT COMPLETE** | Gate A historical evidence was limited PASS; Gate B NOT PROVEN; Gate C–E are not accepted by available handoff |
| N4 bounded Consumer delivery acceptance | **NOT RUN / NOT ACCEPTED** | Isolated bounded delivery evidence after upstream gates |
| N5 same-window Adapter + REST Writer + Consumer integration | **NOT PROVEN** | Approved, bounded same-window integration evidence after N2-E/N3/N4 |
| N6 final evidence/handoff | PARTIAL | Record exact accepted SHAs, evidence, remaining restrictions, final acceptance |

### Source-Time rules (Issue #82 / PR #98 candidate)

- Source-Time 300-second freshness threshold is frozen and unchanged.
- `received_at` is not a substitute for Provider Source-Time.
- `ka20001` and `ka10051` do not currently expose verified summary Source-Time per the Issue #82 evidence.
- `ka90005.cntr_tm` is time-of-day only; it must not be promoted into wall-clock Source-Time without verified date binding and event semantics.
- Missing, invalid, ambiguous, future, stale, or derived/non-exact Source-Time must fail closed.
- PR #98 candidate preserves these rules but remains unmerged. Do not describe it as accepted main behavior.

### Gate B policy

The 2026-11-17 operator policy in Issue #87 makes the bounded search for existing authoritative Gate B evidence optional/non-blocking. Perform at most one bounded check against already-preserved evidence; if unavailable, record `EVIDENCE_UNAVAILABLE / NOT PROVEN` and stop searching. Do not infer that no backup/VSS operation occurred.

This policy does not waive Gate B for Production Writer/OAuth/provider requests, Market Capture activation, operational DB access/attachment, N2-E identity acceptance, or N4/N5 live integrated acceptance. Those retain separate approval gates.

## 5. Open candidate work and disposition

- [PR #98](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/98): Draft, open, unmerged. Source-Time fail-closed candidate. Exact candidate HEAD in PR description: `d7dcef3de6c8e41d2c6eee8c22107ceb61778f81`. Local exact-HEAD Windows compile/pytest was pending in the PR description at last review. Do not merge without checking current HEAD/base and exact-HEAD validation.
- [PR #99](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/99): Draft, open, unmerged, based on PR #98. It has 17 changed files including historical checkpoints and provider/writer/db bridge changes. It contains a candidate UTF-8 Generic Credential blob contract that conflicts with main's merged PR #94 UTF-16LE contract; do not merge or cherry-pick its `secrets.py` over main. Source-Time remains fail-closed; N2-E acceptance remains NOT PROVEN.
- [PR #104](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/104): Draft, open, unmerged; one-file documentation registry candidate based on old main SHA `a3e13ce97a88cf08fd91dba1431cf16d6ef0bbea`. Its content may provide historical context but is not a current main registry. This document records the same essential current status on the current main baseline; review/update/close PR #104 separately to avoid competing registries.
- PRs #95/#103/#106: closed without merge due to duplicate/stale provider-selection path. Branch refs intentionally retained pending separate retention review.
- Issues #22, #23, #82, and #87 remain relevant. Issue #22 includes historical Consumer 404/runtime path uncertainty and does not prove current live route state. Issue #23 tracks opt50011/opt50029 continuation and historical downstream Collector failure; it is a separate adapter contract issue, not proof of current base Gateway process failure.

## 6. Minimal remaining work — ordered

1. **Read-only live status**: obtain current `status_gateway.ps1 -Json` output, with no lifecycle or HTTP probe. This establishes current process/connection state only.
2. **N1/N2-C/N2-D delta check**: compare current main and relevant exact candidate SHAs with accepted evidence; do not rerun unchanged validations.
3. **N2-E contract proof**: finalize explicit canonical operational DB path, cursor, freshness age, poll interval, and physical identity contract on paper/offline first. Keep Market Capture OFF. No operational DB open/attach/write until a separate bounded approval.
4. **N3 Gate A–E evidence**: reuse existing approved evidence. For Gate B, do one bounded preserved-evidence check only; otherwise EVIDENCE_UNAVAILABLE / NOT PROVEN. Obtain operation-specific approvals before any live action.
5. **N4 isolated Consumer delivery**: run only after N2-E and required N3 gates are accepted, using an explicitly isolated DB and bounded evidence plan.
6. **N5 same-window integration**: only after upstream gates and separate operation-specific approval. Preserve execution/orders disabled.
7. **N6 closeout**: record exact SHAs, tests, evidence paths, known limitations, and next ownership; do not declare integrated normalization complete until every required gate is accepted.

## 7. Repository cleanup disposition

Completed in this housekeeping pass:
- Closed duplicate/stale Provider PRs #95, #103, and #106 without merging.
- Added this current-main state and operations handoff document on an isolated documentation branch.
- Preserved all remote branches, backup refs, local worktrees, dirty files, runtime DBs, logs, and validation artifacts.

Intentionally not performed:
- No remote branch deletion or mass cleanup.
- No local `git clean`, `reset`, `stash`, worktree removal, or artifact deletion.
- No configuration/source/schema changes.
- No GitHub Actions.
- No Gateway start/stop/restart/relogin, credential read, OAuth/REST call, Production Capture, operational DB access, Poller/Market Capture activation, or order operation.

## 8. Completion statement

Repository documentation/status consolidation: **PARTIAL / review required** until this document is reviewed and merged. Duplicate Provider PR closure is complete. Historical branch cleanup is deferred because dependency/retention proof is incomplete.

Gateway operational foundation: configuration retains read-only safety and a manual lifecycle. Current live process status is **NOT RECHECKED**.

Integrated Gateway normalization: **PARTIAL — N2-E, N3, N4, N5, and N6 remain incomplete or not proven**. No operational acceptance is inferred from GitHub source inspection or historical runtime evidence.
