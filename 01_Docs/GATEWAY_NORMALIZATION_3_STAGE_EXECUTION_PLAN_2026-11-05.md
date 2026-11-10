# Minimum Operational Gateway Completion Plan

Date: 2026-11-10 (KST)
Status: ACTIVE WORKING PLAN — narrow scope
Repository: cje2142/AI-Kiwoom-Gateway
Base Main: 8f06d39a14a193ab9265caaa127bddc88b7a1715
Plan branch: docs/gateway-normalization-3-stage-plan-20261105
Supersedes: the previous three-stage normalization sequence for the immediate completion objective only.
Historical records remain in Issue #22 / #23 / #82 and existing PRs; they are not deleted.

## 1. Single project goal

Complete the **minimum real-use integrated Kiwoom Gateway** on the existing Windows PC and repository.

The required outcome is that OpenAPI+ real-time data and REST read-only market data can both be obtained in the same Gateway operating environment, while remaining isolated in separate processes where appropriate, and that the existing Consumer can receive both data paths.

This is one operational product with process isolation, not two newly created Gateway projects.

Do not expand this goal into Source-Time research, Futures history continuation, strategy, dashboard, scheduler, watchdog, or long-duration platform work.

## 2. Claude diagnosis — adopted as the working diagnosis, not an unproven fact

The independent Claude review identified implementation/wiring gaps rather than evidence of a Kiwoom API-to-API conflict:

1. The Consumer does not call Kiwoom REST directly. It reads persisted REST Raw captures from SQLite through an optional read-only poller.
2. The default ops_config_v0.1.json sets consumer.market_capture.enabled=false and leaves the database path, max age and cursor unset. With that configuration, Consumer REST Snapshot ingestion is not active.
3. start_gateway.ps1 starts the OpenAPI+ Adapter and Consumer, forwards the optional market-capture arguments only when configured, and then records REST credential presence. It does not itself execute a REST market-data request.
4. A separate REST capture path already exists: capture_market_snapshot_production_readonly.py uses the existing OAuth issuer, REST collector, HTTP transport and SQLite writer. run_rest_shadow_series.ps1 starts that tool in a separate Python process for each probe.
5. run_combined_production_shadow.ps1 can run REST shadow probes and OpenAPI+ shadow observation concurrently as separate processes. This proves an orchestration path exists; it does not prove that the resulting REST captures are delivered to the Consumer.
6. run_rest_shadow_series.ps1 currently assigns a separate SQLite database to each probe. That is not automatically the same stable DB path that the Consumer poller reads.
7. restart_consumer.ps1 on Main does not pass the optional market-capture arguments or set the Core PYTHONPATH, unlike start_gateway.ps1. Existing Draft PR #76 supplies this parity fix; its exact-head SafeOffline evidence is 3 focused tests passed. Reuse that work; do not duplicate it.

**Current diagnosis:** the clearest evidenced issue is a broken/incomplete REST acquisition → persistent Raw DB → Consumer ingestion operating path and inconsistent Consumer start/restart configuration. There is no evidence that OpenAPI+ OCX and REST HTTP inherently conflict. This does not rule out an undiscovered runtime conflict, but that is not the current leading explanation.

## 3. Target operating layout — reuse existing components

~~~
One Windows PC / one AI-Kiwoom-Gateway operations boundary
|
+-- OpenAPI+ Adapter process (existing C# x86 / OCX)
|     - manual login
|     - localhost 127.0.0.1:18765
|     - real-time callback/event buffer
|
+-- REST read-only capture process (existing Python collector/tool)
|     - separate process from OCX
|     - existing OAuth issuer + HTTP transport
|     - writes to one explicitly selected Raw SQLite DB
|
+-- Consumer API process (existing Python Consumer)
      - localhost 127.0.0.1:18766
      - existing OpenAPI+ bridges read Adapter API
      - existing SQLite poller reads the same REST Raw DB read-only
      - exposes the existing Consumer Snapshot/diagnostic API
~~~

Keep one repository, one operational owner and the existing safety model. Process separation is intentional isolation of OCX and REST execution; it is not a redesign or a second repository.

## 4. Minimum work only

### Work 1 — preserve existing Consumer configuration across start and reconnect

- Reuse Draft PR #76 (fix: preserve opt-in market capture on Consumer reconnect).
- It forwards the same configured market-capture DB, max-age, start-after-sequence and poll interval arguments as the normal start path, and restores the Core source path for the child process.
- Existing focused validation: PowerShell AST parse PASS; test_controlled_gateway_action.py 3 passed at exact PR #76 HEAD a77ca97c2cbd8a9cd571c02147ac29508d5cf7f7.
- Do not recreate the fix or rerun the unchanged test bundle. PR #76 remains Draft/Open/Unmerged under the repository's no-merge rule.

### Work 2 — connect the existing REST capture output to the existing Consumer

- Use the existing REST capture tool and existing Raw SQLite schema/writer. Do not create a new REST client, OAuth system, DB schema, API service or Gateway repository.
- Select one explicit Raw DB path for the operational capture and configure the Consumer poller to read that exact same file in read-only mode.
- Provide the Consumer's required --market-capture-db, --market-capture-max-age-sec, --market-capture-start-after-sequence and optional --market-capture-poll-sec values through the existing configuration/start path.
- Do not guess a DB path, cursor, max-age or poll interval. Reuse an already-approved operational value where available; otherwise record only the missing configuration value and stop before live operation.
- Do not use the per-probe DBs produced by the REST shadow-series runner as if they were a shared Consumer database. The shadow runner remains a separate diagnostic path, not the basic data-delivery path.

### Work 3 — one bounded end-to-end acceptance

Use existing components once; do not create a new harness or repeat previous broad tests.

Acceptance requires all of the following in the same operating window:
1. Existing OpenAPI+ Adapter remains connected and registered; where the market is open, its real-time sequence/callback advances.
2. Existing REST capture tool completes its allowlisted read-only requests and persists the required records to the configured Raw DB.
3. Consumer is running with the exact same DB path and explicit cursor/max-age arguments.
4. Consumer market-ingest diagnostics show the poller enabled and the required KOSPI/KOSDAQ Snapshot endpoints return their expected data.
5. Adapter and Consumer remain healthy while the REST capture runs; no second OCX/Adapter is launched and no process lifecycle workaround is used.

A REST OAuth token success, a six-record DB persistence result by itself, an Adapter READY state by itself, an HTTP 200 health response, or an offline test is not end-to-end acceptance.

If the bounded acceptance fails, fix only the first failing link in this chain. Do not add adjacent projects or new workstreams.

## 5. Current evidence and exact outstanding items

| Item | Current evidence | Disposition |
|---|---|---|
| OpenAPI+ Adapter | Existing C# x86/OCX implementation; historical READY/PRODUCTION/Connected evidence; actual market-time callback is not proven by the 10/9 record | Implemented; live state must be observed in the final acceptance window |
| REST collector | Existing OAuth/HTTP collector and one-shot read-only capture tool; 2026-11-10 BWU-17 persisted six allowlisted KOSPI/KOSDAQ records | Collector path exists; standalone capture persistence is proven for that run |
| REST-to-Consumer link | Consumer has a read-only SQLite poller; default config is disabled and DB path/cursor/max-age are unset | Not operationally wired by default |
| Start/reconnect parity | Main start_gateway.ps1 forwards configured poller arguments; Main restart_consumer.ps1 omits them | Targeted correction already exists in PR #76; not merged/applied |
| Concurrent orchestration | Existing run_combined_production_shadow.ps1 starts REST series and OpenAPI+ observation separately | Existing concurrent shadow path; not proof of Consumer ingestion |
| Integrated real-use acceptance | No same-window evidence proves Adapter + REST capture + Consumer delivery together | NOT PROVEN |

## 6. Explicitly deferred — not part of this completion target

The following work is retained historically but must not block minimum Gateway operation:

- ALL_MARKETS_FRESH_INPUT_GATE / provider Source-Time semantics / 300-second freshness research (Issue #82). Keep existing fail-closed behavior; do not alter the threshold or infer timestamps.
- OPT50011/OPT50029 live continuation and Futures Collector acceptance (Issue #23 / PR #24 and Futures PR #25).
- Cross-project Stage 3 operational hardening, watchdog, recurring scheduler, automatic recovery, and long-duration shadow campaigns.
- PR #77 bridge opt-out, PR #78 Raw metadata, PR #80 Snapshot schema changes except where a concrete minimum-path failure demonstrates they are required. Do not bundle them automatically.

These items are not cancelled; they are outside the minimum operational Gateway completion scope.

## 7. Non-negotiable safety and repository rules

- No GitHub Actions.
- No direct Main update, PR merge, PR retarget, deployment, or branch cleanup.
- Keep OpenAPI+ manual login, one Adapter/OCX owner, localhost-only listeners.
- Keep read_only=true, execution_enabled=false, orders_authorized=false.
- No order/account/transaction execution path.
- No credentials, tokens, account identifiers, raw private payloads, or local DB content in GitHub.
- No live REST capture, OAuth/provider request, Consumer lifecycle action, DB/config/cursor change, or process start/stop unless covered by the applicable explicit operation authorization.
- Preserve existing worktrees, local logs, databases and evidence.
- Do not repeat completed investigations or unchanged test bundles.

## 8. Completion definition

**Minimum operational integrated Gateway = PASS only when the bounded same-window acceptance in Work 3 passes.**

Until then the truthful status remains PARTIAL / NOT PROVEN. Documentation, code presence, historical isolated captures and offline tests do not change that status.

## 9. Historical source references

- Issue #22 — REST capture, Consumer ingestion, BWU-17/BWU-19 evidence and historical operating observations.
- Issue #82 — Source-Time/Freshness investigation, deferred from this target.
- Issue #23, Gateway PR #24 and Futures PR #25 — Futures history continuation, deferred from this target.
- PR #76 — existing Consumer reconnect configuration parity correction.
- PR #77 — optional OpenAPI bridge isolation switch; not required automatically.
- PR #67 — existing 2026-11-10 one-shot capture evidence.
