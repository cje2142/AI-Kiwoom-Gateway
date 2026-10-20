# Production capture request budget — Issue #22

## Decision

The existing Market Snapshot capture script is **not authorized to run**. Its
normal successful path requests one OAuth token and then performs six market
data requests, for at least seven outbound HTTP requests. It does not enforce
a total-request budget or consume a one-use guard.

A policy limit of six **total** outbound requests does not permit all six data
requests plus authentication. Do not reinterpret six data calls as six total
requests.

## Integration gates

1. Count every outbound HTTP attempt: OAuth, data, retries and redirects.
   Every retry must pass through the same counter; disable or explicitly
   account for transport-level redirects and retries.
2. Charge the counter before network I/O so failed attempts count.
3. Atomically create a fresh per-run guard with exclusive-create semantics.
   Any existing guard causes a hard stop. Never reuse, delete, move or
   overwrite a consumed guard.
4. Leave the consumed Stage 11 guard untouched. A new run needs a newly named
   guard and separate explicit approval.
5. Keep `execution_enabled=False`, only read-only SPEC_VERIFIED endpoints,
   and no credentials/tokens in evidence.
6. Use an isolated output directory. Never promote captures into the active
   Consumer automatically.
7. Test authentication counting, total-budget enforcement, failed attempts,
   guard reuse refusal, and partial-write failures before integration.

## Current state

`production_capture_guard.py` is an offline prototype, **not integrated into
the capture runner**, and does not authorize Production execution.
