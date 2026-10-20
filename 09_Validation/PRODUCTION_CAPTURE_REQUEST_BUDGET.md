# Production capture request budget — Issue #22

## Decision and authorization

The Market Snapshot capture script remains **not authorized to run against Production**.
A separate explicit user approval is required for each bounded Production capture.
Do not infer authorization from code changes, tests, this branch, or the CLI flag.

The normal full-capture path performs one OAuth token request plus six market-data
requests, so it requires at least **7 total outbound HTTP attempts** when no request
fails and no token refresh is needed. A cap of 6 total requests cannot complete all
six data captures. Do not reinterpret six data calls as six total requests.

## Implemented guardrails on this branch

- `--max-total-http-requests` is required and counts OAuth plus market-data transport
  attempts together.
- `BudgetedRestTransport` increments the shared counter before delegating the
  transport request, so failed delegate attempts consume budget too.
- Once the cap is exhausted, later calls fail before reaching the underlying
  transport.
- `--guard-path` is required. The guard is created with exclusive-create semantics
  before output initialization or network I/O. An existing path is refused.
- The Stage 11 consumed guard must remain untouched. Every separately approved run
  requires a new, uniquely named guard.
- Output directories are uniquely named and must not already exist; explicit DB and
  manifest paths must not already exist.
- Capture endpoints remain restricted to `ka90005`, `ka20001`, and `ka10051`,
  must be read-only and `SPEC_VERIFIED`, and `execution_enabled=False`.
- The capture runner uses `HttpxRestTransport` with the default `httpx.AsyncClient`
  behavior, which does not automatically follow redirects. No retry policy is
  configured in this runner. Any future retry or redirect behavior must be counted
  by the same budget or explicitly disabled.
- Manifest evidence includes the configured total cap and the number of transport
  attempts; it must never include credentials or tokens.

## Validation limits

Offline tests validate the budget helper and its wrapper with fake transports.
They do not prove Kiwoom Production behavior, live market-data quality, or that a
Production capture is authorized. Do not run the capture script during offline
validation.

## Required offline validation

Run the focused tests for `test_production_capture_guard.py`, then run the capture
script's relevant unit tests and static checks without setting Production
credentials or invoking the capture command. Review the full diff before any
future request for Production authorization.


## Follow-up hardening (Stage 28)

The runner now preflights output paths and parent directories before guard
consumption, confines custom database/manifest paths to the generated run
directory, and emits a best-effort failure manifest that contains only
sanitized error type/phase and request-budget counters (never exception text
or raw response bodies). Existing manifests are never overwritten. A partial
database may still remain after failure and must be handled only through
explicit local operator review; never retry with the same consumed guard.

These protections require isolated offline tests and do not authorize Production
execution. Source-time quality remains MISSING until verified independently.


Path-preflight correction: DB and manifest must be direct children of the generated run directory. Preflight creates the run-directory parent and guard parent, but deliberately leaves the run directory absent for the subsequent exclusive create after guard consumption.
