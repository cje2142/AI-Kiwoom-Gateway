# Issue #22 — BWU-19 Isolated Consumer Acceptance Checklist (2026-10-30)

## Status

**Stage D — OFFLINE SOURCE REVIEW COMPLETE; no Consumer was launched and no endpoint was queried.**

Stage C remains complete as checklist design only. Stage D records the source-level isolation and freshness constraints below; it is not runtime acceptance or execution authorization.

This checklist is for a future isolated acceptance run only. It is not authorization to operate the shared Gateway, Adapter, Consumer, Provider/OAuth, or production databases.

## Preconditions — all mandatory

1. A new BWU-17 one-shot capture must complete in its own separately approved time window, with an exact six-capture manifest and a new run-scoped evidence bundle. The historical 2026-11-02 capture was separately approved for 10:00–10:10 KST and actually started at 10:01:52 KST (RunRoot: `runtime_data/validation/issue22_bwu17_20261102/evidence/AI-KG-Issue22-FreshInput-Harness-20261102T010153Z-39b11464`). PR #67's harness guard allows 09:30–11:00 KST, but that wider code window does not expand the one-shot operator approval. The historical RunRoot is now older than the 300-second freshness ceiling and MUST NOT be reused for a new BWU-19 runtime attempt.
2. BWU-18 must review that new bundle only. Record the verifier result separately for each market and endpoint. Do not substitute received_at for source_time. Under current contracts ka20001/ka10051 are UNVERIFIED, so do not describe a full six-input Fresh Input Gate as passed.
3. The isolated Consumer candidate must be pinned to an exact reviewed commit and clean isolated clone. Record commit, base, allowed file list, Python environment, config hash and test evidence.
4. A separate explicit user authorization must cover the precise Consumer execution, DB input path, bind/port, duration, allowed endpoints and teardown. Existing BWU-17 capture authorization does not authorize Consumer execution or HTTP probes.
5. The approved input must be a new, dedicated run-scoped DB. Do not use canonical runtime DB, existing/partial/stale historical DB, or any shared production DB.
6. Check that selected bind address is loopback only. Confirm the port is unused; if occupied, stop without terminating/reusing the process. Do not change firewall/network exposure.
7. Confirm Gateway global invariants: READ_ONLY, execution_enabled=false, orders_authorized=false, auto-promotion disabled, manual login policy unchanged, max freshness 300 seconds.
8. Confirm no overlapping protected downstream checkpoint or lifecycle maintenance window. Do not restart shared Adapter/OpenAPI+ or perform relogin.

## Isolation and execution controls

- Run only from a new isolated checkout/worktree at a pinned exact SHA. Never run from canonical `D:\chatgpr\AI-Kiwoom-Gateway`.
- Use dedicated local loopback port and temporary process scope. No shared service registration, scheduled task, auto-start, or permanent environment change.
- Pass only the approved new run-scoped DB path, explicit non-negative starting cursor, and reviewed max-age/poll arguments. Do not infer a cursor from old rows or silently start at zero for a non-empty DB.
- Input DB access by the Consumer poller must remain read-only. The validation harness/verifier must retain original DB hash before and after the run; hash mismatch is a stop/fail condition and requires investigation, not repair.
- No Provider/OAuth, TR calls, account/order/amend/cancel endpoints, auto-promotion, external bind, or Adapter lifecycle.
- Preserve stdout/stderr, process identity, timestamps, config hash, exact command argument names (but never credentials), endpoint response metadata and run manifest.

## Acceptance gates — evaluate each KOSPI and KOSDAQ independently

### Gate A — runtime identity and safety
- Exact expected Consumer candidate commit and config hash are present.
- Localhost-only bind and dedicated unused port confirmed.
- READ_ONLY true; execution_enabled false; orders_authorized false; auto-promotion false.
- No Adapter restart, OpenAPI+ login, Provider/OAuth, account/order operation.

### Gate B — poller and ingestion
- Market-capture poller is explicitly present and reports enabled for this isolated run.
- Ingest diagnostics show the selected DB path identifier (path redacted or normalized), explicit cursor, max age, poll interval, and no sensitive values.
- Each of the three event types is traced to the corresponding approved capture lineage:
  - `PROGRAM_FLOW` from `ka90005`
  - `MARKET_INDEX_BREADTH` from `ka20001`
  - `MARKET_INVESTOR_FLOW` from `ka10051`
- Market keys are exactly KOSPI/KOSDAQ; gate_action and data_quality are retained; store_sequence lineage is visible.
- No inference from futures callback counts, generic /health, or advertised capabilities.

### Gate C — Snapshot and component completeness
- `GET /v1/markets/KOSPI/snapshot` and `GET /v1/markets/KOSDAQ/snapshot` each return the expected response.
- Each snapshot identifies its own market; no cross-market contamination.
- All required event components are present. Readiness lists no missing or BLOCKed required event.
- Expected completeness is checked using the actual component contract; a partial snapshot is not silently counted COMPLETE.
- Bundles and WebSocket delivery (only if separately included in authorization) must agree with REST snapshot generation/market identity.

### Gate D — freshness / decision eligibility
- Read freshness status, reason, age, and decision-eligible fields/headers from the exact pinned candidate contract.
- Source-time age must not exceed the unchanged 300-second maximum.
- RECEIVED_AT_ONLY, MISSING, future, invalid, stale, or otherwise UNVERIFIED source time is display-only / not decision-eligible.
- Current source contracts for ka20001/ka10051 produce MISSING source time. Unless a formally reviewed upstream time contract is implemented and separately accepted, any output dependent on these inputs must remain NOT_PROVEN / not decision-eligible even if a snapshot is displayed.
- A successful API HTTP status is not freshness proof. A fresh received_at is not source-time proof.

### Gate E — stability and stop conditions
- Observe only within the separately authorized bounded duration.
- Capture repeated snapshot generations and store_sequence progress only if expressly included in the approval; do not create a polling loop outside the bounded plan.
- Stop on any unexpected endpoint, non-loopback binding, process/port conflict, DB hash change, missing/mismatched lineage, out-of-order sequence, credential/log exposure, unexpected network request, or safety flag change.
- No automatic retry/restart. Preserve evidence and diagnose before requesting a new authorization.

## Required final result vocabulary

Per market and aggregate:
- `PASS`: all expressly required criteria supported by preserved evidence.
- `FAIL`: a required criterion demonstrably failed.
- `UNVERIFIED`: required source evidence or trustworthy timestamp unavailable.
- `NOT_RUN`: no authorized attempt was made.
- `NOT_PROVEN`: the overall end-to-end claim is unsupported or blocked by an upstream UNVERIFIED gate.

Never convert a per-market failure into a warning-only state. Never call operational recovery complete while any mandatory gate remains UNVERIFIED, NOT_RUN, or FAIL.

## Evidence packet

Preserve:
- authorization reference and exact scope;
- official session/time gate evidence;
- exact repo/commit/base and clean status;
- isolated config hash with secrets removed;
- DB file hash before/after (no DB content dump);
- Consumer PID/executable/command provenance with secret-safe redaction;
- poller diagnostics and exact cursor;
- REST snapshot status and allowlisted metadata for each market;
- readiness/quality/component status and source/receipt timestamp provenance;
- per-market/aggregate acceptance table;
- stdout/stderr, timestamps, exit codes, stop reason;
- evidence root and immutable file hashes.

## Stage C disposition

**PASS — checklist design only.** The checklist deliberately separates runtime liveness, market ingestion, Snapshot completeness, freshness/decision eligibility, and end-to-end acceptance. It preserves the shared-runtime ownership boundary: no downstream project or isolated Consumer test may restart/relogin the shared Adapter/OpenAPI+ session.

No code, tests, local files, DB, service, endpoint, PR, branch, or main ref changed during Stage C. Stage D will consolidate Stage A–C results into the handoff record and cross-link them from Issue #22.

## Stage D — offline source review (2026-11-02)

### Exact source review pins

- PR #66 Consumer launch-argument helper HEAD: `e0f5802682e25ce080706d45b3a021317b31cbb1`; base: `8f28edbe50c90967b96509d30870c8da91bb0a00`.
- Consumer runner: `09_Validation/tools/run_consumer_api.py`, blob `aed1bc97c24d982cfb47e908e54a66a60b393447`. The runner blob is identical at PR #66 HEAD and its base; PR #66 changes the Ops launch-argument builder, not the runner implementation.
- Reviewed source files also include `10_Ops/scripts/start_gateway.ps1`, `10_Ops/scripts/restart_consumer.ps1`, `10_Ops/scripts/Ops.Common.ps1`, `04_Core/src/ai_kiwoom_gateway/consumer/market_rest_bridge.py`, `consumer/app.py`, `consumer/market_freshness.py`, and the market quality evaluators, all read at PR #66 HEAD.

### Source-level findings

1. Do NOT use `start_gateway.ps1` for this isolated Consumer test. The script can start the Adapter when `adapter.enabled=true`, may request login, starts the Consumer, and invokes gateway status. The current Ops config has Adapter enabled and login-on-start enabled.
2. Do NOT use `restart_consumer.ps1`. It requires the shared Adapter to be READY/PRODUCTION/realtime-registered and can stop an existing managed Consumer before starting another one. That lifecycle is outside BWU-19 isolation.
3. The direct runner supports `--bind`, `--port`, `--market-capture-db`, `--market-capture-max-age-sec`, `--market-capture-start-after-sequence`, and `--market-capture-poll-sec`. The market poller remains independently started when a DB is supplied. Include `--disable-openapi-bridges` so the stock/futures bridge tasks that poll the Adapter are not started; source inspection confirms this flag does not disable the market-capture poller. This interaction is source-reviewed, not runtime-tested.
4. The runner has no built-in duration limit. Any future run must use a separately authorized external process watchdog with a fixed maximum duration and deterministic teardown. Do not leave a Consumer process running after the authorized window.
5. `SQLiteMarketCapturePoller` opens the input SQLite database with `mode=ro` and `PRAGMA query_only=ON`, requires an explicit non-negative starting cursor, and caps the age parameter at 300 seconds. Its runtime freshness gate is explicitly `RECEIVED_AT_AGE_ONLY`; that is not a substitute for source-time verification.
6. The current quality contract is intentionally fail-closed:
   - `ka90005` is evaluated as `PENDING_DIRECT_RUNTIME` with `runtime_freshness_verified=false`, so its component is at most PARTIAL/DEGRADED in this path.
   - `ka20001` and `ka10051` are evaluated as SPEC_VERIFIED but explicitly have no source_time; their quality remains PARTIAL/DEGRADED.
   - `assess_market_snapshot` returns UNVERIFIED / `SOURCE_TIMESTAMP_UNAVAILABLE` and `decision_eligible=false` when component source timestamps are missing.
   - Therefore BWU-19 may test ingestion and diagnostic/display behavior, but it cannot prove the full six-input fresh-source gate or make the affected market snapshot decision-eligible under the current contracts. Do not loosen the 300-second rule or substitute received_at.

### Stage D disposition

**PASS_LIMITED — offline source review only.** The direct-run isolation approach and its limits are identified. No local test, Consumer launch, API request, Adapter operation, database access, new capture, or runtime acceptance was performed.

BWU-19 runtime status remains **NOT_RUN / BLOCKED** until all of the following exist: (a) a new capture with currently fresh source evidence, (b) completed BWU-18 review for that exact run, and (c) separate explicit approval naming the Consumer SHA, run-scoped DB path, dedicated unused loopback port, explicit cursor, bounded duration/watchdog, exact allowed GET endpoints, and teardown. The approval must not authorize Adapter lifecycle or any Provider/OAuth/TR/account/order operation.

### Next major stages

- **Stage 7 / BWU-19:** after the above preconditions, run one isolated Consumer acceptance and preserve per-market Gate A–E evidence. Because ka20001/ka10051 source_time is currently MISSING, overall source freshness remains NOT_PROVEN unless a separately reviewed upstream source-time contract changes.
- **Stage 8 / BWU-20:** not ready; requires successful per-market end-to-end evidence after Stage 7.
- Issue #22 remains OPEN; Production Recovery remains **NOT PROVEN**.
