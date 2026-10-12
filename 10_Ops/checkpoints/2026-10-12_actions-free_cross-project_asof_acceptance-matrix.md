# Actions-Free Cross-Project As-of Acceptance Matrix — 2026-10-12

## Scope and validation boundary
Static review of the current Gateway consumer bundle proposal, Gateway PR #7 characterization, Futures PR #23 cross-gate tests, and AMM 3.2 screenshot bridge. No Actions were dispatched, no local tests were executed, and no runtime source was changed. This checkpoint proposes acceptance criteria only.

## Current source-level contract
Gateway PR #7 head previously reviewed: `19c6530177f1e51c1b392134c5a250a8115d7d14`.
The current proposal recommends a future immutable/versioned coherent bundle for decision-grade consumers while retaining v0.1 as explicitly best-effort until a versioned replacement is approved. A deterministic interleaving case characterizes a cached snapshot at sequence 2 alongside newer feature/quality state at sequence 3.

Counter meanings must not be conflated:
- `generation`: observable state/diagnostic counter; may advance on observations and derived refreshes.
- `snapshot_generation`: committed snapshot revision counter; can advance on a derived sector refresh without a direct sector event.
- latest-observed event quality is not proof that the accepted snapshot contains that event.
- `bundle_version` / coherent as-of identity is a proposal, not currently proven implemented.

## Cross-project acceptance matrix

| ID | Scenario | Required fail-closed evidence |
|---|---|---|
| ASOF-01 | Interleaved ingest while bundle is assembled | Either every component is from one immutable published version, or every component exposes truthful version/provenance and schema explicitly says non-atomic. Never imply coherence while silently mixing revisions. |
| ASOF-02 | Stale or BLOCK event after a good snapshot | Latest-observed diagnostics may update; accepted snapshot and snapshot_generation do not advance for the rejected event. Readiness cannot infer accepted freshness from the rejected event. |
| ASOF-03 | Sector refresh caused by accepted market reference | Record sector input version and exact market-reference version. Mark the revision as derived refresh, not a fabricated sector event. |
| ASOF-04 | Quality pass plus fresh callback plus matching identity | These independent positives do not establish authenticated source trust or Shadow engine readiness. |
| ASOF-05 | Missing or unapproved freshness policy | Block readiness; do not infer a default policy or trust caller-provided approval flags. |
| ASOF-06 | HTTP and WebSocket expose same logical bundle | Schema, provenance, readiness and safety semantics must agree. Version gaps/regressions must be detectable. |
| ASOF-07 | New state published after an earlier response | Under immutable-version contract, nested values in the earlier response must not mutate after publication. |
| ASOF-08 | Missing source provenance or unknown time domain | Return explicit unknown/blocked/insufficient state; don't silently treat local receive time as exchange event time. |

## Proposed implementation order
1. Keep current Gateway v0.1 behavior characterized and explicitly non-atomic.
2. Ask downstream consumers to choose: coherent versioned view or best-effort component provenance.
3. Draft acceptance tests before runtime edits.
4. Test derived-sector market-reference provenance and HTTP/WebSocket parity.
5. Coordinate with Futures and AMM before introducing any schema/version change.
6. Verify exact-head CI only when Actions is available; retain synthetic/local validation records separately.

## Safety
`read_only=true`, `execution_enabled=false`, `orders_authorized=false`. No live data, orders, host changes, deployment, main writes, merge, or runtime code edits.