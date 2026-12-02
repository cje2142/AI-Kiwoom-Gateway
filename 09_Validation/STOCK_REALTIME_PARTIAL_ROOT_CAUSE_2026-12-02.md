# Stock Realtime PARTIAL / DEGRADED Root-Cause Investigation — 2026-12-02

Status: SOURCE-LEVEL CAUSES CONFIRMED / NEW OCX-HTTP CONTRACT NOT YET PROVEN

## Executive finding

Live operator observations on 2026-12-02 confirm that Adapter raw stock trade/orderbook events for 005930 and 000660 reach the existing Consumer and produce snapshots and microstructure features. Both symbols nevertheless report TRADE_PRINT and ORDERBOOK_SNAPSHOT as PARTIAL / DEGRADED while continuity is CONTIGUOUS.

The source review confirms that the quality result is expected under the current policy. This is not evidence that the real-time subscription is absent or that Consumer snapshot generation is broken.

## 1. Confirmed source-level cause: source verification cap

File: 04_Core/src/ai_kiwoom_gateway/consumer/openapi_stock_bridge.py

The Bridge maps:
- STOCK_TRADE_RAW -> 0B -> TRADE_PRINT
- STOCK_ORDERBOOK_RAW -> 0D -> ORDERBOOK_SNAPSHOT

For both normalizers it explicitly passes source_verification="PENDING_DIRECT_RUNTIME".

The file documents why: actual ingress is Kiwoom OpenAPI+ OCX callback -> local Windows Adapter HTTP queue, while the frozen v0.1 normalizers still emit historical KIWOOM_REST / WEBSOCKET identifiers. The code intentionally does not silently rewrite canonical fields pending a versioned source-channel/transport contract.

File: 04_Core/src/ai_kiwoom_gateway/quality/realtime_common.py

_VERIFICATION_CAP maps:
- DIRECT_RUNTIME -> VERIFIED
- PENDING_DIRECT_RUNTIME -> PARTIAL

The final acceptance condition requires direct_ok, normalization.status == OK, no unverified fields, and acceptable continuity. Therefore valid normalized 0B/0D events remain PARTIAL / DEGRADED under the Bridge's present verification input.

## 2. Additional 0D normalization condition

File: 04_Core/src/ai_kiwoom_gateway/normalizer/realtime_0d.py

The normalizer requires FID 21 and a usable level 1 ask/bid. It records missing depth/optional FIDs. normalization.status is OK only when all ten levels are represented; otherwise it is PARTIAL. Missing depth is not fabricated as zero.

This is an additional possible quality contributor for an individual 0D event. The current operator-provided Consumer quality response does not expose normalization.missing_fields or all normalizer metadata, so actual 0D depth completeness at 2026-12-02 10:35 KST is NOT PROVEN from that response alone.

## 3. Reusable prior evidence and its boundary

Existing Main document:
09_Validation/REALTIME_0B0D_PRODUCTION_DIRECT_RUNTIME_2026-09-28.md
Blob: 4f1f53e15d0a0f92f1f2c067cf13a3b6a09c21fd

Recorded evidence:
- Production read-only 005930: 23 x 0B trades and 10 x 0D orderbooks.
- 0B price-sign checks and 0D 10-level absolute-price ordering passed.
- Cross-feed top-of-book agreement: 23/23.
- Normalizer/DQ replay: 33 VERIFIED / 33 ACCEPT using source_verification=DIRECT_RUNTIME and CONTIGUOUS.
- Continuity claim limited to transport/reconnect continuity; no provider sequence completeness claim.
- Automatic promotion false; execution/orders disabled.

Reuse decision:
- Reuse this historical evidence for 0B/0D field semantics, direction-prefix stock price signs, native units, normalizer behavior and transport-only continuity interpretation.
- Do NOT treat it as proof of the newer OCX -> Adapter local HTTP ingress contract.
- Do NOT remove PENDING_DIRECT_RUNTIME or relabel the current Adapter HTTP path as the historical REST/WebSocket path.

## 4. Existing bridge-diagnostic work — PR #163

PR: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/163
Current recorded HEAD: dffc7bb04cca043f59a0607c898c6ddecc1ad1c0
State: Draft / Open / Unmerged.

The PR adds GET /v1/diagnostics/stock-bridge, which reads the existing Bridge instance's counters without polling or changing state, and correlates:
- Bridge cursor / ingested / rejected / errors / malformed / blocked state / continuity
- Consumer generation and snapshot_generation
- snapshot_present and latest quality event metadata

Interpretation limits are explicit: Bridge cursor is not a durable DB cursor, store_sequence is not proof of physical DB identity, generation means ingest attempts, and snapshot_generation means publication.

Recorded exact-HEAD Windows offline validation at dffc7bb...: 17 passed, one dependency deprecation warning. This is offline/synthetic evidence only.

Previous single bounded diagnostic GET on the isolated PR Consumer PID 7640 (2026-12-01) reported cursor=236893, ingested=78615, rejected=0, errors=0, malformed=0, snapshots present for both symbols, but continuity RESET_REQUIRED and quality PARTIAL/DEGRADED. That was a separate historical runtime instance; do not transfer its counters to the current PID 5392.

A separate bounded GET-only source diagnostic sampled 200 Adapter events and found latest sampled 0B/0D events structurally normalized OK, with no missing/invalid FIDs and full 0D depth in those samples. Their quality remained capped by PENDING_DIRECT_RUNTIME. This was a bounded sample, not a guarantee about every event or all historical continuity.

## 5. Current runtime observations (operator-provided, 2026-12-02)

At approximately 10:35:36 KST:
- 005930 and 000660 both had stock snapshots.
- TRADE_PRINT and ORDERBOOK_SNAPSHOT rows existed for each.
- data_quality=PARTIAL and gate_action=DEGRADED for both rows.
- continuity_status=CONTIGUOUS.
- Snapshot and microstructure features were populated.
- Execution remained disabled.

This confirms Adapter-to-Consumer delivery and in-memory snapshot construction at the time of the supplied response. It does not prove imported module byte identity for Consumer PID 5392, source contract acceptance, all 0D depth completeness, or physical DB identity.

## 6. Runtime source identity is not proven

PR #163 comments record that current Consumer PID 5392 launches the canonical checkout Runner, but the canonical checkout is dirty and hybrid:
- Bridge blob matches Main and PR #163.
- quality/realtime_common.py blob matches Main and PR #163.
- runtime.py, app.py and runner blobs match neither Main nor PR #163 at the recorded reconciliation.
- Process imported module paths / in-memory module bytes were not observed.

PR #165 separately adds read-only startup source identity reporting and has exact-HEAD Windows tests recorded at f99901194ab08224c6de8e6b4287e29a7389dace (5 passed). It does not prove historical PID 5392 memory identity and is not deployed to the running Consumer.

## 7. Required next work — minimum order

1. Do not repeat previously completed bounded live event scans or the PR #163 diagnostic GET for the same process instance.
2. Reconcile the current canonical checkout's local source hashes against Main and PR #163, preserving its dirty/untracked files. Do not infer loaded memory identity from disk hashes.
3. Use a versioned offline contract design for the new ingress identity:
   - upstream: KIWOOM_OPENAPI_PLUS_OCX
   - ingress: WINDOWS_ADAPTER_LOCAL_HTTP
   - retain source endpoint 0B/0D and existing FID semantics
   - define transport/channel identifiers and continuity scope explicitly
   - no changes to frozen v0.1 canonical fields without reviewed versioning.
4. Reuse the 2026-09-28 0B/0D semantic evidence; add only the minimal synthetic tests for the proposed versioned ingress contract and quality cap behavior.
5. Determine whether 0D missing-depth is a real operating contributor only from an already-retained bounded sample or from a separately authorized, bounded observation. The current Consumer quality API does not reveal normalization missing_fields.
6. Keep source verification pending until the new OCX/HTTP contract and provenance evidence are reviewed. Do not reset Bridge continuity or change replay policy based on assumptions.
7. Only then prepare a small isolated PR and exact-HEAD Windows validation. Any Consumer source transition or diagnostic GET requires separate operation-specific approval and a cutover plan that preserves existing startup configuration.

## 8. Safety and scope

- No main modification, PR merge, PR promotion, GitHub Actions, deployment or branch cleanup.
- No Adapter/Consumer lifecycle action, login, subscription change or replay/reset.
- No REST/OAuth/TR/provider request, credential operation, DB/SQLite/WAL/SHM access, or order execution.
- Preserve canonical checkout dirty state, prior worktrees, backups, logs and artifacts.
- READ_ONLY=true; execution_enabled=false; orders_authorized=false.
