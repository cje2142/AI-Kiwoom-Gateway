# Production capture request budget — Issue #22

## Decision

The existing Market Snapshot capture script is **not authorized to run**. Its
normal successful path requests one OAuth token and then performs six market
data requests, for at least seven outbound HTTP requests. The existing script
does not enforce a total-request budget or consume a one-use guard.

A policy limit of six **total** outbound requests would not permit all six
market-data calls plus authentication. Use a total cap of six and let the run
fail closed before any seventh request, or obtain an explicit user decision to
allow a different cap. Never reinterpret six data calls as six total requests.

## Proposed integration gates

1. Treat every outbound HTTP attempt as a budgeted request, including OAuth,
   market-data calls, any retry, redirect, and refresh. A retry must pass
   through the same counter. Transport-level automatic retries/redirects must
   be disabled or accounted for explicitly.
2. Charge the counter **before** starting network I/O so unsuccessful attempts
   also consume the budget.
3. Atomically create a fresh per-run guard using exclusive-create semantics.
   Any existing guard causes a hard stop. Never reuse, delete, move, or
   overwrite a consumed guard to retry a run.
4. Keep the existing Stage 11 guard untouched. A new run requires a newly
   named guard and separate explicit authorization.
5. Keep `execution_enabled=False`; keep all endpoints read-only and
   SPEC_VERIFIED. Do not write credentials or tokens into evidence.
6. Keep capture outputs in a newly created, isolated run directory. Do not
   promote results into the active Consumer automatically.
7. Offline tests must cover authentication counting, total-budget enforcement,
   failed attempts consuming budget, guard reuse refusal, and write failures.
   Review the final diff and all dependencies before wiring the helper into
   the actual capture runner.

## Current implementation state

The new `production_capture_guard.py` helper is only a tested-design candidate.
It is **not integrated into the capture runner** and therefore does not make
that runner safe to execute. This change is not Production authorization.
