# Gateway Read-only Runtime Evidence Checklist (2026-10-13)

## Status and scope

Operational checklist only. This document does not authorize starting, stopping, restarting, reconfiguring, logging into, or subscribing with any Kiwoom Adapter/Consumer. It does not authorize Production market requests, capture, execution, or orders.

Repository: `cje2142/AI-Kiwoom-Gateway`
Target branch: `test/stock-ingestion-runtime-20261013`
Local project root authorized by operator: `D:\\chatgpr\\AI-Kiwoom-Gateway`

## Preconditions

- Only inspect the existing local checkout and the already-running processes.
- Use GET requests against already-configured localhost listeners only.
- Do not infer or guess undocumented endpoints. Start with the Adapter's existing health/status routes and the Consumer's `/health` and `/v1/capabilities`.
- Use only Consumer route families and identifiers advertised by `/v1/capabilities`.
- Sanitize output before sharing. Do not include credentials, account numbers, environment secrets, or unnecessary local-user details.
- If a route is not advertised, do not probe it by guessing. Record `NOT_ADVERTISED`.
- If the market session is inactive, absence of fresh realtime events is inconclusive. Record the session limitation.
- Never start a second Adapter, Consumer, WebSocket collector, or Kiwoom session as a workaround.
- Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.

## Evidence sequence

### 1. Existing Adapter — reachability and bounded event evidence

Record the timestamp of the observation. Query only documented, existing localhost GET routes for:
- health/status and connection/readiness metadata;
- the stock event endpoint only if it already exists and is advertised/documented;
- bounded latest/after-cursor metadata when supported, without enabling a subscription.

Capture sanitized fields only:
- HTTP status;
- `ready` / `connected` indicators;
- observed event count;
- oldest/latest sequence and overflow indication, if present;
- source/event/received timestamps, if present;
- whether this was an existing cached observation or newly received event evidence.

A listening port or `READY` response does not prove a current stock callback.

### 2. Existing Consumer — health and capability contract

Query:
- `GET /health`
- `GET /v1/capabilities`

Record:
- HTTP status;
- `read_only`, `execution_enabled`, and any available order authorization flag;
- readiness;
- advertised assets, route templates, and supported identifiers.

Stop if read-only controls contradict the required invariant. Do not continue into any write/action route.

### 3. Data quality and bundle — advertised identifiers only

For a symbol/asset only when the capability response explicitly supports it, query the advertised quality and bundle endpoints. Do not assume route shapes or symbol support.

Record fields when present:
- `source`, `asset`, `symbol`, `session_date`;
- `event_time`, `received_at`, calculated or reported `freshness_age`;
- `generation`, `snapshot_generation`;
- `readiness`, `dq_state`, `continuity_state`, `usage_class`;
- quality gate action, anomaly/reason codes;
- HTTP status and whether the payload is missing, empty, stale, degraded, held, or current.

Interpretation rules:
- `HTTP 200` is transport/API evidence, not data correctness evidence.
- A snapshot's existence or fresh timestamp does not prove continuous ingestion.
- `HOLD` is not current usable data.
- `DEGRADED` must stay visibly degraded downstream.
- Missing/stale fields are not zero and must not be silently replaced by defaults.
- Use the bundle readiness result and snapshot payload separately; do not infer one from the other.

### 4. Bounded before/after comparison

If a documented, read-only event cursor permits repeat observation, record a short before/after comparison without forcing data generation:
- observed adapter sequence before and after;
- whether the sequence advanced;
- whether event and received timestamps changed;
- whether Consumer `generation` or `snapshot_generation` changed;
- whether readiness, DQ or continuity state changed.

Do not sleep for long intervals, poll aggressively, or subscribe/register in an attempt to make data appear. A single static observation should be labeled as such.

## Result template

Use this template in the next operational evidence checkpoint:

| Field | Observation |
|---|---|
| Observation time (KST) | |
| Market/session state known? | YES / NO / UNKNOWN |
| Adapter route and HTTP status | |
| Adapter readiness / connection | |
| Adapter event cursor/count | |
| New event seen during comparison? | YES / NO / NOT TESTED |
| Consumer `/health` | |
| Read-only invariants | PASS / FAIL / NOT REPORTED |
| Consumer capabilities | |
| Quality route advertised and status | |
| Bundle route advertised and status | |
| Event/received timestamps and freshness | |
| Generation / snapshot generation | |
| Readiness / DQ / continuity / usage class | |
| Limitations | |
| Overall evidence classification | CURRENT_READ_ONLY_OBSERVATION / STATIC_ONLY / INCONCLUSIVE / SAFETY_STOP |

## Evidence classifications

- `CURRENT_READ_ONLY_OBSERVATION`: sanitized response(s) actually collected during this observation; describe exact endpoints and time. This is not necessarily proof of end-to-end stock callback flow.
- `STATIC_ONLY`: source inspection, historical log, or old operator transcript.
- `INCONCLUSIVE`: no new event during inactive/unknown market session, incomplete endpoint contract, or partial evidence.
- `SAFETY_STOP`: an execution/read-only invariant is false, an undocumented endpoint would be required, or validation would require process/login/subscription changes.

## Stop conditions

Stop without retrying or altering processes if:
- required read-only flags are missing or false;
- the next step would require login, registration, subscription, Production capture, POST/PUT/DELETE, or process restart;
- an endpoint/route contract is not advertised or cannot be confirmed;
- a command would read, overwrite, move, or delete anything outside the authorized local project root;
- a saved artifact's integrity check would require creating/updating a manifest or running a writer.

## Validation and approval boundary

This checklist is a procedure for an operator-run, current read-only observation. It has not itself been executed and makes no claim about the current Windows processes or live data. Once output is supplied, record the exact observation time and classify conclusions by evidence level.

The stock continuity proposal remains unapproved. Do not use runtime/API observations as authorization to implement a recovery/reseed barrier or to change degraded snapshot advancement. Preserve the canonical event v0.1 contract and all safety invariants.


## Checkpoint 2 — current Adapter binary and route discrepancy handoff (2026-10-13)

Latest operator-supplied evidence, collected using read-only OS/file metadata commands:
- HTTP.sys request queue maps registered URL `HTTP://127.0.0.1:18765:127.0.0.1/` to user-mode PID 3052 and the expected in-root executable `D:\\chatgpr\\AI-Kiwoom-Gateway\\05_Adapters\\kiwoom_openapi_windows\\bin\\Release\\net6.0-windows\\win-x86\\AI.Kiwoom.OpenApi.WindowsAdapter.exe`.
- PID 3052 command line: `--bind 127.0.0.1 --port 18765 --login --research-history-probe`; no `--stock-symbols` argument appears.
- File length 115,712 bytes; last-write time reported as 2026-10-02 03:56:50 UTC; FileVersion 1.0.0.0; ProductVersion 1.0.0; SHA-256 `1D2B1757FE43A224DFAA35350371EE62B9E8EF8386E963530D62F0E85B75518A`.
- These are operator-supplied observations, not independently executed by GitHub. The hash has not been matched to a trusted build artifact. Source-to-binary identity remains **UNPROVEN**.
- Source-defined stock routes in the current feature branch still conflict with the operator-observed HTTP 404 responses. The old file timestamp is consistent with a stale executable but is not conclusive. No binary was executed/replaced and the live Adapter was not restarted.

### Next safe work unit
A. Read-only review of the existing bridge continuity tests/source on the feature branch; identify any remaining characterization gaps and propose test-only changes if they do not change product behavior or unapproved policy.
B. Continue to keep live stock callback/source verification PENDING until a separate, explicitly approved runtime validation.
C. No local tests are required for this documentation-only update. If any Python/C# source or test files are changed, run the exact focused offline tests locally at the resulting HEAD and report the result before accepting the change.

All prior constraints remain: only authorized local root `D:\\chatgpr\\AI-Kiwoom-Gateway`; preserve the four protected untracked directories; no Actions, main update/merge, PR state change, build-over-live-output, process control, Kiwoom login/subscription/TR/capture, or order execution; maintain `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.
