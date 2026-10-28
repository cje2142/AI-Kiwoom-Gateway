# Issue #22 — BWU-06 Minimum Evidence / Recovery Design (2026-10-28 KST, V1)

Repository: `cje2142/AI-Kiwoom-Gateway`  
Tracking branch: `docs/issue22-stepwise-plan-20261026`  
Canonical local path: `D:\\chatgpr\\AI-Kiwoom-Gateway`  
Issue #22: **OPEN**  
Status: **DESIGN COMPLETE; E1 BLOCKED / UNKNOWN; RECOVERY NOT PROVEN**

## 1. Purpose and scope

Define the smallest evidence path that could resolve the current source-identity gap without repeating the consumed five-GET observation, reading database contents, bypassing file locks, attaching a debugger, inspecting process memory/handles, or changing the running process/configuration.

This document is a GitHub-only design record. It does not authorize local collection, code changes, process lifecycle actions, HTTP requests, database access, or capture activation.

## 2. Evidence basis

The operator read the existing BWU-05G-R report only. The report SHA-256 was re-read and matched:

`AB63746B9F8405703923E3E8424D77B76D4E0FED53AFC811648F3DCB5AEC7E24`

Recorded outcome:
- `PARTIAL_WITH_RECORDED_ERRORS`; issue count 4; nine inventory entries; Git metadata status `PASS`.
- PID record, ops config, consumer runner/app and two ops scripts had SHA-256 values recorded.
- Startup stdout/stderr metadata and bounded log scans passed, but both hash operations failed with `WriteErrorException`; no log hashes were recorded.
- The fixed inventory could not find/see the `MARKET_REST_BRIDGE` path.
- The bounded identity-marker table returned no rows.
- The report's returned row view does not explicitly map all four issues to particular rows; do not guess that mapping.

Known process record from prior evidence: PID 4116; recorded start `2026-10-28T08:37:30.5997923+00:00`. The five-GET observation showed diagnostics 404 and KOSPI/KOSDAQ snapshot 404. That one-time authorization is consumed.

## 3. Decision — current process identity cannot be proven from the returned evidence

The report establishes hashes for several on-disk files at inspection time, but it does not attest which code modules were already loaded by PID 4116 at process start, nor bind the exact active configuration to that process start. A launcher hash and current disk hashes cannot substitute for loaded-module identity.

The stdout/stderr scans found no identity marker in the bounded scanned material; because log hashing failed and the scan was bounded, this is not proof that no suitable evidence exists elsewhere. Similarly, `MARKET_REST_BRIDGE=NOT_FOUND_OR_NOT_VISIBLE` does not prove the module was absent from the running process.

**E1 SOURCE IDENTITY remains BLOCKED / UNKNOWN.** No root cause or recovery PASS may be claimed from this evidence.

## 4. Minimum decision path

### Path A — use already-retained, contemporaneous evidence first

A single bounded, read-only inventory may search only for pre-existing startup/deployment identity artifacts in the already-approved project/runtime evidence locations. It must not re-run BWU-05G-R, retry the locked-log hash, alter file-sharing modes, or inspect process internals.

A candidate retained artifact is sufficient for E1 review only if it binds all of the following to the same process start:
1. PID and process-start timestamp.
2. Immutable source/release revision (or equivalent reproducible release identity), including the relevant consumer app/runner and market bridge implementation.
3. Effective configuration identity/hash and explicit safe settings: read-only, execution disabled, order authorization disabled, and capture state.
4. Evidence timestamp/provenance showing the record was produced at deployment/startup, not inferred later from the current checkout.
5. Integrity evidence for the identity record and any referenced release manifest.

A repository HEAD, launcher hash, current file hashes, PID JSON alone, or a generic startup log without the above link is not enough. If no matching retained artifact exists, record that result and stop; do not infer the loaded build.

### Path B — if retained evidence is insufficient

Retrospective proof of the currently running process's already-loaded Python modules is not available from the evidence collected so far under the current non-invasive restrictions. Do not add an endpoint, instrument the running process, attach a debugger, inspect memory/handles, or restart the service to manufacture evidence under this design.

A future identity mechanism would require a separate design and explicit approval before implementation or execution. The minimum defensible future design should:
- stage a versioned, immutable release pinned to an exact approved source SHA;
- record and verify the release manifest and effective non-secret configuration hash before launch;
- have the application emit a startup attestation after imports/configuration are initialized, recording PID, start time, module import paths/release identity, relevant module hashes or equivalent immutable release identifiers, and effective safety flags;
- retain the attestation with integrity hashes and ensure the release files/config cannot be silently replaced during the process lifetime;
- use a separately approved, controlled startup/restart and separately approved runtime observation if needed.

This is a future option only, not approval to modify code, configuration, or process state now. If that scope is not approved, E1 stays BLOCKED.

## 5. What the five responses do and do not establish

- `/health` returned 200 and reported `READY_NO_DATA`, `read_only=true`, `execution_enabled=false`. This does not independently establish active order authorization/config or fresh market data.
- `/v1/capabilities` returned 200 and declared a market-snapshot capability. A declaration does not prove the active process has that route or has populated snapshots.
- `/v1/diagnostics/market-ingest` returned 404, unlike the reviewed tracking-branch app contract. This supports a source/route mismatch hypothesis but does not prove it.
- KOSPI and KOSDAQ snapshot endpoints returned 404 `market snapshot not found`. This establishes only that neither snapshot was returned in that observation; it does not identify why.

Do not repeat those requests. Any new HTTP observation needs a distinct explicit authorization and a fresh preflight that finds the correct listener already running; never start/restart Consumer just to probe.

## 6. Recovery gates remain independent

Even if E1 is resolved, recovery is not proven until E1–E12 pass with evidence:
- E2 safe execution posture: reviewed effective config, `READ_ONLY`, `execution_enabled=false`, `orders_authorized=false`, capture state explicit and disabled unless separately authorized.
- E3/E4 runtime observation/diagnostics: only after identity passes and a separate probe approval.
- E5/E6 KOSPI/KOSDAQ snapshot presence, completeness and applicable timestamps within the unchanged 300-second maximum.
- E7 approved Raw DB provenance/path, explicit cursor and read-only access; no implicit backfill.
- E8 source-time/received-at semantics and cadence compatible with 300 seconds. Recorded 600-second cadence remains incompatible; 240 seconds remains unapproved.
- E9 persisted evidence/manifest and sequence consistency.
- E10 explicit current-run rejection accounting; historical `events_rejected=198` remains unexplained without original per-event evidence.
- E11 approved budgets, rate-limit/auth/storage-lock stops, monitoring owner and runbook.
- E12 before/after canonical checkout status, isolated refs, scoped diff and retained transcript.

No gate may be waived by inference. P1–P10 and all official rules remain unchanged.

## 7. Next single major step and approval boundary

**Next: BWU-06B — bounded search of existing retained startup/deployment identity artifacts.** Prepare one grouped local read-only command for `D:\\chatgpr\\AI-Kiwoom-Gateway` and the already identified evidence locations. Its scope should be limited to candidate manifest/startup metadata names, file existence/size/last-write time/hash, and safe allowlisted identity fields; no full log/config dumps, secret output, HTTP, database contents, process interrogation, or file/process mutation.

This next collection is a new scope and is **NOT AUTHORIZED by this design document**. Obtain separate explicit operator approval before supplying/running that one-time command. Do not repeat the prior nine-path packet. If a valid contemporaneous identity artifact is not found, stop and submit the separate decision request for a future startup-attestation mechanism.

BWU-07 integrated E1–E12 adjudication remains **BLOCKED** until required gates can be evidenced. BWU-08 final acceptance and Issue disposition remain **NOT READY**. Issue #22 stays OPEN.

## 8. Guardrails

- No GitHub Actions.
- No `main` changes, PR merges/retargets/state changes, branch cleanup, or Issue closure.
- No repeat HTTP; the one-time five-GET authorization is consumed.
- No database content access/copy, provider/OAuth request, capture activation, trading, configuration mutation, process memory/handle inspection, service start/restart, debugger attachment, or lock bypass.
- Preserve all local files, logs, run folders, tracked changes and untracked files.
- Keep READ_ONLY, execution/order authorization disabled, capture disabled, P1–P10, and the 300-second freshness ceiling.
