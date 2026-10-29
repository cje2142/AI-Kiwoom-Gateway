# Issue #22 — Single-owner evidence ledger (2026-10-29 KST)

Repository: cje2142/AI-Kiwoom-Gateway  
Tracking branch: docs/issue22-stepwise-plan-20261026  
Purpose: consolidate the evidence needed for the next technical decision without requiring nonexistent project personnel. This ledger is not runtime authorization.

## Evidence classification
- **STATIC**: source/spec/PR metadata inspected on GitHub.
- **OFFLINE**: tests against pinned candidate/source using synthetic or offline fixtures.
- **HISTORICAL**: prior saved logs or operator reports for an earlier point in time.
- **LIVE**: current observed runtime evidence tied to a verified loaded source/config. No LIVE evidence sufficient to prove recovery is currently recorded.

## Ledger

| Claim / decision field | Existing evidence reference | Class | Status | Explicit unknown / next proof | New permission needed? |
|---|---|---|---|---|---|
| Historical KOSPI/KOSDAQ snapshot endpoints returned 404 while health returned 200 | Issue #22 body, historical Oct 15–23 log summary | HISTORICAL | SUPPORTED as historical report | Original full logs/raw per-event evidence are not all preserved in the reviewed checkpoint | No, for reviewing existing records |
| Historical diagnostics endpoint returned 404 on Oct 22/23 | Issue #22 body | HISTORICAL | SUPPORTED as historical report | Loaded process source SHA at that time remains unknown | No, for existing records |
| Canonical local checkout differed from GitHub main at recorded inspection | Issue #22 body | HISTORICAL | SUPPORTED for that inspection | Does not establish present local state; do not reinspect under Option C | Yes, to inspect locally under current restrictions |
| PR #56 source candidate | PR #56, head `ed7ea78b59f5dcc1bf8aac8559140b5f275d2192`, base `2ddd5350c58adc72b7f4c9b637426890649746d6` | STATIC | REVIEWED CANDIDATE ONLY | Not proof that live Consumer loaded that SHA | No, for GitHub metadata |
| PR #56 offline grouped tests | PR #56 comment #6392215819 | OFFLINE | PASS: 142 passed, 1 warning; exit 0 | Offline/synthetic only; no live probe | No, result already recorded; no rerun needed |
| Live Consumer source/runtime identity | Issue #22 and R1 review docs | LIVE | BLOCKED / UNKNOWN | Need an evidence-safe identity method only if later live observation is separately authorized | Yes |
| Current Consumer process/listener state | Prior bounded preflight recorded no listener on port 18766; Issue #22 body | HISTORICAL | OBSERVED AT LAST PREFLIGHT ONLY | Not current; do not probe/start service under Option C | Yes |
| Root cause of historical 404 | Issue #22 and freshness spec F5 | INFERENCE / UNKNOWN | NOT PROVEN | Need compatible runtime identity and retained observation; 404 alone is symptom only | Yes, for live observation |
| Freshness max-age capped at 300 seconds in reviewed candidate | [Freshness hardening spec](ISSUE22_MARKET_FRESHNESS_HARDENING_SPEC_2026-10-29_V1.md), reviewed blob refs therein | STATIC | GAP IDENTIFIED | Implement and test max-age cap at CLI and poller constructor after change scope approved | Yes, for code changes/tests under current Option C |
| Receipt age proves source-data age | Freshness spec F2, market REST quality basis | STATIC | NOT SUPPORTED | ka20001/ka10051 may lack source_time; define and test degraded/fallback policy | Yes, for code changes/tests |
| Cached snapshot expires after 300 seconds at serve/readiness boundary | Freshness spec F3 | STATIC | GAP IDENTIFIED | Implement expiry semantics and offline boundary tests after scope approval | Yes, for code changes/tests |
| PARTIAL vs COMPLETE semantics | Freshness spec F4; builder blob `b0d32ff64dca7aa66aca9fe8c12aa4baadf5bcc8` | STATIC | DEFINED: 1–2 components PARTIAL; all 3 COMPLETE | Preserve while implementing freshness changes | No, static review; yes for implementation |
| Live READ_ONLY / execution/order flags / capture status | Chat answers 7/11 said unverified; current docs state project requirements | CHAT STATEMENT + STATIC REQUIREMENT | NOT VERIFIED FOR LIVE ENVIRONMENT | Keep required constraints; do not claim actual application in live environment | Yes, for any runtime/config observation |
| Official Raw DB path and cursor | BWU-05/ledger and I-11 request | UNKNOWN | BLOCKED / not supplied | Do not guess a production path, cursor, or copy data | Yes |
| Cadence against 300-second freshness ceiling | Historical/current docs: 600 sec incompatible; 240 sec proposal unapproved | STATIC | DECISION UNRESOLVED | Need source timing and request budget evidence; keep max 300s unchanged; do not choose cadence by assumption | Yes, for live operating policy |
| Root cause of `events_rejected=198` | Issue #22 body and handoff | HISTORICAL | UNEXPLAINED | Original per-event evidence absent from reviewed records | No, to preserve as unexplained; yes for new runtime observation |
| External owner / separate independent reviewer | Project owner statement in current conversation; correction record | USER STATEMENT | NOT APPLICABLE to current stated staffing model | No separate personnel identified; never fabricate owner attestation/reviewer. Mark independent review unavailable unless one becomes genuinely available | No |
| Project-owner statement and authority | Current conversation; correction record commit `3b69709d458d8430e3adfc150c34356cdec243ab` | CHAT STATEMENT / GITHUB RECORD | RECORDED, not independent proof of production environment control | Use for project scope/coordination only; not environment access authorization | No |

## Current decision
1. External-owner interview is stopped and not applicable to the stated single-owner staffing model.
2. Existing PR #56 offline evidence stands; do not rerun its test bundle absent source/ref change.
3. Static review found a minimum freshness-hardening scope; source code is unchanged.
4. Under current Option C, source/config edits, local tests, HTTP/API/OAuth, DB, process/runtime and service operations remain not authorized.
5. Issue #22 remains OPEN. Live source identity, root cause, and recovery remain NOT PROVEN.

## Next major stage — proposal only, requires a separate scope decision
Minimum technical patch against a named feature branch, based on the existing freshness spec:
- enforce immutable max-age ceiling 300 seconds at runner CLI and direct poller constructor;
- define explicit timestamp/age policy, including absent/malformed/naive/future timestamps and source-time degradation;
- enforce snapshot expiry at snapshot-serving and readiness boundaries;
- preserve PARTIAL/COMPLETE contract and existing execution/capture safety flags;
- add focused offline tests for 300/301/600-second limits, time boundaries, stale cache expiry, degraded source-time behavior, partial/complete states, and read-only/execution flags.

No implementation or test run is authorized by this ledger. After scope is separately approved, do one bounded source-change stage on an isolated feature branch and one grouped offline validation pass; preserve all logs and do not use GitHub Actions, edit main, merge PRs, operate live services, call providers, or access DB contents.

Canonical local checkout to preserve: `D:\\chatgpr\\AI-Kiwoom-Gateway`.


## Candidate-pinned technical revalidation — 2026-10-29 KST

The exact PR #56 candidate HEAD `ed7ea78b59f5dcc1bf8aac8559140b5f275d2192` was statically rechecked because some blobs differ from the documentation tracking branch used by the original freshness spec.

- Runner blob `1f21c3fdd3b7a06c6107735dc4db6ef73c79d9fd`: CLI at lines 63–66 checks missing/<=0 only; it does not reject non-finite or >300 values.
- Poller blob `5510201e83815672999e4f905dcc7bc91c3840ee`: direct constructor already rejects non-finite/non-positive and >300 values. Preserve this existing guard.
- Runtime blob `3a465708e51d8586d307a6a15bedbc652188a9db`: market snapshot cache read has no age expiry.
- API blob `445e3a8497667eb5e1ef4d1f90170f500f452930`: snapshot route returns 404 if the runtime snapshot is None.
- Readiness blob `b8c5ae1a3b712a12662222c09bab36013456d247`: no independent elapsed-age expiry.
- Builder blob `b0d32ff64dca7aa66aca9fe8c12aa4baadf5bcc8`: latest component clock sets snapshot_time; PARTIAL/COMPLETE semantics are one/two versus all three components.
- Test blob `66c1cdcc847cf4deca670e45b6e399bf50051de4`: no explicit 300/301/600/NaN/Infinity max-age regression cases.

### Static 404 path
The candidate runner only creates/starts the market capture poller when `--market-capture-db` is set; stock/futures bridges start separately and do not supply market snapshot events. The API returns 404 when runtime market_snapshot is None. Issue #22's historical configuration note says official capture configuration was disabled with no configured DB path. The leading source-level explanation is therefore **missing/unconfigured market ingestion**, not an age check causing the 404.

Status: STRONG STATIC ROOT-CAUSE CANDIDATE — LIVE CAUSE NOT PROVEN. Exact loaded runtime SHA/effective config at the historical 404 time is unknown. Do not guess a Raw DB path or cursor, start the poller, enable capture, or make live observations under current restrictions.

### Next smallest technical gate
- Identify the intended existing Raw capture input and intended launch configuration from already documented, non-secret project artifacts. Current reviewed records do not supply a usable approved path/cursor.
- Candidate source hardening: add finite/positive/<=300 CLI check; keep the already-existing poller constructor cap; add boundary tests; then add age-expiry behavior and tests at snapshot-serving/readiness boundaries.
- Source edits, local tests, HTTP/API/OAuth, DB, service, runtime, and capture operations remain outside the current static-only scope unless separately authorized.


## Config-to-launcher static confirmation — 2026-10-29 KST

A further read-only source trace connected the candidate configuration to the runner arguments:

- `10_Ops/config/ops_config_v0.1.json`, blob `b285cd9077bd4435a627eb8cdad07ad77c58c061`: `consumer.market_capture.enabled=false`, `database_relative_path=""`, `max_age_sec=null`, and `start_after_sequence=null`.
- `10_Ops/scripts/start_gateway.ps1`, blob `d893c63218ecd51630cbb39309f53653a7a3dbe5`: the script only appends `--market-capture-db`, max-age, cursor, and poll interval arguments when `consumer.market_capture.enabled` is true. If enabled, it requires a non-empty repository-relative DB path that exists, a positive max age, a non-negative cursor, and poll interval >=0.2 seconds.
- Candidate runner `09_Validation/tools/run_consumer_api.py`, blob `1f21c3fdd3b7a06c6107735dc4db6ef73c79d9fd`: poller only exists/starts if `--market-capture-db` is passed.
- API `consumer/app.py`, blob `445e3a8497667eb5e1ef4d1f90170f500f452930`: market snapshot route returns 404 for an absent runtime snapshot.

### Updated confidence
This cross-file configuration-to-launcher trace makes **disabled/unconfigured market ingestion the strongest static explanation** for absent market snapshots in the reviewed candidate/config set. It is stronger than inferring from the API response alone. It still does not prove the effective configuration or loaded source of the exact historical live process. The user-provided historical process report identified local HEAD `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`; that old checkout lacked the market poller wiring. The loaded Python modules and effective config were not proven, so the live historical root cause remains NOT PROVEN, with the static root-cause candidate HIGH CONFIDENCE.

### Current remaining dependency
The intended existing Raw capture DB path and starting cursor are not recorded in the reviewed artifacts; config currently has them blank/null. Do not enable the setting with guessed values. Under the user's explicit Option C decision, do not inspect/modify the local checkout, execute local tests, configure the DB, start/restart Consumer, invoke APIs, or enable capture. The next action that can change the live diagnosis is a user-supplied non-secret existing-input reference or an explicit change from Option C to a separately scoped engineering/operation mode; until then, keep the static diagnosis recorded and do not fabricate recovery.


## Existing Raw DB candidate and prior audit adjudication (2026-10-29 KST)

The Issue #22 historical comments contain an existing candidate path; therefore the precise finding is **candidate path exists in prior records, but no fresh, approved operational input/cursor is available**.

- Metadata-only candidate from comment #6431140086: `D:\\chatgpr\\Issue22-BoundedProductionCapture-REUSE-v4-20261026-094952-77dd746f\\raw.sqlite3`; recorded size 196,608 bytes, created 2026-10-26 00:49:55.1169474Z, last written 2026-10-26 00:49:58.0890270Z. Metadata alone did not establish contents/freshness/cursor.
- The earlier candidate from comment #6398221317 was `D:\\chatgpr\\AI-Kiwoom-Gateway-Issue22-ProductionCapture-20261025-134419-204\\raw.sqlite3`; recorded size 253,952 bytes, last written 2026-10-25 13:44:22 local.
- A read-only audit result in comment #6431434837 reported six raw rows, payload integrity 6/6 PASS, normalization 4 PASS / 2 FAIL (both ka90005), four normalized events, and exit code 12. Subsequent bounded normalization retest records for only the two ka90005 rows report 2/2 normalization PASS and 94 normalized events, but do not change the freshness result.
- The historical audit records all six `received_at` age estimates at about 88,482 seconds (~24.6 hours), already far above the unchanged 300-second limit; four ka20001/ka10051 emitted events had missing source_time / DEGRADED quality. The two-row normalization retest was a normalization-only result, not fresh input, recovery, or permission to poll.
- These old capture outputs are stale for the current 300-second freshness policy. A stale Raw DB cannot be presumed to restore current market snapshots, and no cursor should be inferred from its highest sequence. The exact intended starting cursor remains unapproved.
- The currently reviewed config blob `b285cd9077bd4435a627eb8cdad07ad77c58c061` has capture disabled, blank database path, null max age, and null cursor. The launcher only passes poller arguments when enabled.

### Corrected next dependency
The missing artifact is not merely a filename: it is a **fresh (<=300-second compliant) approved market-capture input/run with explicit provenance and start cursor**, or an explicitly designed/approved alternate market-ingress source. Current Option C forbids making a new capture, activating the poller, checking local/DB state, running local tests or live API/runtime operations. Therefore this source-availability gate remains BLOCKED under Option C. Keep the existing old DB paths as historical evidence only; do not copy, reopen, or repurpose them.
