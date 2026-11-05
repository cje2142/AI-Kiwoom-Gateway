# Gateway Normalization — 3-Stage Execution Plan

Date: 2026-11-05 (KST)
Status: EXECUTION BASELINE / DOCUMENTATION ONLY
Repository: cje2142/AI-Kiwoom-Gateway
Base: main (read-only; no direct update)
Related: Issue #22, Issue #23, Gateway PR #24, Futures Master PR #25, Gateway PR #71, #74

## 1. Purpose

Organize the remaining minimum work required to establish a healthy, evidence-backed shared Gateway runtime. This plan consolidates the previously identified five work areas into three execution stages. It does not remove acceptance criteria or authorize live operations.

The project remains a shared connectivity/transport/normalization infrastructure layer. Futures strategy, daily Collector scheduling/artifacts and Futures-specific readiness remain owned by AI-Futures-Trading-Master. Korean-equity analysis, domain persistence, freshness/readiness decisions and dashboard semantics remain owned by AI-Trading-Market-Master. Gateway owns shared session observation, the single Adapter lifecycle, localhost APIs, common event transport/buffering, infrastructure diagnostics and controlled recovery.

## 2. Non-negotiable constraints

- No GitHub Actions.
- No direct main update, PR merge, PR retarget, deployment, or branch cleanup.
- Preserve v0.1 architecture and data-contract freeze; do not change frozen schemas, mappings, strategy logic, or domain thresholds through this plan.
- Keep `read_only=true`, `execution_enabled=false`, and `orders_authorized=false`.
- OpenAPI+ login remains manual. No unattended login, hidden retry, duplicate OCX/Adapter, blind restart or relogin.
- Gateway remains localhost-only. No remote listener or external data/provider expansion.
- Do not enable recurring market capture, change DB/cursor/config, or change scheduler ownership under this plan.
- Reuse healthy shared Adapter session. Recover the lowest failed layer first. Use shared state/guard and controlled lifecycle wrapper. Protected checkpoint windows remain in force.
- No live Consumer probe or live TR merely because this plan exists. Each live operation still requires its own exact scope, immediate preflight and explicit operator authorization where required.
- No retry after an ambiguous timeout where the server-side TR may still be pending.
- Night futures OpenAPI+ callback for A016C000 remains UNSUPPORTED / NOT GUARANTEED per Kiwoom's official reply. Do not add FID/subscription/relogin/restart work for that session.
- Credentials, tokens, account identifiers, raw private market payloads and local databases stay out of GitHub.

## 3. Three execution stages

### Stage 1 — Shared Adapter and Consumer path normalization

**Goal:** Prove a consistent live runtime identity and a complete Gateway-owned delivery path to the shared Consumer API, without changing the shared runtime lifecycle.

Scope:
1. Correlate the same-time Adapter UI, Adapter `/status`, process identity, executable SHA, HTTP.sys/request-queue attachment and localhost port.
2. Distinguish connection, subscription registration, raw callback, parsed event and Consumer ingestion. Adapter UI READY or `RealtimeRegistered=true` alone is not callback proof.
3. Check Consumer health/capabilities/diagnostics and KOSPI/KOSDAQ snapshots using the existing bounded acceptance packet only when separately authorized.
4. Establish the exact Consumer imported source revision and configured capture/poller/DB/cursor arguments from existing read-only evidence; do not start/restart or reconfigure Consumer.
5. If the evidence shows a consumer-side failure, repair only the Gateway-owned shared Consumer API path. Consumer-project persistence and analysis readiness remain child-project responsibilities.

**Acceptance evidence:**
- Same-run Adapter process/port/queue identity and status snapshot.
- Raw callback count/time and event identity evidence for a supported product/session.
- Consumer source SHA and configuration identity.
- Allowlisted HTTP response statuses plus KOSPI and KOSDAQ snapshot existence/completeness/timestamp evidence.
- No secret, credentials or raw private payload stored in GitHub.

**Stop/hold conditions:**
- Adapter identity mismatch, ambiguous session, unhealthy shared state, protected window, active competing TR, endpoint unavailable, unexpected response, stale/missing snapshot, or inability to establish the exact running source.
- Do not launch another Adapter, restart/relogin, enable capture, or mutate DB/config to make the test pass.

**Related work:** Issue #22, PR #71, PR #74, and existing bounded Consumer acceptance packet.

### Stage 2 — Data semantics, freshness and futures-history continuity

**Goal:** Prove timestamp semantics and bounded history response completeness without weakening fail-closed gates.

Scope A — market source-time/freshness:
1. Obtain authoritative Kiwoom field-level semantics for `ka20001` and `ka10051`, including field name, what time it represents, date/time composition, timezone, precision and update cadence.
2. Keep source timestamp distinct from local `received_at`; do not relabel `tm_n`, `cntr_tm`, `base_dt`, capture time or another TR's timestamp as source_time without official evidence.
3. Keep the existing 300-second all-market freshness threshold unchanged. If a required source timestamp is not provided, record the gate NOT_PROVEN and keep the relevant data fail-closed. Any different policy requires a separate approved design decision.

Scope B — OPT50011 / OPT50029 history:
1. Reuse Gateway PR #24 and Futures PR #25 offline evidence; do not repeat exact-head tests without source change or a specific failure.
2. Under a separately authorized, controlled live acceptance, prove actual continuation pages and terminal `sPrevNext=0` for both TRs.
3. Verify page order, row/count contract, bounded page/row limits, duplicate handling and target bar/quote identity.
4. Verify request identity binding (request name + TR code + screen) and late-callback quarantine against the actual deployed OCX.
5. Verify Futures Collector consumption/acceptance in the owning AI-Futures-Trading-Master repository. Gateway does not take ownership of its scheduler, runner, strategy or artifacts.

**Acceptance evidence:**
- Official Kiwoom source-time contract or explicit documented absence.
- Freshness-gate result that preserves the 300-second ceiling and fails closed where semantics are missing.
- Actual bounded page-by-page evidence for both TRs, terminal markers, order/count and callback identity.
- Collector acceptance evidence from the owning repository.

**Stop/hold conditions:**
- No official source-time semantics: market freshness gate remains NOT_PROVEN.
- Competing TR, uncertain active request, protected window, timeout/ambiguous pending callback, page/count overflow, duplicate/misordered rows, identity mismatch or missing terminal marker: stop; do not retry blindly.
- No live TR from an exploratory endpoint call. The existing probe route executes both TRs and is not a discovery endpoint.

**Related work:** Issue #22, Issue #23, Gateway PR #24, Futures Master PR #25 and PR #71.

### Stage 3 — Cross-project operational acceptance

**Goal:** Verify that the shared Gateway service is stable and safely consumable by both downstream projects.

Scope:
1. Confirm one Adapter lifecycle owner and reusable-session policy.
2. Verify Gateway health/diagnostics, callback/event continuity and Consumer API health after Stages 1–2.
3. Verify each child project consumes the intended normalized data contract and independently applies its own persistence, freshness, quality and readiness rules.
4. Verify controlled diagnosis/recovery decision path using existing Ops scripts; only perform a lifecycle action when the policy and explicit approval allow it.
5. Confirm the safety invariants and preserve all sanitized evidence and handoff references.

**Acceptance evidence:**
- Single Adapter/process identity; localhost-only transport.
- Shared session, callback and event sequence continuity evidence.
- Consumer API and child-project conformance/acceptance evidence.
- Recovery preflight and post-recovery verification evidence, if recovery was actually needed; do not cause an artificial restart for the test.
- `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.

**Final gate:**
- Stage 1 PASS.
- Stage 2 market and futures gates either PASS, or their documented unsupported/missing inputs remain explicitly unavailable and excluded from readiness. Do not claim full integrated readiness while a required gate is NOT_PROVEN.
- Stage 3 PASS.
- No open severity-1 operational defect affecting the supported, in-scope daytime products.
- Issue #22/#23 and paired consumer acceptance records updated with exact evidence and no unsupported closure claims.

## 4. Current baseline at plan creation

As of 2026-11-05, based on existing GitHub records:

| Area | Current evidence | Disposition |
|---|---|---|
| Architecture and v0.1 contract | Frozen project documentation | FROZEN / preserve |
| REST↔HTS value comparison | 2026-11-04 paired observation for ka20001/ka10051 values | PASS for values only |
| ka20001/ka10051 source_time | Official samples do not establish required observation-time semantics | UNVERIFIED |
| All-market 300-second freshness | Cannot be proven from received_at or cross-TR inference | NOT_PROVEN |
| Consumer market delivery | Health/capabilities 200, historical diagnostics and snapshots 404; running source revision not proven | PARTIAL / INCOMPLETE |
| Adapter UI/API state | Same-time screenshots show READY UI vs NOT_CONNECTED API | INCONSISTENT / NOT_PROVEN |
| Night-futures callback | Official Kiwoom support response says not supported/not guaranteed | CLOSED AS OUT-OF-SCOPE; no code workaround |
| OPT50011/OPT50029 continuation | Exact-head Windows x86 publish and runtime-free self-test passed | OFFLINE PASS; deployed OCX acceptance NOT RUN |
| Futures Collector | Focused suite 18 passed at recorded implementation head | OFFLINE PASS; live history acceptance pending |
| Cross-project operation | Existing shadow/ops records exist, but current issue gates remain open | NOT ACCEPTED |

This table is a point-in-time handoff, not a live runtime health assertion.

## 5. Repository work organization

- This document is the single execution index for the three-stage normalization effort.
- Keep detailed implementation and existing evidence in their current Issues/PRs. Do not copy large historical logs or create replacement checklists.
- Stage status is updated only with dated evidence links, exact source refs/SHAs and explicit PASS / PARTIAL / NOT_PROVEN / BLOCKED disposition.
- Keep issue ownership clear: Gateway PRs contain shared-infrastructure work; Futures and Market Master PRs contain their own consumer-specific work.
- Keep existing documentation PRs Draft/Open/Unmerged until reviewed. This plan creates no merge or promotion instruction.
- Do not declare the project normal until all mandatory gates for the intended supported runtime scope are proven.

## 6. Change log

- 2026-11-05: Consolidated the five previously identified normalization work areas into three sequential acceptance stages. No code, configuration, frozen contract, runtime, database, scheduler, process, Adapter or Consumer setting changed.
