# Issue #22 — bounded read-only runtime observation approval packet

Date: 2026-10-24 (KST)
Status: proposal only; no live request or Production action is authorized by this document.

## Purpose

After the operator-run PR #54 test bundle passed, the next evidence step is to distinguish (a) a reachable Consumer runtime with an empty/blocked market event state from (b) an available in-memory market snapshot. This is a one-time local **read-only observation**, not a collector run or a repair.

The exact routes were confirmed in the pinned PR #53/54 application source:
- `GET /health`
- `GET /v1/capabilities`
- `GET /v1/diagnostics/market-ingest`
- `GET /v1/markets/KOSPI/snapshot`
- `GET /v1/markets/KOSDAQ/snapshot`

The snapshot GETs may legitimately return HTTP 404. Record the observed status; do not treat 404 itself as authorization to change configuration, write data, restart services, or issue provider calls.

## Recommended values for the immediate observation

| Setting | Recommended value | Reason |
|---|---|---|
| Target origin | `http://127.0.0.1:18766` only | The known local Consumer address; loopback only |
| Requests | Exactly the five GET routes listed above, once each | Minimal evidence set; no polling/retry loop |
| Per-request timeout | 5 seconds | Bound each synchronous request |
| Whole probe wall-clock budget | 30 seconds | Allow response parsing/logging while keeping the operation short |
| Authentication | None; no cookies or custom auth headers | The diagnostic routes are local read-only GETs |
| Provider/OAuth calls | 0 | This probe must not issue or refresh Kiwoom tokens or call provider APIs |
| Database/config writes | 0 | Do not enable capture ingestion or edit official configuration |
| Process/service/port/PID actions | 0 | No start/stop/restart, process inspection/control or port changes |
| Redirects | Do not follow; record as a failed observation | Prevent a request from leaving loopback |
| Retry/backoff | None | One attempt per route; preserve the observed result |
| Output | Status codes + allowlisted diagnostic fields only | Avoid dumping arbitrary response payloads |
| Data retention | Keep the dated log beside the isolated validation artifacts | Preserve evidence; no automatic cleanup |

**Authorization needed:** before the script sends the five GET requests to the currently running local Consumer, the operator should explicitly approve this bounded read-only observation. Merely running the unit-test stage does not authorize the runtime probe. The script therefore defaults to skipping the probe unless the explicit `-AuthorizeReadOnlyLocalProbe` switch is supplied.

## Interpretation gates

1. If `/health` is unreachable or not 200, stop the observation and report it. Do not try to start/restart anything.
2. If capabilities/diagnostics does not return 200, preserve the status and report it. Do not infer the current server is running the candidate PR code.
3. If diagnostics reports no market events, report `NO_MARKET_EVENTS_OBSERVED`; that establishes only the runtime's currently observed in-memory state, not the reason capture is disabled.
4. If events are present but no snapshot exists, preserve the reason counters, component metadata and event counts. Do not expose raw event payloads.
5. If a snapshot GET returns 404, record it as the expected missing-snapshot observation. A 404 alone does not identify the underlying cause.
6. If snapshots return 200, record their timestamps and completeness. A 200 without freshness/component checks is not completion proof.
7. If a response redirects, times out, fails parsing, or the whole budget expires, stop without retries or changes.

## Separate future collection/maintenance gate — still blocked

Do **not** start a recurring Production data collector based on the current proposal. The existing policy model has six eligible passes at 10-minute offsets during a 60-minute bounded run (6 targets/pass = at most 36 data requests/session), while its freshness ceiling is 300 seconds. A 600-second cadence conflicts with the 300-second maximum freshness and the existing non-waivable gate correctly blocks it.

A 240-second cadence would be compatible with a 300-second freshness ceiling, but it would imply up to 15 passes/hour and 90 data requests/hour for six targets/pass. That does not fit the present six-pass/36-attempt supervisor/ledger model. It is **not** approved by this packet; it would require a separately reviewed design and synthetic test changes for pass count, request ledger ceiling, token issuance/refresh budget and stop policy. Do not simply alter the official configuration or bypass the guard.

No Production data-collection values should be marked approved until the following are explicitly supplied and verified:
- OAuth issue/refresh budget and its rate-limit basis;
- official trading-session/holiday calendar and approved operating window;
- maximum session duration and total request ledger bound;
- 429/auth/storage-lock stop policy, and stale-data behavior;
- monitoring owner and alert/hand-off process;
- separate live-maintenance authorization if service/config lifecycle actions are required.

## Completion boundary

This packet prepares a decision and test boundary only. It does not fix the live KOSPI/KOSDAQ Consumer 404, establish that the deployed Consumer has the candidate PR #53 code, or retrospectively explain the historical `events_rejected=198`. Keep Issue #22 open, PRs #53/#54 and this documentation PR Draft/open/unmerged, the official capture configuration disabled, and execution/order flags false.

No GitHub Actions, provider calls, OAuth, production database access, service lifecycle, ports/PIDs, main changes or merges are part of this plan.


## Operator handoff addendum — grouped read-only local preflight (2026-10-25 KST)

This addendum records the next operator task after rechecking Issue #22 and PR refs. It does not authorize HTTP observation.

### Ref check
- PR #52/#53/#54 dependency refs are aligned.
- PR #55 remains at HEAD `3642a6588331f947ea2cde9ce6ca3096b44d8499`, base SHA `69179964b714b452834ca6e1c73e79b9745cfac8`; current PR #54 HEAD is `2ddd5350c58adc72b7f4c9b637426890649746d6`. Compare reports #55 base behind by 2 commits / diverged from current #54 HEAD. Do not retarget without reviewing changed diff.
- PR #56 remains at HEAD `ed7ea78b59f5dcc1bf8aac8559140b5f275d2192`, base SHA `2ddd5350c58adc72b7f4c9b637426890649746d6`; its 142-test offline result is retained and must not be rerun without a changed ref or a targeted reason.

### Current local task (operator-run; read-only only)
Run one PowerShell bundle against the existing canonical checkout solely to:
1. Record exact local branch/HEAD and compare local source files against local HEAD (without fetch/reset/checkout).
2. Count tracked changes and untracked paths without printing or modifying those paths; preserve the one known tracked change and 3,162 untracked entries.
3. Read process/listener state for port 18766 and the existing configured PID record, without stopping, starting, restarting or controlling any process.
4. Inspect source and ops configuration locations read-only to report whether the current local runner includes diagnostics and the optional capture poller; do not output credentials or whole configuration values.
5. Inspect existing log file names and bounded relevant lines only if available, redacting likely sensitive values; do not infer missing facts.
6. Write a timestamped report to a new, unique folder under `D:\\chatgpr`, never into the repository; never overwrite or clean prior logs/runs.

The bundle MUST NOT send HTTP requests; MUST NOT call providers/OAuth; MUST NOT access Production DB contents; MUST NOT alter source/config/ports/PIDs/firewall; MUST NOT run tests; MUST NOT use GitHub Actions. If state cannot be read safely, record BLOCKED and stop that sub-check. No automated service launch.

### Post-run decision gate
After the operator returns the report, compare observed listener/PID/source/version/log evidence. Only then decide whether to request separate explicit approval for the five one-time loopback GETs. Any authorized probe must use exactly the routes, timeouts, no-redirect/no-retry rules, allowlisted output and overall 30-second limit already specified above. If listener absent, skip probe; do not start Consumer.

Live recovery remains unproven. Historical `events_rejected=198` remains unexplained absent retained per-event evidence. Keep Issue #22 open, PR #52–#56 Draft/open/unmerged, official capture disabled, execution/order authorization false.
