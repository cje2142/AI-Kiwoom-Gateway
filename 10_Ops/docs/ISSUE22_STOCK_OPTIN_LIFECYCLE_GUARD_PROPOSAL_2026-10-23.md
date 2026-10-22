# Issue #22 stock opt-in and lifecycle guard — proposal (2026-10-23 KST)

## State and scope
- Isolated branch: `draft/issue22-stock-optin-guard-20261023`, based on the grouped post-market evidence branch.
- Proposal only. No main/config update, PR merge, GitHub Actions run, production request, adapter/consumer process action, or OCX start is part of this change.
- Purpose: define the guardrails required before an operator-authorized one-time Samsung Electronics 005930 / 0D real-time shadow test. The existing PR #34 remains separate and Draft.

## Evidence carried forward (not re-run)
- The grouped read-only sample recorded Adapter health/status HTTP 200 and top-level `RealtimeRegistered=true`; that field refers to futures registration.
- The same sample recorded `/stocks/realtime/status` as `enabled=false`, `registered=false`, no registration return code, no symbols, and zero stock events.
- Consumer health/capabilities returned HTTP 200, but stock 005930 and KOSPI/KOSDAQ snapshot and bundle endpoints returned HTTP 404. Stock quality/features routes had no events and unknown continuity.
- Running Consumer OpenAPI omitted `/v1/diagnostics/market-ingest`; the observed running checkout lacked this route. This explains that diagnostics route 404 but is not proven to explain the snapshot 404s.
- Market REST capture is disabled in main config and must remain disabled without separate approval for exactly six Production data requests.

## Proposed interface (design only; do not execute yet)
1. Keep `adapter.stock_symbols=[]` as the immutable default on main. No active configuration is changed by this proposal.
2. If implementation is approved later, expose a separate guarded option for the bounded probe, distinct from the general stock-symbol list. The only value allowed by this probe path is exactly `005930`; endpoint must be exactly `0D`; duration must be 1–60 seconds including cleanup; reconnect attempts must be zero.
3. Do not combine a probe-time symbol override with a general gateway start implicitly. The controlled operation must show the proposed exact effective launch arguments in a secret-free preflight, require operator approval, and then use the single canonical Ops lifecycle path. No second Adapter/OCX.
4. Preserve `openapi_login=MANUAL_INTERACTIVE`. Login is never automatic beyond the existing approved manual interactive lifecycle; do not add hidden login, token printing, or credential logging.
5. Do not permit orders or execution. Require `execution_enabled=false` and `orders_authorized=false` in both config and runtime reports.

## Required state checks
- Check Adapter base readiness and stock-specific registration independently:
  - base: managed PID identity verified, health/status reachable, connected, Production server, execution disabled;
  - stock: GET `/stocks/realtime/status` reachable, enabled and registered true, registration return code success, symbols exactly `["005930"]`;
  - never use top-level futures `RealtimeRegistered` as proof of stock registration.
- Check Consumer health and identify the two named downstream consumers: AI-Futures-Trading-Master and AI-Trading-Market-Master. A healthy Consumer does not prove market or stock snapshots exist.
- Confirm no protected checkpoint window is active; checkpoint source must be read successfully. Unknown or unreadable checkpoint state means BLOCKED, not approval to continue.
- Verify process ownership through the current managed PID record plus executable/command-line marker and listening endpoint. PID mismatch, unmanaged listener, multiple candidate PIDs, or stale/unresolvable path means BLOCKED. Never force-kill an unidentified process.
- Inspect rollback/readiness path and ensure the current shared session cannot be sacrificed without explicit maintenance approval. A healthy shared Adapter cannot be restarted just to add stock subscription.

## Lifecycle gap and required design correction
- Current shared state treats a healthy futures-registered Adapter as a reusable shared session and the generic guard blocks Adapter restart. This is sensible for shared lifecycle safety but cannot express “healthy futures stream, desired stock stream missing”.
- The stock subscription status should be a separate field in the state report; it must not overwrite the futures state.
- The desired stock-only probe is not itself a reason to declare the Adapter failed. If stock registration is absent, the preflight must return `STOCK_SUBSCRIPTION_MISSING` and `BLOCKED_NEEDS_APPROVED_LIFECYCLE_WINDOW`, rather than bypassing the reusable-session guard.
- Any future operator-approved controlled restart requires explicit evidence that both downstream consumers/checkpoints are protected, the exact process identity is known, a rollback path is available, the checkpoint window is clear, and manual interactive login can be completed. Existing stop/start scripts can terminate a managed Adapter; source inspection alone does not prove they are safe to invoke in this runtime.

## Offline acceptance tests to add
1. Empty/missing stock symbols => no `--stock-symbols` argument.
2. Futures `RealtimeRegistered=true` and stock `registered=false` => stock readiness FAIL; no inference of stock registration.
3. Probe accepts only exact symbol `005930`, endpoint `0D`, duration 1–60 seconds and zero retries; all other values block.
4. Active or unreadable protected checkpoint => block.
5. Unknown/unmanaged process identity or PID mismatch => block.
6. Consumer not ready or shared-consumer/checkpoint evidence missing => block.
7. Config stays read-only, localhost-only, auto-start off, `execution_enabled=false`, `orders_authorized=false`, `market_capture.enabled=false`; no token/credential keys or values appear in output.
8. Login remains manual interactive; subscription option does not independently request login.
9. Lifecycle remains blocked until explicit operator approval and canonical Ops action path; no duplicate OCX or direct process kill.
10. Test fixtures use fake state and temporary files only; no HTTP request to Kiwoom, no websocket, no live process probe, no broker request and no Actions.

## Consumer snapshot 404 diagnosis plan (read-only)
- Separate two failure classes: the absent diagnostics route is consistent with the actual running Consumer route table; snapshot 404 means snapshot data is not available despite handlers/capabilities advertising availability.
- In the running checkout, inspect only sanitized logs and read-only local data structures/diagnostics that actually exist: bridge cursor/sequence, accepted/rejected counts, errors, continuity, freshness, and any capture DB path in the running command line. Do not assume a route exists because an isolated branch contains it.
- Current runtime provenance points to `D:\\chatgpr\\AI-Kiwoom-Gateway\\09_Validation\\tools\\run_consumer_api.py`, working HEAD previously reported as `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`; scoped files were clean then, but full checkout had known unrelated changes. Reconfirm locally before any future lifecycle action; do not reset or clean.
- Do not restart Consumer/Adapter just because of a 404. A 404 is evidence, not permission.
- Keep the six-request `ka90005/ka20001/ka10051 × KOSPI/KOSDAQ` market capture separate and BLOCKED until explicit separate approval.

## Local grouped command plan (not executed)
Once the design is reviewed, run a single PowerShell preflight bundle on a dedicated isolated checkout:
1. Verify branch/HEAD/clean scoped files and that main config hash remains the approved baseline.
2. `git diff --check`, focused stock launcher / guard pytest tests, and static safety invariants.
3. Fake-state guard tests only; fail closed for checkpoint active/unknown, process identity unknown, missing downstream consumer evidence, stock registration false, bad symbol, non-0D, timeout >60s, retry count >0.
4. Read-only running-process provenance and route/data diagnostics; no writes to runtime state, no port/PID controls, no credential/token output.
5. Emit a sanitized PASS/FAIL/BLOCKED summary. Do not invoke the production shadow runner or market capture in this bundle.

## Exit gates (all required before calling the work operationally complete)
- [ ] Source implementation and tests exist on isolated Draft branch and are locally executed successfully.
- [ ] Operator-supplied grouped local summary confirms expected commit pins, diff check, focused tests and safety gates.
- [ ] Shared checkpoint and downstream-consumer preflight is verified; process identity and manual-login path are documented.
- [ ] Any lifecycle change has explicit current maintenance approval and uses the canonical controlled Ops path.
- [ ] If separately authorized, one 005930 0D registration attempt finishes within 60 seconds including REMOVE acknowledgement and cleanup.
- [ ] Consumer accepts events; rejection/error counters, cursor progression, continuity and freshness pass; stock snapshot response is independently checked.
- [ ] KOSPI/KOSDAQ have independent evidence; six-request capture is separately approved and its manifest reviewed.
- [ ] `execution_enabled=false`, `orders_authorized=false`; main untouched; no Actions/no merge.
- [ ] Issue #22 remains open and PR #34 remains Draft until the relevant acceptance evidence is proven.

## Current disposition
Design is incomplete until guard implementation and offline tests are committed and locally run. No new tests are claimed by this document. Production probe is BLOCKED pending controlled lifecycle/checkpoint preflight; six-request market capture remains separately BLOCKED.
