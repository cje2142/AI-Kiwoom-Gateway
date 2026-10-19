# Issue #23 — Continuation API Contract and Completion Gate

Date: 2026-10-19
Status: CONTRACT PROPOSAL / IMPLEMENTATION NOT COMPLETE
Repository: cje2142/AI-Kiwoom-Gateway
Base reviewed: 682a77ebdfabeca0c488904df0d76a854f5306f0
Current main observed after subsequent docs-only commit: 9dc297d2691d4f394fbefbc2167c9f7687827a7b
Related consumer: cje2142/AI-Futures-Trading-Master
Canonical tracker: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/23

## 1. Source-confirmed current behavior

In `05_Adapters/kiwoom_openapi_windows/ResearchHistoryProbe.cs` (blob
`f416d1d203c949bcbe23ae7686e4c9d1c813ad1f`), both TR paths call
`CommRqDataAsync(..., prevNext: 0, ...)` only once, collect that callback's
rows, and return `e.sPrevNext` as `continuation`. No follow-on request loop,
cross-page merge/deduplication, or explicit completion boolean is present.

- `opt50011` receives `timeUnit` and `timeSearch`.
- `opt50029` independently hard-codes `시간단위="5"`.
- Thus request-level `time_unit=1` does not currently request one-minute bars
  from `opt50029`; the two intervals must not be represented as one shared
  interval until a separately named API contract is decided.
- Operator-provided runtime evidence on 2026-10-19 showed continuation `"2"`
  on both TR responses and a consumer-side fail-closed error. This is not a
  live re-test performed by this document.

## 2. Proposed API decision

Preferred contract: Gateway owns OpenAPI+ continuation transport and returns
a fully merged result only when all pages are proven complete. A page-wise
consumer contract is not preferred because it would require consumer-side
pagination lifecycle changes and a separately versioned contract.

The response must carry truthful metadata at the TR-result level:
- `complete`: true only when a valid terminal page is received and every page
  was successfully validated; false otherwise.
- `status`: explicit success / incomplete / error state; exact enum names are
  to be aligned with existing Gateway conventions before implementation.
- `pages_fetched`, `raw_row_count`, `unique_row_count`, `duplicate_row_count`.
- `continuation_remaining` or equivalent terminal-state evidence.
- Query inputs and actual chart interval must be reported separately, including
  the actual `opt50029` interval.

Do not interpret `request_ret=0`, a target timestamp being present, or a fixed
row count (100/900) as proof of completion.

## 3. Required bounded continuation state machine

1. Start each TR with `prevNext=0`.
2. When the received page reports continuation `"2"`, request the same TR
   with `prevNext=2`, retaining the identical query inputs.
3. Serialize requests through the existing shared Adapter/OCX STA lifecycle.
   No parallel OCX request loop, second OCX process, or second login.
4. Stop successfully only on the documented terminal continuation state,
   after all pages, required fields and ordering checks pass.
5. Use finite timeout and configured maximum-page and maximum-row bounds.
   Numerical limits must be selected from verified OpenAPI+/KOA specifications
   and expected workload; they are intentionally not invented in this proposal.
6. On nonzero request return, missing callback, timeout, cancellation, cap hit,
   unknown continuation token, malformed rows, empty non-terminal page, or
   repeated/no-progress page, return explicit incomplete/error. Never return
   partial rows in a success-shaped complete envelope.
7. Preserve source timestamps and deterministic ordering. Do not silently
   re-sort if source direction has not been established; define it from the
   installed TR specification and test it.
8. Maintain per-TR row identity. For `opt50029`, candidate identity is symbol +
   actual bar interval + `체결시간`; exact duplicate payloads may be dropped,
   while conflicting payloads for the same identity must surface as a data
   conflict/incomplete result. For `opt50011`, timestamp-only identity is
   insufficient unless the KOA field semantics prove it unique; specify a
   normalized quote-state identity before implementation.
9. Count raw rows, unique rows, and exact duplicates independently. Report
   conflicting duplicates separately and fail incomplete rather than selecting
   one silently.
10. Preserve cancellation/late-callback safety and request-message diagnostics
    without exposing high-volume rows in ordinary logs.

## 4. Blocking decisions to resolve before source changes

- Confirm from installed KOA Studio/TR specifications the continuation terminal
  token(s), allowed `opt50029` time-unit values, row ordering, field meanings,
  and request pacing/timeout constraints.
- Decide the numeric maximum-page and total-row bounds only after that evidence.
- Choose the exact completion/error field names in a version-compatible response
  schema. If breaking schema change is unavoidable, version and document it.
- Confirm compatibility expectations for existing consumers and include
  consumer-side acceptance conditions in Issue #23.
- Confirm that no shared Adapter lifecycle or existing request scheduling
  contract is bypassed.

These are explicit gates, not details to guess in code.

## 5. Deterministic test matrix required for the implementation PR

Tests should run without a live OCX/Gateway and assert at least:

1. One page with documented terminal token => complete.
2. `continuation="2"` then terminal page => rows merged and complete.
3. More than two pages => all pages collected within bounds.
4. Exact duplicates across pages => counted and deterministically removed.
5. Conflicting duplicate identity => explicit conflict/incomplete.
6. Source ordering and original timestamp retention.
7. First page empty and terminal => semantics explicitly handled.
8. Empty non-terminal page => incomplete/no-progress protection.
9. Nonzero request return, callback absent, or finite timeout => incomplete/error.
10. Maximum page/row cap reached while continuation remains => incomplete.
11. Unknown continuation token or malformed required fields => incomplete.
12. Cancellation or late callback does not contaminate another TR request.
13. `opt50011` input interval and `opt50029` actual chart interval are reported
    separately and target-time matching uses the declared actual interval.
14. Existing public response fields remain compatible or schema version is
    incremented and compatibility consequences documented.

## 6. Ownership and safety

Gateway owns common TR pagination and response completeness. Futures Master owns
its schedule, collector/domain acceptance, daily artifacts and EOD finalization.
The consumer must retain `ORDERBOOK_CONTINUATION_UNHANDLED` and
`MINUTE_CHART_CONTINUATION_UNHANDLED` until this contract is implemented and
proven on an exact candidate.

Preserve:
- `read_only=true`
- `execution_enabled=false`
- `orders_authorized=false`
- manual OpenAPI+ login policy
- existing Adapter instance/session/lifecycle
- no live TR calls, restart/relogin, deployment, Task Scheduler change, or order
  paths as part of source work
- no GitHub Actions; final validation is a user-run SafeOffline local pass

## 7. Completion checklist for Issue #23

This stage is complete only after all of the following:
- Contract decision is reviewed and accepted by the Gateway owner and consumer.
- KOA/OpenAPI+ constraints and numeric bounds are evidenced.
- A narrow non-main implementation PR covers both TRs, response metadata, and
  bounded failure behavior.
- Deterministic continuation/deduplication/order/error tests pass on the exact
  candidate head using approved validation evidence (not GitHub Actions).
- Final exact-SHA Windows SafeOffline validation report is provided by the user.
- Issue #23 links the reviewed contract, implementation PR, exact SHA, test
  report, and explicit remaining runtime acceptance gate.

Until then, Issue #23 remains OPEN and the consumer remains fail-closed.

## 8. Current status at this proposal

- Source and Issue #23 records reviewed on GitHub.
- Proposal document only; no production code changed by this document.
- No local commands, live OpenAPI+ requests, build, deployment, restart/login,
  Task Scheduler change, or GitHub Actions were run.
