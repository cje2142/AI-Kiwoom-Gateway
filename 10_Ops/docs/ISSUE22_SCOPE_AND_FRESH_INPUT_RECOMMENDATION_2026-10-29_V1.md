# Issue #22 — Recommended bounded scope and fresh-input plan
Date: 2026-10-29 KST
Repository: cje2142/AI-Kiwoom-Gateway
Tracking branch: docs/issue22-stepwise-plan-20261026
Status: RECOMMENDATION RECORDED; LIVE CAPTURE NOT EXECUTED

## 1. Decision recommendation

Proceed in two strictly separate stages:

A. **Bounded source-input acquisition:** one run of the existing `09_Validation/tools/capture_market_snapshot_production_readonly.py` against the configured Kiwoom production read-only endpoints, producing one new Raw SQLite DB and manifest in a disposable, isolated candidate checkout. This script requires the explicit `--ack-read-only-production` flag and reads `KIWOOM_APP_KEY` / `KIWOOM_APP_SECRET` only from the process environment. It requests only `ka90005`, `ka20001`, and `ka10051` for each of KOSPI and KOSDAQ (six captures total), keeps execution disabled, and sets `direct_runtime_auto_promotion=false`.

B. **Separate Consumer/runtime validation:** not included in stage A. Do not start/restart or reconfigure a Consumer, change ports, enable official capture configuration, or promote captured rows automatically. That requires a separately bounded run/acceptance step.

The canonical checkout `D:\\chatgpr\\AI-Kiwoom-Gateway` and its pre-existing modified/untracked state must remain untouched. Use a new isolated temporary checkout pinned to candidate HEAD `448a83c698b6a4da117aee67a7e5f867aaf7c2ee`, and preserve all output artifacts.

## 2. Recommended values

| Setting / control | Recommended value | Reason / guard |
|---|---:|---|
| Maximum market-data age | `300.0` seconds | Immutable project ceiling; never use 600 seconds or any value above 300. |
| Capture poll interval for any later Consumer trial | `1.0` second | Matches the existing default/config value; it polls the local Raw DB, not the provider. Do not change official config in the capture stage. |
| Initial `start_after_sequence` | `0` only for a newly created empty DB from this one capture run | The sequence allocator starts at sequence 1 for a new DB. This consumes only rows from that fresh DB and avoids silently skipping them. Never use 0 against an existing/historical DB; never infer a cursor from a historical database. |
| Input DB path | Script-generated run-scoped path under `runtime_data/validation/market_snapshot_production_<UTC timestamp>/raw.sqlite3` in the isolated checkout | No reuse/overwrite of historical Raw DB candidates. Keep the matching manifest beside it. |
| Acquisition size | Six captures: 3 approved read-only endpoints × 2 markets | Smallest existing production-capture tool scope for both markets. No retry loop or continuous collector. |
| Provider access | Environment-only credentials; one explicit acknowledged run | No secrets in command history, GitHub, manifests, or chat. Do not print environment variable values. |
| KRX source-time validation window | Run during a normal regular session, recommended 09:05–09:10 KST on a confirmed trading day | At the time of this plan, 2026-10-29 16:44 KST, the KRX regular session (09:00–15:30) had ended. A new receipt timestamp after market close does not by itself prove fresh source data. |

## 3. Acceptance rules for the captured input

Do not mark input valid merely because the script exits zero or all rows have a recent `received_at`.

Require all of the following before proceeding:

1. Manifest status is `MARKET_SNAPSHOT_PRODUCTION_CAPTURE_PASS`; exactly six captures are present, all have status `PERSISTED`, and all endpoint payload summaries have `return_code=0`.
2. Captures cover each of `KOSPI` and `KOSDAQ` for `ka90005`, `ka20001`, and `ka10051`. Preserve the manifest, DB, run timestamp, and hashes.
3. The source timestamp/quality assessment is reported separately from receipt time. Any endpoint with missing/untrusted `source_time` remains explicitly receipt-time-only / UNVERIFIED; do not promote it to decision-eligible based on receipt age alone.
4. Every field used for a freshness claim satisfies the unchanged 300-second policy at validation time. Future, naive, missing, malformed, or stale source timestamps fail closed.
5. No automatic runtime promotion, Consumer process lifecycle action, official configuration edit, trade execution, or order authorization change occurs during this capture stage.

A successful capture can provide a fresh, auditable Raw input, but it does **not** by itself prove KOSPI/KOSDAQ snapshots are served by a Consumer, make receipt-only components decision-eligible, or prove the live 404 root cause is resolved.

## 4. Current execution blocker and status

The authenticated Desktop Commander device was read and reported **Offline** (last seen 359 hours ago) when this plan was prepared. Consequently, no capture, credential access, local filesystem write, database operation, or process action has been executed from this session. The production capture was not attempted from this environment.

Next executable local batch must be run on the owner's Windows workstation when the device is available and during a confirmed KRX trading session. It must use the isolated checkout described above; do not run from or clean the canonical checkout. Preserve stdout/stderr and the generated manifest. If credentials are absent, the market is closed/holiday, any endpoint fails, a manifest is incomplete, or source timestamps do not meet policy, stop without retrying, widening endpoint scope, or lowering the 300-second ceiling.

## 5. Protected invariants

- No GitHub Actions.
- No `main` edits.
- Do not edit/merge/retarget PR #56 or PR #57.
- Keep PR #61 Draft / Open / Unmerged.
- Keep official `consumer.market_capture.enabled=false` until a separately reviewed runtime plan authorizes otherwise.
- Keep `execution_enabled=false` and `orders_authorized=false`.
- Do not reuse historical/stale Raw DB files or guess a starting cursor.
- Keep Issue #22 open until runtime identity, fresh event intake, both market snapshots, freshness/completeness, and diagnostic acceptance evidence are demonstrated.

## 6. Source pins used for this recommendation

- Freshness specification: `10_Ops/docs/ISSUE22_MARKET_FRESHNESS_HARDENING_SPEC_2026-10-29_V1.md`, blob `94862a8191019f0e88a159492fdca07f9c5f3bf7`.
- Official operations config on `main`: `10_Ops/config/ops_config_v0.1.json`, blob `b285cd9077bd4435a627eb8cdad07ad77c58c061` (capture disabled, empty DB path, null max age/cursor, poll interval 1.0).
- Launch guard on `main`: `10_Ops/scripts/start_gateway.ps1`, blob `d893c63218ecd51630cbb39309f53653a7a3dbe5`.
- Read-only production capture tool on `main`: `09_Validation/tools/capture_market_snapshot_production_readonly.py`, blob `b1f66e1f205e44cf61e81b898c67b99e44efb71e`.
- Candidate Consumer runner: `09_Validation/tools/run_consumer_api.py` at candidate HEAD `448a83c698b6a4da117aee67a7e5f867aaf7c2ee`, blob `aed1bc97c24d982cfb47e908e54a66a60b393447`.
- Sequence allocator on `main`: blob `39403ff4595801af48bfeaaadbcc4ad4f76d18dc` (new store starts at sequence 1).
- KRX regular trading session: 09:00–15:30 KST, official exchange page: https://regulation.krx.co.kr/contents/RGL/03/03010100/RGL03010100T1.jsp.
