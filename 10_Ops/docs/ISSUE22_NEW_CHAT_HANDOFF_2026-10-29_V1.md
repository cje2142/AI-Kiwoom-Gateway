# AI-Kiwoom-Gateway — Issue #22 New-Chat Handoff

**Snapshot date:** 2026-10-29 KST  
**Repository:** `cje2142/AI-Kiwoom-Gateway`  
**Active tracking branch:** `docs/issue22-stepwise-plan-20261026`  
**Canonical local path (preserve):** `D:\\chatgpr\\AI-Kiwoom-Gateway`  
**Primary objective:** resolve KOSPI/KOSDAQ market snapshot 404; do not continue external-owner interviews.

## 1. Project responsibility and working model
- ChatGPT is responsible for project-level design, technical planning, sequencing, bounded implementation proposals, documentation, and progress recording. The user makes important scope/approval decisions.
- This is a single-owner project. Do not invent a separate environment owner or independent reviewer. The 1/11–9/11 chat interview answers are not independent attestations or access authorization.
- Do not ask more interview questions. The old owner packet/checklist documents are marked superseded for the current staffing model; their historical text remains for audit.
- Make progress stage by stage; do not expand scope. Batch local tasks for a major stage into one PowerShell run only after that stage is authorized. Report actual results, never anticipated results as completed.

## 2. Current issue and best-supported diagnosis
- Historical reports: `/health` returned 200 while KOSPI and KOSDAQ snapshot endpoints returned 404. The API returns 404 when the runtime has no market snapshot.
- Highest-confidence **static** root-cause candidate: market ingestion was disabled/unconfigured in the reviewed source/config set. `ops_config_v0.1.json` blob `b285cd9077bd4435a627eb8cdad07ad77c58c061` sets `consumer.market_capture.enabled=false`, empty `database_relative_path`, `max_age_sec=null`, and `start_after_sequence=null`. `start_gateway.ps1` passes market capture args only when enabled; runner starts the market poller only when `--market-capture-db` is supplied.
- PR #57's previous bounded API-only runtime observation reported `/health`, capabilities, and diagnostics 200; diagnostics said `market_capture_db_not_configured`, zero market events, both snapshots missing; KOSPI/KOSDAQ snapshot calls returned 404. This was expected for API-only mode with bridges disabled and no capture DB. It proves route reachability for that run, not market-feed recovery or historical live root cause.
- The exact loaded source/config at the original historical 404 time is not proven. Therefore: **strong static explanation, live root cause NOT PROVEN; recovery NOT PROVEN**.

## 3. Exact candidate PRs and evidence
### PR #56 — diagnostics nested-field allowlist
- URL: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/56
- Status: Draft / Open / Unmerged; keep that state.
- Exact HEAD: `ed7ea78b59f5dcc1bf8aac8559140b5f275d2192`; base `2ddd5350c58adc72b7f4c9b637426890649746d6`.
- Recorded offline validation: 142 passed, 1 warning; exit 0; live probe not run. It is not a market-feed fix.
- Candidate runner blob `1f21c3fdd3b7a06c6107735dc4db6ef73c79d9fd`: CLI max-age validation checks missing/non-positive values but does not reject NaN/Infinity or values >300.
- Candidate poller blob `5510201e83815672999e4f905dcc7bc91c3840ee`: constructor already rejects non-finite/non-positive and >300-second values; preserve this guard.
- Runtime blob `3a465708e51d8586d307a6a15bedbc652188a9db`: cached snapshot retrieval has no age expiry. API blob `445e3a8497667eb5e1ef4d1f90170f500f452930`: snapshot route returns 404 if snapshot is absent. Readiness blob `b8c5ae1a3b712a12662222c09bab36013456d247`: no independent elapsed-age expiry.
- Snapshot builder blob `b0d32ff64dca7aa66aca9fe8c12aa4baadf5bcc8`: PARTIAL with 1–2 components, COMPLETE only with all three. Preserve this contract.

### PR #57 — opt-in API-only Consumer diagnostics mode
- URL: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/57
- Status: Draft / Open / Unmerged; keep that state.
- Exact HEAD: `4fedf5ae0f31824c2015cac4400dcec65c3c9df5`; base PR #56 HEAD `ed7ea78b59f5dcc1bf8aac8559140b5f275d2192`.
- Recorded offline validation: 145 passed, 5 warnings, exit 0; clean isolated clone.
- Historical bounded runtime run: PID 5392 from isolated clone, `--disable-openapi-bridges`, no `--market-capture-db`; five GETs once; API routes served; diagnostic said capture disabled/no market events; both snapshots 404; owned PID stopped and no listener remained.
- Do not repeat the one-use five-GET runtime trial. The run was intentionally API-only and cannot establish feed recovery.

## 4. Freshness and historical capture evidence
- Immutable freshness ceiling: **300 seconds**. Do not increase it. Historical 600-second cadence is incompatible; 240-second cadence remains unapproved.
- Freshness specification: [ISSUE22_MARKET_FRESHNESS_HARDENING_SPEC_2026-10-29_V1.md](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/docs/issue22-stepwise-plan-20261026/10_Ops/docs/ISSUE22_MARKET_FRESHNESS_HARDENING_SPEC_2026-10-29_V1.md), current blob `94862a8191019f0e88a159492fdca07f9c5f3bf7`.
- Historical Raw DB candidates recorded in Issue comments: `D:\\chatgpr\\Issue22-BoundedProductionCapture-REUSE-v4-20261026-094952-77dd746f\\raw.sqlite3` and `D:\\chatgpr\\AI-Kiwoom-Gateway-Issue22-ProductionCapture-20261025-134419-204\\raw.sqlite3`. Do not reopen/copy/repurpose them under current restrictions.
- Prior bounded audit: 6/6 payload integrity PASS; normalization initially 4 PASS / 2 FAIL (both `ka90005`); a later normalization-only retest passed the two `ka90005` rows (94 normalized events) but did not improve freshness. All six `received_at` ages were about 88,482 seconds (~24.6 hours), far beyond 300 seconds. Four `ka20001`/`ka10051` events had missing `source_time` / DEGRADED quality.
- Existing historical DB files are stale and cannot prove current market data. A future input needs a fresh <=300-second-compliant source, provenance, and an explicit non-backfill start cursor. Do not guess cursor from sequence numbers.

## 5. Next work — exact ordered stages
### Stage A — static diagnosis/design
**Complete for now.** The config-to-launcher path and API's absent-snapshot 404 behavior have been traced. No more broad searches or redundant docs unless new evidence changes the decision.

### Stage B — scope decision
**Currently blocked by Option C.** The active project decision says GitHub-only static review/documentation only; no source/config edits, local tests, new capture, HTTP/API/OAuth, DB inspection, process/runtime/service operations. User must explicitly replace Option C before any of those tasks. Do not treat the previous project-goal statement alone as revoking Option C.

### Stage C — one grouped source-change + offline-test stage (only after scope change)
Keep it minimal and isolated on a feature branch/worktree; do not edit `main` or canonical checkout:
1. Add runner CLI max-age validation: finite, positive, <=300; retain existing poller constructor guard.
2. Define explicit source-time/received-at and malformed/missing/naive/future timestamp policy, fail closed where required.
3. Expire stale snapshots at API-serving and readiness boundaries.
4. Preserve PARTIAL/COMPLETE semantics and `READ_ONLY`, `execution_enabled=false`, `orders_authorized=false`, capture disabled by default.
5. Add focused offline tests for 300/301/600/NaN/Infinity, timestamp edge cases, stale cache expiry, component completeness, and safety flags.
6. Run the targeted offline matrix once, capture actual exit/count/log, preserve clone and artifacts. No Actions and no auto-retry/fix in the same run.

### Stage D — fresh ingress and live proof (separately scoped/authorized)
- Do not enable capture or choose Adapter-backed ingress without a separate bounded scope decision. Adapter paths may have login/session/realtime side effects.
- Existing Raw DB candidates are stale; a fresh compliant input plus explicit cursor/provenance is required if that path is selected.
- Any live trial must have a reviewed exact command, explicit bound, safe stop plan, and approved GET list; do not repeat the previous one-use trial.
- Acceptance requires verified loaded source/config identity, observed market events, KOSPI and KOSDAQ snapshots, freshness <=300 seconds, component completeness/quality, and evidence that the process was stopped safely. Do not infer recovery from offline tests.

### Stage E — final acceptance
- Keep Issue #22 OPEN until Stage D evidence supports the acceptance gate.
- PR #56 and #57 stay Draft/Open/Unmerged. No main edits, PR retarget/state changes, or merges.

## 6. Non-negotiable restrictions
- No GitHub Actions.
- Preserve canonical local checkout `D:\\chatgpr\\AI-Kiwoom-Gateway`, all tracked/untracked state and historical logs; do not reset/clean/delete.
- Keep `READ_ONLY`, `execution_enabled=false`, `orders_authorized=false`, official capture disabled unless explicitly reauthorized, freshness max 300 seconds.
- Do not use API-key possession as proof of authority. Do not fabricate an independent reviewer. If none exists, record `INDEPENDENT_REVIEW=NOT_AVAILABLE`.
- Do not claim current live root cause, loaded runtime identity, live control state, or recovery without matching evidence.

## 7. Key GitHub records
- Current work ledger: https://github.com/cje2142/AI-Kiwoom-Gateway/blob/docs/issue22-stepwise-plan-20261026/10_Ops/docs/ISSUE22_BIG_WORK_UNIT_LEDGER_2026-10-27_V1.md (blob `bdec29343a9cce1ec4e726a89738ed940edefbc9`).
- Single-owner evidence ledger: https://github.com/cje2142/AI-Kiwoom-Gateway/blob/docs/issue22-stepwise-plan-20261026/10_Ops/docs/ISSUE22_SINGLE_OWNER_EVIDENCE_LEDGER_2026-10-29_V1.md (blob `068d416762eb9a3d072078e579068288a58979b9`).
- Project direction comment #6488294228: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6488294228
- Latest next-gate decision comment #6488620881: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6488620881
- Latest ledger checkpoint comment #6488460870: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6488460870

## 8. Ready-to-paste prompt for the new chat
> Continue `cje2142/AI-Kiwoom-Gateway` Issue #22 from this handoff. You are responsible for project design, sequencing, implementation planning, and recording; the active objective is resolving the KOSPI/KOSDAQ market snapshot 404. Do not restart the external-owner interview. First read the current work ledger, single-owner evidence ledger, freshness spec, and latest Issue #22 comments. Preserve `D:\\chatgpr\\AI-Kiwoom-Gateway`, `main`, PR #56/#57 Draft/Open/Unmerged, and all logs. No GitHub Actions. Current Option C remains in force until explicitly changed: no source/config edits, local tests, DB, HTTP/API/OAuth, runtime/process/service operations, or capture. Strongest static explanation is disabled/unconfigured market ingestion; live root cause/recovery are NOT PROVEN. Historical Raw DB candidates are ~24.6 hours stale against the 300-second ceiling. Next: await explicit scope change; then do one grouped isolated source-change/offline-test stage (CLI finite/positive/<=300 validation, preserve poller cap, timestamp policy, cache expiry, PARTIAL/COMPLETE tests), followed by a separately approved ingress/live-proof stage. Report only verified results and keep Issue #22 open until recovery evidence meets acceptance.`

---
End of handoff. This is a state summary, not an authorization to perform restricted operations.