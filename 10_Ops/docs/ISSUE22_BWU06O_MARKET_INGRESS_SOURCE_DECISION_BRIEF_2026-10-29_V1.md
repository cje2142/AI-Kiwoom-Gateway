# Issue #22 — BWU-06O Market-Ingress Source Decision Brief V1

Date: 2026-10-29 KST  
Repository: `cje2142/AI-Kiwoom-Gateway`  
Tracking branch: `docs/issue22-stepwise-plan-20261026`  
Canonical local path: `D:\\chatgpr\\AI-Kiwoom-Gateway`  
Issue #22: **OPEN**  
Status: **DECISION BRIEF COMPLETE; NO SOURCE/OPERATIONS CHANGE AUTHORIZED**

## 1. Decision to make

The new Gateway screenshot establishes that the later diagnostic reported OpenAPI connected, realtime registered, callback count 5, and execution disabled. It does not establish that the Consumer receives and accepts the three market-aggregate event types required to build KOSPI/KOSDAQ snapshots.

The static trace in BWU-06N established that the current tracked default OpenAPI stock/futures bridges do not emit those market-aggregate event types. The tracked code has a separate optional persisted-capture ingestion path. The next decision is therefore which source path, if any, can be supported by admissible evidence without guessing values or violating the existing safety restrictions.

## 2. Evidence baseline (tracked source, not live-runtime proof)

- Runner `09_Validation/tools/run_consumer_api.py`, blob `1f21c3fdd3b7a06c6107735dc4db6ef73c79d9fd`: creates stock/futures bridges by default; creates the SQLite market-capture poller only if `--market-capture-db` is supplied with an explicit positive `--market-capture-max-age-sec` and non-negative `--market-capture-start-after-sequence`.
- ConsumerRuntime `consumer/runtime.py`, blob `fcd6b4dd2fbf9c11fd30b98f6bc1efdb8ef6cd2a`: market aggregate event types are `PROGRAM_FLOW`, `MARKET_INDEX_BREADTH`, and `MARKET_INVESTOR_FLOW`.
- Market bridge `consumer/market_rest_bridge.py`, blob `4114662d8a9710a722aff8b6dbc66c7225c17495`: maps persisted capture endpoints `ka90005`, `ka20001`, and `ka10051` to those event types.
- Consumer API `consumer/app.py`, blob `6d482b1fe43884927aecf9c3c7a4b2647ba5d7d1`: snapshot route returns 404 when no in-memory market snapshot exists.
- BWU-06L screenshot evidence: OpenAPI connected / registered realtime callbacks, but `raw_market_stream_exposed=false`, `feature_usage_class=RESEARCH`; no KOSPI/KOSDAQ snapshot or accepted-market-event evidence was shown.

The source refs above identify the reviewed tracking-branch files only. They do not identify the exact files/modules/configuration loaded by the local runtime.

## 3. Options and recommendation

### Option A — use an already-existing persisted Raw capture source

**Only viable if independent evidence establishes the exact existing source and scope.**

Required before consideration:
- Exact environment classification and source provenance; no guessed database path.
- Evidence that the exact existing DB is authorized for metadata-only, read-only inspection; no DB content read, copy, dump, migration, or write.
- Explicit non-negative start cursor with sequence provenance; no implicit historical backfill.
- Explicit positive maximum input age, timestamp/`received_at` semantics, and evidence the full behavior stays within the immutable 300-second freshness ceiling.
- Approved operating window/calendar, request/OAuth/error budgets, stop behavior, monitoring/retention owner, and reviewer/date.

Current status: **BLOCKED** — no approved real path, cursor, max-age, or complete timestamp/budget decision is recorded. No local command or DB access is authorized.

### Option B — design a direct Adapter-to-Consumer market-event bridge

The tracked default stock/futures bridge contracts do not emit the three required market-aggregate types. A direct route would therefore be a new source/contract design and likely a code/release change, not a configuration-only assumption.

Required before consideration:
- Separate design explaining event semantics, source endpoints/fields, market mapping, timestamp/source-time quality, sequence continuity, freshness and fail-closed behavior.
- Frozen-contract compatibility review, targeted offline tests, source/release pinning, and exact rollout/rollback scope.
- Separate joint approval for any source, configuration, build, or process lifecycle change.

Current status: **NOT DESIGNED / NOT AUTHORIZED**. Do not create a PR, modify source, or activate a bridge under this decision brief.

### Option C — preserve the block and avoid operational changes

Keep the current running configuration untouched; do not query HTTP, inspect DB contents, interrogate processes, start/restart services, enable capture, or patch source to manufacture evidence. Continue only GitHub-only work that does not repeat completed diagnostics.

Effect: safest under current restrictions, but it does not fix the missing snapshots. The runtime/source and market-ingress gates remain blocked until the missing provenance and scope decisions are available.

**Project-manager recommendation: Option C now.** Option A may be reconsidered only when a real source path/provenance, cursor, freshness semantics and complete policy evidence are provided. Option B should be a separate later engineering proposal only if Option A cannot be supported and a source change is explicitly approved.

## 4. Joint-decision record

- Recommended value: **C — preserve current restrictions; do not perform local/runtime/DB/HTTP operations now.**
- Rationale: A lacks the real path/cursor/timestamp evidence; B is an unimplemented source-contract change with live rollout risk; no current option supports an evidence-backed execution safely.
- Decision status at creation: **RECOMMENDED — NOT YET APPROVED BY USER**.
- Any later approval must name the exact option and scope. General “continue the project” instruction is not an override of the existing operation prohibitions.

## 5. Current gates

- BWU-06N static bridge trace: **COMPLETE**.
- BWU-06O source-decision brief: **COMPLETE; recommendation pending joint decision**.
- I-11: **B — DEFER SOURCE ACCESS**.
- E1 source/runtime identity: **BLOCKED / UNKNOWN**.
- Market aggregate delivery/acceptance and snapshot freshness/completeness: **NOT PROVEN**.
- Consumer snapshot 404 root cause and recovery: **NOT PROVEN**.
- BWU-07: **BLOCKED**.
- BWU-08: **NOT READY**.
- Issue #22: **OPEN**.

## 6. Guardrails and local-work disposition

This is documentation only. No local command, process/runtime inspection, HTTP/provider/OAuth request, DB access, config/source change, lifecycle action, capture activation, or test execution was performed.

Keep all current restrictions: no GitHub Actions; no `main` or PR mutation/merge; no extra HTTP/provider/OAuth (five-GET allowance is consumed); no DB contents/copy/dump; no process memory/handles/debugger or process/service lifecycle; no local writes or configuration changes. Preserve P1–P10, `READ_ONLY`, `execution_enabled=false`, `orders_authorized=false`, capture disabled, and the 300-second maximum freshness ceiling. Canonical path remains `D:\\chatgpr\\AI-Kiwoom-Gateway`.

No local batch is prepared because no source path, cursor, max-age, or scope authorization is approved. If a future option receives explicit joint approval, group the entire permitted operation into one stage-specific PowerShell batch and verify results before proceeding.
