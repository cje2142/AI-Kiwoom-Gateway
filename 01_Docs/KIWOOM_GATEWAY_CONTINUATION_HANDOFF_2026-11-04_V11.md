# AI-Kiwoom-Gateway — Project Continuation Handoff V11

- 기준일: 2026-11-04 (KST)
- Repository: cje2142/AI-Kiwoom-Gateway
- Current main baseline: `8f06d39a14a193ab9265caaa127bddc88b7a1715`
- Backup / evidence branch: `docs/handoff-continuation-20261104-bwu19-review`
- PR: #71 (Draft / Open / Unmerged)
- Canonical local path: `D:\\chatgpr\\AI-Kiwoom-Gateway`
- Main unresolved issue: [Issue #22](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
- Overall status: **PARTIAL — REST↔HTS value match PASS; BWU-17 PASS for bounded captures; BWU-18 PASS_LIMITED; BWU-19 PARTIAL/INCOMPLETE; all-market source freshness NOT PROVEN; BWU-20 NOT READY.**

## 1. Read this first / source-of-truth order

1. Current `main` governance documents:
   - `PROJECT_INSTRUCTIONS.md`
   - `PROJECT_OPERATING_GUIDE.md`
   - `README.md`
   - `10_Ops/architecture/GATEWAY_OPERATING_MODEL.md`
   - `01_Docs/SHARED_GATEWAY_RUNTIME_POLICY_v0.1.md`
2. Issue #22 latest comments and current PR metadata/diffs.
3. This V11 handoff.
4. Detailed evidence:
   - `01_Docs/ISSUE22_BWU19_SOURCE_TIME_CONTINUATION_REVIEW_2026-11-04.md`
   - `01_Docs/ISSUE22_REST_HTS_VALUE_RECONCILIATION_2026-11-04.md`
5. Earlier V10 handoff on PR #70 is historical context; V11 and the two evidence documents above supersede its older BWU-19 status where they conflict.

Do not duplicate already completed reviews, tests, checklists or historical DB inspections. Verify exact refs before relying on evidence.

## 2. Non-negotiable operating constraints

- No GitHub Actions.
- Do not modify `main`, merge or retarget PRs, deploy, close Issue #22, or perform destructive cleanup.
- Preserve `READ_ONLY=true`, `execution_enabled=false`, `orders_authorized=false`, auto-promotion disabled.
- Official market capture remains default-off. A one-shot authorization is limited to its exact run/window and cannot be reused.
- No secrets, App Key/Secret values, OAuth tokens, account details or passwords in GitHub, logs or chat. Never print credential values.
- Do not perform unapproved OAuth/provider/API requests, Production captures, HTTP probes, DB reads/writes, process or service lifecycle actions, port/PID/firewall/config changes, or Adapter/Consumer restarts.
- Keep localhost-only transport and manual OpenAPI+ login. Shared Adapter/OpenAPI+ lifecycle is Gateway-owned. Diagnose the lowest failed layer first; a Consumer 404 alone does not justify Adapter restart/relogin.
- Preserve all canonical local checkout changes, untracked files, worktrees, databases, run directories and logs. Never reset/clean/delete them. Local validation, when essential and separately authorized, uses a fresh isolated clone pinned to exact SHAs.
- Keep the 300-second freshness ceiling unchanged. Never substitute `received_at`, `capture_completed_at`, `normalized_at`, request `base_dt`, or a timestamp from another TR for true `source_time` without authoritative semantics and separately reviewed approval.

## 3. Ownership boundary

Gateway owns shared Kiwoom REST/OpenAPI+ connectivity and authentication observation, shared Adapter lifecycle, localhost transport/API, common callback reception/buffering, normalization contracts, infrastructure diagnostics and controlled shared-runtime recovery.

- AI-Futures-Trading-Master owns futures strategy, risk, research and validation.
- AI-Trading-Market-Master owns Korean equity/sector/stock analysis, feature/readiness semantics, persistence and dashboard.
- Each Consumer owns its own selection, persistence and domain freshness/quality/readiness.

Do not conflate Gateway READY, callback received, parsed event, Consumer ingest, fresh/complete snapshot and decision readiness. These are separate evidence stages.

## 4. Latest Issue #22 evidence and gate disposition

### BWU-17 — PASS, bounded capture/persistence only

- PR #67 remains Draft/Open/Unmerged.
- The approved 2026-11-04 harness run persisted six records: KOSPI/KOSDAQ × `ka90005`, `ka20001`, `ka10051`.
- RunRoot: `C:\\Users\\CJE\\AppData\\Local\\Temp\\AI-KG-Issue22-FreshInput-Harness-20261104T011519Z-77abc3cf`.
- Manifest reported `MARKET_SNAPSHOT_PRODUCTION_CAPTURE_PASS`; read-only, execution disabled and auto-promotion disabled.
- This is historical evidence for that exact one-shot run only. It does not establish current freshness or Consumer delivery.

A separate four-request read-only REST capture was conducted on 2026-11-04:
- Local isolated run: `runtime_data/validation/issue22_rest_hts_4call_20261104T142029Z/`.
- Exactly four requests: `ka20001` KOSPI/KOSDAQ and `ka10051` KOSPI/KOSDAQ.
- All four provider return codes were 0 and all four responses were persisted to the isolated local DB.
- Run declared no shared runtime or database access. Raw payload, SQLite DB, credentials and complete manifest remain local/private.
- This four-request capture is distinct from the six-row BWU-17 harness run. Do not conflate their evidence.

### REST ↔ HTS value reconciliation — PASS for paired displayed values

Evidence file: `01_Docs/ISSUE22_REST_HTS_VALUE_RECONCILIATION_2026-11-04.md`.

- `ka20001` KOSPI/KOSDAQ displayed index, change, rate and market breadth matched the paired HTS 0211 observation.
- `ka10051` KOSPI/KOSDAQ aggregate investor rows matched the paired HTS 0797 amount(억) observation.
- `ka10051` amount basis was selected to match HTS amount(억).
- `stex_tp=3` is inferred from HTS global integrated-quote mode; the 0797 screen did not independently expose a dedicated exchange selector. Record this as inferred/partial, not proven.
- This is a value-level cross-check for the paired observation only. It does not establish source-time semantics, all-session behavior, durable exchange-scope semantics or current freshness.

### BWU-18 — PASS_LIMITED, offline source-time/cursor audit

- PR #68 remains Draft/Open/Unmerged.
- Exact tested HEAD: `937e81ec6247b35cb6a1be7f7308c899e5ab43e3`.
- R6 exact-head isolated validation: focused tests **6 passed in 0.67s**; SQLite read-only probe found six rows; DB SHA-256 before/after identical:
  `9C06415257151B3EAE6C123531A8C8AAA900A51D8395B6097EACACFEC5E76D47`.
- Manifest/persistence and cursor lineage: PASS.
- KOSPI/KOSDAQ `ka90005` source time: PASS for that capture only (latest 10:14:00 KST; age 81.893 sec at recorded observation).
- `ka20001` and `ka10051` source time: UNVERIFIED.
- Raw-layer source_time was missing for all six rows in the audited capture.
- Do not repeat the exact passing offline audit without a changed source ref or a specific evidence discrepancy.

### Source-time semantics and official vendor response

Pinned official schema:
- Repository: `Kiwoom-Securities/Kiwoom-REST-API`
- Commit: `953e5dbff123f437ab4d11a78a95191a685eb51f`
- Spec blob: `15ee3a916d266a0e4c0a4f77e286e4ec9017ca84`

Findings:
- `ka20001.inds_cur_prc_tm[].tm_n` is documented as HHmmss, but date, timezone, and relationship to top-level summary values are not established.
- `ka10051` published response has no observation timestamp; request `base_dt` is not a source timestamp.
- `ka20004.cntr_tm` belongs to a distinct sector tick-chart contract; it is not an automatic substitute for `ka20001`.
- `ka10010` is stock-code-scoped program trading and is not equivalent to sector-wide investor net-buy `ka10051`.
- The REST API technical inquiry/reply and official mapping review are recorded in Issue #22. The vendor response did not close source-time semantics.
- A separate OpenAPI+ night-session callback inquiry is awaiting official response. Night HTS movement with zero Adapter callbacks is an observation, not a proven root cause. Do not change FIDs, re-register, relogin or restart Adapter while awaiting the answer.
- Do not conflate the REST API mapping response with the separate OpenAPI+ callback inquiry.

### BWU-19 — PARTIAL / INCOMPLETE, not PASS

The exact bounded five-GET Consumer observation was separately authorized and performed against the existing listener at `127.0.0.1:18766`, one attempt per route, without retries or redirects:

| Route | Result |
|---|---:|
| `GET /health` | 200 |
| `GET /v1/capabilities` | 200 |
| `GET /v1/diagnostics/market-ingest` | 404 |
| `GET /v1/markets/KOSPI/snapshot` | 404 |
| `GET /v1/markets/KOSDAQ/snapshot` | 404 |

- Health reported `READY_NO_DATA`, read-only true, execution disabled, raw market stream not exposed, feature usage class RESEARCH.
- Capabilities HTTP 200 does not prove populated/fresh data.
- Observed process: listener 127.0.0.1:18766, PID 20524, Python 3.12, command `09_Validation/tools/run_consumer_api.py --bind 127.0.0.1 --port 18766`.
- No `--market-capture-db`, `--market-capture-max-age-sec`, or `--market-capture-start-after-sequence` arguments were present.
- Current-main source indicates the optional market-capture poller is only constructed when `--market-capture-db` is supplied. This is consistent with READY_NO_DATA and snapshot 404s, but the exact imported source revision of the running process was not proven; do not claim complete runtime root cause.
- Historical 2026-11-02 DB audit found six rows with source-time columns NULL/MISSING; DB hash unchanged. That DB was not attached to Consumer and is not current evidence.

Disposition: reachability/health PASS; diagnostics and snapshot routes 404; no snapshot payload; Consumer data delivery/current completeness NOT PROVEN. BWU-19 remains PARTIAL/INCOMPLETE, not PASS. Do not repeat the same five GETs or historical DB inspection, attach the old DB, or restart/reconfigure the shared Consumer.

### Overall gates

| Gate | Current status |
|---|---|
| BWU-17 capture/persistence | PASS for bounded runs only |
| BWU-18 offline audit | PASS_LIMITED |
| REST↔HTS paired value comparison | PASS for displayed values |
| `ka20001` source time | UNVERIFIED |
| `ka10051` source time | UNVERIFIED |
| `ALL_MARKETS_FRESH_INPUT_GATE` | NOT_PROVEN |
| BWU-19 Consumer delivery | PARTIAL / INCOMPLETE |
| BWU-20 E2E readiness | NOT READY |
| Production Recovery | NOT PROVEN |
| Issue #22 | OPEN |

## 5. PR inventory — latest verified snapshot

| PR | Purpose | State / handling |
|---|---|---|
| #71 | BWU-19/source-time continuation review + paired REST↔HTS evidence | Draft/Open/Unmerged; branch `docs/handoff-continuation-20261104-bwu19-review`; HEAD `6b22b4d2ac37cf215c27665db9163408ac0685e9`; documentation only; based on main |
| #70 | V10 continuation handoff | Draft/Open/Unmerged; historical handoff; superseded by V11 |
| #69 | V9 handoff | Draft/Open/Unmerged; stale |
| #68 | BWU-18 offline verifier | Draft/Open/Unmerged; exact tested HEAD above; PASS_LIMITED |
| #67 | BWU-17 capture harness | Draft/Open/Unmerged; bounded capture evidence |
| #66 | Consumer reconnect argument preservation | Draft/Open/Unmerged; conditional candidate only; exact-head SafeOffline record 183 passed plus argument-builder smoke PASS; does not prove live recovery |

Important dependency findings:
- PR #66 is a five-file reconnect-argument candidate. Current config remains `consumer.market_capture.enabled=false`, empty DB path and null max-age/cursor. Do not merge/retarget it or enable capture as a shortcut.
- PR #67/#68 form a dependent candidate chain, not independent main-based PRs. Preserve exact tested pins and evidence; do not rerun passing suites without a specific reason.
- Do not merge/retarget any PR or update main as part of this handoff.

## 6. Next work — minimal order

1. Continue GitHub-only work first. Re-read current governance and the latest Issue #22 comments before any new operation.
2. Await and preserve the separate OpenAPI+ night-session callback reply. Keep FIDs/session registration/Adapter lifecycle unchanged until authoritative evidence and an explicitly approved change exist.
3. For REST source time, use only authoritative written field/TR/date/timezone/aggregation semantics. The existing REST vendor response and value match do not establish source time. Keep `ka20001`/`ka10051` UNVERIFIED and the 300-second all-market gate fail-closed.
4. Do not repeat the already completed four-call capture, paired HTS value comparison, BWU-18 R6 audit, five-GET Consumer probe or historical DB audit.
5. BWU-19 cannot be promoted based on health/capabilities 200. Any new operational attempt requires a new exact scope: current Consumer source SHA, fresh capture source, isolated DB/cursor, endpoint allowlist, loopback port, timeout/watchdog, response allowlist, stop conditions and teardown. General project autonomy is not authorization for that runtime action.
6. Reconsider BWU-20 only after BWU-19 delivery/completeness and every required source-time/freshness gate are actually proven.
7. Keep Issue #22 OPEN while required gates remain unproven.

## 7. Operator action / local environment

- No local runtime action is required immediately.
- If Kiwoom replies to the OpenAPI+ night-session callback inquiry, provide the complete written response and inquiry reference; preserve it verbatim.
- Canonical local checkout is `D:\\chatgpr\\AI-Kiwoom-Gateway`. Existing local modifications, untracked files, worktrees, validation folders, logs and databases must remain untouched.
- If local verification becomes necessary, first establish exact target SHA and scope, then use a new isolated clone and one grouped PowerShell run. Preserve the complete transcript. Do not use the canonical checkout for destructive cleanup/reset.
- Credential preflight from 2026-11-03 found process-only environment variables present with persisted=False; this did not prove OAuth success or authorize an OAuth/provider request. Never expose values.

## 8. Canonical new-chat instruction

Continue **AI-Kiwoom-Gateway** from **V11** in PR #71 branch `docs/handoff-continuation-20261104-bwu19-review`. First inspect current main governance, Issue #22 latest comments, and PR #66–#71 state. Do not rely on V10 where superseded.

Current facts: bounded REST↔HTS values match for the paired 2026-11-04 observation; BWU-17 capture/persistence PASS for exact bounded runs; BWU-18 PASS_LIMITED; BWU-19 PARTIAL/INCOMPLETE (health/capabilities 200, diagnostics and both market snapshots 404, no snapshot body); `ka20001`/`ka10051` source time UNVERIFIED; all-market 300-second freshness NOT PROVEN; BWU-20 NOT READY; Issue #22 OPEN. REST vendor response/value matching do not prove source-time semantics. Separate OpenAPI+ night-session callback inquiry remains pending.

Work autonomously on ordinary GitHub-only review and documentation, reuse exact evidence, and do not repeat completed checks. No Actions, main edits, PR merge/retarget, issue closure, destructive cleanup, unapproved OAuth/provider/API/Production capture/HTTP/DB/process/port/PID/config/lifecycle operation, or order execution. Preserve read-only/execution-disabled/orders-unauthorized/default-off capture and all local evidence. Report implementation, validation and operational application separately. Stop at the first missing authorization or failed preflight; never infer success.

## 9. Backup classification

This V11 file is a documentation-only continuation backup. It does not authorize or perform new runtime work, Production capture, OAuth/provider calls, HTTP probes, DB mutation, process lifecycle changes, config activation, deployment, main modification, PR merge or Issue closure.
