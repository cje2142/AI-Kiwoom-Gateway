# Issue #23 — Continuation API Contract and Completion Gate

Date: 2026-10-19
Status: STAGE 3 SOURCE CANDIDATE PREPARED / EXACT-SHA WINDOWS X86 BUILD AND SYNTHETIC SELF-TEST PASSED; DEPLOYED OCX ACCEPTANCE PENDING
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


## 1.1 KOA StudioSA 2.34 input specifications confirmed from operator-provided screenshots

Evidence reviewed: two screenshots supplied on 2026-10-19 from KOA StudioSA v2.34 (OpenAPI reference program). The screenshots are operator-provided evidence; they are not a live query test and are not embedded in this repository.

- `opt50011` (`선옵호가잔량추이요청`) `시간단위` options shown: `00` = tick, `1` = 1 minute, `5` = 5 minutes, `10` = 10 minutes, `15` = 15 minutes, `30` = 30 minutes, `0` = daily. Preserve the distinct string values `"00"` and `"0"`; do not normalize them into the same value.
- The `opt50011` `시간검색` input is described in the screenshot as unsupported / blank. The current source sets `시간검색` from `timeSearch`; therefore the API must not claim that `time_search` actually filters this TR. Removing, ignoring, or deprecating that public query parameter requires an explicit compatibility decision.
- `opt50029` (`선물분차트요청`) `시간단위` options shown: `1`, `3`, `5`, `10`, `15`, `30`, `60`, and `120` minutes. The current source's hard-coded `"5"` is valid, but it does not honor a caller intending 1-minute bars.
- The `opt50029` sample says row count cannot be specified and one query returns at most 900 rows, depending on available data. Treat 900 as a per-response ceiling for this TR, not as proof of a maximum across all continuation pages or a safe aggregate-result limit.
- These screenshots establish input options and the stated per-query row limit only. They do not establish exact terminal `sPrevNext` values for these TRs, ordering guarantees, request pacing, callback timeout behavior, or safe total-page/total-row limits.

- Operator-provided runtime evidence on 2026-10-19 showed continuation `"2"`
  on both TR responses and a consumer-side fail-closed error. This is not a
  live re-test performed by this document.

## 2. Proposed API decision

Preferred contract: Gateway owns OpenAPI+ continuation transport and returns
a fully merged result only when all pages are proven complete. A page-wise
consumer contract is not preferred because it would require consumer-side
pagination lifecycle changes and a separately versioned contract.

The implementation candidate provides the response metadata at the TR-result level:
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
   conflict/incomplete result. For `opt50011`, timestamp-only identity is insufficient unless the KOA field
   semantics prove it unique. The candidate retains distinct quote states sharing
   a timestamp and deduplicates only exact full-row repeats.
9. Count raw rows, unique rows, and exact duplicates independently. Report
   conflicting duplicates separately and fail incomplete rather than selecting
   one silently.
10. Use a unique bounded-length RQName per page and verify callback request/TR
    identity. Serialize the whole probe across HTTP callers; do not let a late
    callback from a timed-out page be misattributed to a later request.
11. Preserve cancellation/late-callback safety and request-message diagnostics
    without exposing high-volume rows in ordinary logs.

## 4. Implementation policy bounds and remaining unverified behavior

- Operator-provided KOA StudioSA v2.34 screenshots establish the displayed
  input values and per-response cap (Section 1.1). The implementation candidate
  accepts terminal continuation token `"0"` and nonterminal token `"2"`;
  every other value fails closed. This is aligned with generic OpenAPI+ examples,
  but must be confirmed by the final local SafeOffline runtime-free tests and
  remains explicitly not a live TR behavior test.
- The candidate applies local fail-closed bounds: 10 pages per TR, 10,000
  aggregate raw rows per TR, a 15-second wait for each page request, and a
  1,000 ms delay between continuation calls and serialized probe requests.
  These are implementation policy bounds, not vendor-provided aggregate limits.
  `opt50029` additionally rejects a page exceeding the screenshot's 900-row
  limit. Kiwoom's service page lists call-rate limits of 5/second, 100/minute,
  and 1,000/hour: https://www.kiwoom.com/h/customer/download/VOpenApiInfoView?dummyVal=0.
- The additive response contract is `gateway-research-history-probe-0.2` and
  includes `complete`, `status`, `error_code`, page/row/duplicate counts,
  and `continuation_remaining`. The collector must reject missing/old metadata.
- `time_search` remains in the URL for compatibility but is explicitly not
  sent as an `opt50011` input; the consumer uses it to select a row by
  `호가시간` and fails closed if the exact target row is absent or ambiguous.
- `opt50029` remains explicitly set to `chart_time_unit=5` by the daily
  Collector because its required timestamps are five-minute boundaries. The
  query input is now explicit and supports all values listed by KOA Studio.
- Every page re-applies the same `종목코드` and `시간단위` immediately before
  `CommRqDataAsync`; the existing Adapter's shared OCX/STA instance is retained.
- Callback row order is preserved without sorting, but the direction/semantics
  of ordering are not vendor-verified for these exact TRs.
- Each page has a unique RQName and validates callback TR/RQName. A timed-out
  OCX request is not forcibly cancelled; delayed callback behavior remains a
  runtime acceptance gate. Do not treat synthetic pager tests as proof of OCX
  event behavior.

## 5. Synthetic self-test coverage and remaining acceptance matrix

The following runtime-free cases are implemented in
`BoundedHistoryPager.SelfTest()` and invoked by Adapter `--self-test`; they
are **source-added but not executed** on this exact Windows x86 candidate:

- successful three-page request sequence and callback row order preservation;
- exact duplicate accounting, conflicting duplicate identity fail-closed,
  and distinct OPT50011 quote rows that share a timestamp;
- terminal-empty, nonterminal-empty and nonterminal no-progress behavior;
- timeout, cancellation, ordinary exception, nonzero return and missing callback;
- malformed required fields, unknown continuation, captured-vs-reported row
  count mismatch, reported/page/aggregate row caps and maximum-page cap;
- OPT50029's exact synthetic boundary: 900 reported/captured rows accepted,
  901 reported rows rejected, subject to the overall aggregate cap.

Remaining post-build acceptance checks:
1. C# compilation and execution of the structural self-test.
2. Python consumer unit tests and the applicable regression suite at the exact
   Futures PR head.
3. Execute the now source-added synthetic OPT50029 900-row accepted / 901-row rejected boundary cases and multi-page regression at this exact candidate SHA, matching the production interval/timestamp identity.
4. Route-level tests for all KOA time-unit inputs, including preserving
   `opt50011` `"00"` (tick) distinct from `"0"` (daily).
5. Late/misrouted callback isolation and actual source-order behavior; RQName
   guards are present but cannot prove deployed OCX callback behavior.
6. Public response-schema compatibility with consumers beyond the identified
   Futures daily Collector.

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

## 8. Stage 3 implementation candidate checkpoint (2026-10-19)

Implemented in this PR candidate:
- bounded serial continuation for both TRs, using `prevNext=0` then `2`;
- accepted terminal token `"0"`; unknown/blank token, missing callback,
  nonzero return, timeout, malformed row, conflicting duplicate, empty
  nonterminal page, no-progress page, page cap, and total-row cap fail closed;
- exact duplicate accounting, conflicting duplicate detection for minute bars, and full-row quote identity for `opt50011` so distinct states sharing a timestamp are retained;
- reported raw row counts distinct from bounded captured row payloads, plus a finite 15-second pager wait even if the transport task stalls;
- explicit actual `opt50029` interval and `opt50011` unsupported-time-search
  metadata; the URL's `time_search` is now a consumer-side target selector;
- full-probe serialization through the existing bridge semaphore to protect
  shared OCX input state; no second process/login and no parallel OCX requests;
- runtime-free pager cases wired into the Adapter's structural `--self-test`, including 3-page merge/order retention, exact duplicate handling, conflicting minute-bar identities, distinct quote states sharing a timestamp, cancellation, true wait timeout, page and aggregate row caps, unknown tokens, empty pages, request failures, missing callbacks, and malformed required rows;
- each page reapplies its same TR inputs immediately before its request, with a unique RQName and callback identity check; `ReportedRowCount` is kept separate from the bounded number of captured row payloads.

Not yet proven:
- Deployed OCX continuation and late-callback behavior remain unverified; no live TR was run. The exact-head Windows x86 build and runtime-free Adapter self-test have since passed (see Section 10).
- the deployed OCX's observed terminal token and end-to-end callback behavior.
  No live TR, restart, login, deployment, scheduler operation, or order call
  was performed by this PR candidate.

Issue #23 stays OPEN; the Futures Master Collector continues to fail closed
until its companion acceptance guard and the exact candidate's final local
validation pass are verified.


## 9. Stage 3 source-work completion record (2026-10-19)

The GitHub source candidate for the bounded continuation implementation is assembled in Draft PR #24. The authoring and source-review phase includes both TRs, response completion metadata, isolated runtime-free checks wired to the existing Adapter self-test, and this contract record. No direct `main` edit was made.

Important downstream compatibility point: the existing Futures Master collector selected `orderbook.rows[0]` and did not require root and nested completion metadata. Companion consumer candidate [AI-Futures-Trading-Master PR #25](https://github.com/cje2142/AI-Futures-Trading-Master/pull/25) now proposes exact-target selection and fail-closed metadata/count gates. It is Draft and its test suite is not yet executed. Do not merge or deploy the Gateway candidate alone.

Source-review changes made before handoff:
- Added bounded page waits and cancellation/aggregate-cap checks to the deterministic self-test cases.
- Kept distinct opt50011 quote states that share a timestamp by identifying only exact full-row repeats for de-duplication.
- Kept conflicting same-identity opt50029 bars fail-closed.
- Made top-level probe status preserve ERROR versus INCOMPLETE.

Evidence status:
- Candidate code and source-level self-test cases have been fetched back from GitHub.
- The synthetic self-test, compile, win-x86 publish, Python consumer tests, and full
  SafeOffline runner have **not** been executed on the candidate SHAs.
- No GitHub Actions or local commands were run; no live TR, restart/relogin,
  deployment, Task Scheduler edit, or order operation occurred.
- Gateway PR #24 and consumer PR #25 remain Draft/open/unmerged; Issue #23 stays
  OPEN and the consumer fail-closed gate remains active.


## 10. Exact-head Windows x86 SafeOffline validation record (2026-11-05)

Operator-run local validation evidence supplied in the project conversation:

- Gateway PR #24 branch: `docs/issue23-continuation-contract-20261019`.
- Exact validated head: `e6cd7b8f01cf891dc914bc161f1530fa9ede3a63`.
- Exact SHA checkout: PASS.
- `dotnet publish ... -c Release -r win-x86 --self-contained true -p:PlatformTarget=x86`: exit 0; executable present.
- Executable `--self-test`: exit 0; stdout `OPENAPI_ADAPTER_SELF_TEST_PASS`; stderr empty.
- Confirmed synthetic outputs: `history_pagination=true`, `history_request_gate_quarantine=true`, `history_request_names_unique=true`.
- Safety outputs: `execution_enabled=false`, `localhost_only=true`, `ocx_instantiated=false`.
- The previous `multi_page_merge` test failure was a test-fixture response-selection defect. The fixture was corrected to select first/middle/terminal responses by request call sequence; the corrected exact-head self-test passed.
- Evidence comment: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/24#issuecomment-6649506214

Evidence boundary: this proves a Windows x86 build and runtime-free synthetic test only. It does not establish deployed OCX terminal continuation values, actual page delivery, source ordering, or late callback behavior. No live TR, login, Adapter restart/relogin, deployment, GitHub Actions, Task Scheduler operation, or order path was performed.

PR #24 remains Draft/open/unmerged and Issue #23 remains OPEN pending consumer exact-head validation and separately authorized runtime acceptance.
