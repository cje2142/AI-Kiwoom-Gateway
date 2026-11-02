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


## Stage E — ka20001 / ka10051 source-time contract audit (2026-11-02)

### Exact reviewed source pins

- Review base: PR #68 tested HEAD `1a65acbd910d0d5e8a4dff2b8b3b3313ef42adbc`.
- `normalizer/ka20001.py` blob `648e3664ef36529e5a0dbc5d33a87fadff363f65`.
- `normalizer/ka10051.py` blob `8ae3b2e13115fed4c5246a971987b3e2ca721371`.
- `collectors/rest/ka20001.py` blob `d903a82a3b6dddcd7292fbe82a777380ecee2a04`.
- `collectors/rest/ka10051.py` blob `897fea4f6a36c5564b42bf50521ed18579614fb1`.
- Comparator `normalizer/ka90005.py` blob `aaf546947f7458c119d0e882c291b64eb7940ca6`.

### Findings

1. **ka20001:** the normalizer consumes market code, sector code, index values, turnover/volume and breadth counts. It explicitly emits `source_time=None` and `source_time_quality=MISSING`. The request builder supplies only `mrkt_tp` and `inds_cd`. No response date/time field is parsed or retained by the reviewed implementation.
2. **ka10051:** the normalizer consumes aggregate/sector investor net-flow values and request context (`mrkt_tp`, `amt_qty_tp`, optional `base_dt`, and `stex_tp`). It explicitly emits `source_time=None` and `source_time_quality=MISSING`. The optional `base_dt` is a request parameter, not proof of the response's observation/capture time; it must not be promoted to source_time.
3. **ka90005 comparator:** its `cntr_tm` is an explicit response row time and the request context contains a date. The current normalizer derives an Asia/Seoul timestamp as `DERIVED_DATE`; this endpoint-specific behavior cannot be copied to ka20001/ka10051 without equivalent source fields and a reviewed semantic contract.
4. Repository code search for timestamp/date/time response-field definitions for these two endpoints returned no indexed matches. The fetched normalizer/request-builder source is the positive evidence for this audit; this search result alone is not proof of an official API-wide absence.
5. No official Kiwoom response specification artifact establishing a source timestamp for either endpoint was present in the reviewed files. Consequently, the defensible conclusion is **NO VERIFIED SOURCE-TIME FIELD IN THE CURRENT REVIEWED CONTRACT**, not a claim that the provider can never expose one.

### Decision and scope

**PASS_LIMITED — source-contract audit complete; implementation intentionally not changed.** Do not synthesize source_time from `received_at`, `normalized_at`, `capture_completed_at`, request `base_dt`, or the system clock. Do not change the 300-second ceiling, quality gate, or readiness semantics.

To change this status, first obtain the authoritative Kiwoom endpoint specification or a provider response artifact that explicitly identifies a timestamp field and defines its semantic meaning (observation time vs. request date vs. publication time), timezone, precision, market scope, and update cadence. Then perform a separately reviewed contract change with negative tests for missing, malformed, future, and stale values. Until then, ka20001/ka10051 remain UNVERIFIED and the aggregate Fresh Input Gate remains NOT_PROVEN.

No code, tests, local files, runtime, endpoint, DB, provider/OAuth, capture, Adapter, or Consumer operation was performed in Stage E.

### Updated remaining stages

- **Stage 7 / BWU-19:** still NOT_RUN / BLOCKED; a new separately approved capture and explicit isolated Consumer authorization are still required. The current source-time gap means BWU-19 can establish only ingestion/display diagnostics, not full decision eligibility.
- **Stage 8 / BWU-20:** not ready; requires per-market end-to-end evidence after Stage 7 and a resolved/accepted source-time contract for every mandatory input.
- Issue #22 remains OPEN; Production Recovery remains **NOT PROVEN**.


## Stage F — official Kiwoom sample-source corroboration (2026-11-02)

### Official source reviewed

Repository: `Kiwoom-Securities/Kiwoom-REST-API` (Kiwoom Securities' official public REST API client/sample repository, linked from the official Kiwoom REST API portal).

- `examples/국내주식/업종/get_domestic_sector_price.py` — API `ka20001`, official repository file blob `bf8efe30b078baa8bb1eaca0111de6337ae60f5e`.
- `examples/국내주식/업종/get_domestic_sector_investor_net_buy.py` — API `ka10051`, official repository file blob `339eb721a8e788d8fc3f980111d09569efb8e166`.

### Findings

1. **ka20001:** the official sample maps `inds_cur_prc_tm` to time-series rows with `tm_n`, current index, change, rate, volume and accumulated volume. Its summary field allowlist includes current index, change, rate, turnover/volume, breadth counts, open/high/low and 52-week values/dates. Its request body contains only `mrkt_tp` and `inds_cd`. No explicit source observation timestamp is defined or consumed by this sample.
2. **ka10051:** the official sample maps `inds_netprps` to sector/investor net-buy values (securities, insurance, investment trust, bank, pension, individual, foreign, nation, institution, etc.). Its request body contains `mrkt_tp`, `amt_qty_tp`, `stex_tp`, and optional `base_dt`. The sample does not define a response observation timestamp. `base_dt` remains a request-side reference date, not a proven observation/capture timestamp.
3. These are official Kiwoom sample clients and provide useful corroboration of the currently exposed fields. They are **not a complete authoritative response-schema/field-semantics specification**: sample field mappings can omit response fields. Therefore this review does not prove that Kiwoom never exposes a timestamp for either endpoint.
4. The official Kiwoom REST API portal advertises a downloadable JSON API specification, but the complete downloadable schema artifact and its exact version/content were not obtained and reviewed in this stage.

### Decision

**PASS_LIMITED — official sample-source corroboration only; authoritative timestamp semantics remain UNVERIFIED.**

The Stage E conclusion remains unchanged: **NO VERIFIED SOURCE-TIME FIELD IN THE CURRENT REVIEWED CONTRACT**. Keep `ka20001` and `ka10051` source-time quality MISSING/UNVERIFIED; do not synthesize from `received_at`, `normalized_at`, `capture_completed_at`, `base_dt`, or system time. Do not change the 300-second ceiling, readiness, or decision-eligibility policy.

A future contract change requires the actual official JSON schema or a provider response artifact plus explicit field semantics: observation vs request date/publication time, timezone, precision, market scope, and update cadence. Until then, no normalizer or collector code change is justified.

No API call, provider/OAuth request, capture, Consumer/Adapter operation, DB access, local file operation, test, Actions, main change, merge, retarget, or Issue closure was performed in Stage F.

### Updated remaining stages

- **Stage 7 / BWU-19:** NOT_RUN / BLOCKED. Requires a new separately approved one-shot capture, BWU-18 review of that exact fresh run, and separate explicit isolated Consumer authorization. With the current source-time gap, this can at most establish ingestion/display diagnostics; full decision eligibility remains NOT_PROVEN.
- **Stage 8 / BWU-20:** NOT_READY. Requires Stage 7 evidence and verified/accepted source-time contracts for all mandatory inputs.
- **Stage 9 / Production Recovery closure:** NOT_READY. Requires all mandatory per-market gates to pass and separate operator authorization for any production operation.
- Issue #22 remains OPEN; Production Recovery remains **NOT PROVEN**.


## Stage G — BWU-17 recapture preflight / authorization readiness (2026-11-02)

### Scope

This stage determines whether the next fresh-input capture may be started. It does not execute the capture and does not grant runtime authorization.

### Preflight result

**BLOCKED — no current, unconsumed operator authorization for a new capture is present in the reviewed project record.**

- The only confirmed BWU-17 production capture approval was scoped to 2026-11-02 10:00–10:10 KST and was consumed by the successful one-shot run beginning 10:01:52 KST.
- PR #67's 09:30–11:00 KST guard is a code-level admissible window, not an operator approval and cannot be reused as one.
- The existing capture is older than the 300-second freshness ceiling and cannot be reused as BWU-19 input.
- A future capture requires a new explicit approval with a new KRX regular-session date/time window, exact run scope, and no retry. The capture's six-request allowlist remains KOSPI/KOSDAQ × ka90005/ka20001/ka10051.
- Capture approval does not authorize Consumer launch, endpoint probes, DB inspection, Adapter lifecycle, Provider/OAuth beyond the capture harness's separately described operation, or any order/account action.

### Required authorization record before execution

The operator must explicitly authorize all of the following in a fresh request:
1. Exact KRX trading date and local KST start/end window contained within the reviewed harness guard (09:30–11:00 KST), with confirmation that the market is in a regular session.
2. One-shot BWU-17 capture only, exact six market/endpoint requests, no retries, and the intended isolated checkout/branch/commit.
3. New unique run-scoped evidence output location and dedicated capture DB/output artifacts; no reuse of the historical RunRoot.
4. Confirmation that the required credentials are already available through the approved local environment without exposing their values in chat/logs.
5. Stop conditions: any preflight failure, protected checkpoint overlap, credential/config issue, nonzero return code, incomplete manifest, or unexpected request means stop and preserve evidence; do not retry.

After the capture, run BWU-18 offline against only that exact new RunRoot. BWU-19 still requires its own independent approval naming the exact Consumer SHA, fresh DB input, unused loopback port, explicit cursor, maximum duration/watchdog, allowed GET endpoints, and teardown.

### Disposition

**No capture, OAuth/provider request, Consumer/Adapter operation, endpoint query, DB access, local command, or test was run in Stage G.** No new local command is issued before the exact authorization exists. This is a deliberate safety boundary, not a completed production capture.

### Remaining major stages

- **Stage 7A / new BWU-17 capture:** BLOCKED pending the separate one-shot authorization above.
- **Stage 7B / BWU-18 review:** NOT_RUN; must consume only the exact new capture bundle.
- **Stage 7C / BWU-19 isolated Consumer acceptance:** NOT_RUN / BLOCKED pending 7A, 7B, candidate pinning, and its own separate runtime authorization.
- **Stage 8 / BWU-20:** NOT_READY until Stage 7 evidence exists and all mandatory source-time contracts are verified/accepted.
- **Stage 9 / Production Recovery closure:** NOT_READY; Issue #22 remains OPEN and Production Recovery remains **NOT PROVEN**.
