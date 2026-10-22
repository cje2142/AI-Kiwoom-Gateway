# Issue #22 — Proposed conservative request budget and shared-consumer maintenance plan

This is a **proposal for explicit operator review**, not authorization to run Production calls or change runtime configuration.

## Goals and ownership from canonical project documents

- **AI-Kiwoom-Gateway** owns shared Kiwoom session/authentication observation, Adapter lifecycle, localhost Consumer/API, buffering, common normalization/contracts, diagnostics and coordinated recovery.
- **AI-Trading-Market-Master** owns Korean-equity regime/sector/stock analysis, feature computation, local persistence, freshness/quality/confidence gates and dashboard readiness.
- **AI-Futures-Trading-Master** owns KOSPI200 futures research/strategy/risk validation, replay and futures data readiness, as well as the 08:40 pre-session, 09:20 OPEN+5/+10/+15 capture, retry-to-11:00 and 15:50 EOD schedule.
- **AI-Market-Master 3.2** is the separate frozen HTS-based research/benchmark master.
- **AI-Binance-Trading-Engine** uses Binance Public REST/WebSocket independently and is not part of the Kiwoom request budget.

The shared Gateway operating contract requires consumers to reuse a healthy session, prohibits a child project from independently restarting/replacing Adapter/OpenAPI+, and says to recover the lowest failed layer first. Gateway health does not prove a consuming project's data is complete/current.

## Recommended budget (conservative first-stage proposal)

### Pilot: one finite pass only
- Market-data requests: **6 total** (KOSPI/KOSDAQ × three approved read-only endpoints: ka90005, ka20001, ka10051).
- Token issue/refresh requests: **maximum 1 for this pilot**.
- Hard runtime limit: **60 seconds**.
- Accepted capture age: **at most 300 seconds**.
- Retry: **none**. Stop on first endpoint error, nonzero provider return code, HTTP error (including 429), integrity/hash/freshness failure or incomplete six-item pass.
- Reinvocation: the current runner's persisted **one-hour cooldown** remains in effect; do not run again in the same cooldown period.
- No recurring task/service. Store only to a dedicated feed DB, never the old/primary runtime DB.

This first-stage limit is meant to prove one controlled pass end-to-end, not to power unattended continuous service.

### Potential next-stage ceiling, only after the first stage is reviewed
- Market-data request ceiling: **24 per rolling hour** (four six-request passes).
- Token issue/refresh ceiling: **4 requests total per approved hourly run/window**, including issuance and refresh.
- Hard runtime ceiling: **900 seconds** per run.
- Minimum pass interval: the runner's interval validator governs; use **at least 241 seconds** if more than one pass is requested, and still verify the rolling-hour calculation.
- Freshness ceiling: **300 seconds**; no whole-pass retries; stop-on-first error.
- Do not treat this ceiling as enabling four passes automatically. The current code's cooldown blocks a new invocation for one hour. Any cadence/polling change requires an explicit reviewed code/config change and a separate approval.

The earlier 240-second/90-data-requests-per-hour example in the design contract is not the recommendation: it is unnecessarily high as a default before both downstream consumption schedules are measured.

## Why this fits the child-project goals

1. Futures Master already owns its daily capture/EOD schedule, so Gateway should not duplicate it with an independent always-on pull loop.
2. Trading Market Master needs fresh KOSPI/KOSDAQ snapshots at its own checkpoints. Prefer request coalescing and one shared fresh snapshot usable by both consumers, rather than separately polling six endpoints per project.
3. The producer's six requests per pass should be accounted globally. Both consumer projects must not each assume the full shared budget is theirs.
4. Binance Trading Engine is out of this Kiwoom budget and must not call Gateway just to obtain data already supplied by Binance.
5. Order execution stays disabled; order authorization stays false.

Token request count means the number of actual calls to the configured token endpoint, including refresh. The recommended cap is a hard limit, not a claim that TokenManager is guaranteed to need only one request; if token lifecycle requires more, stop and inspect before increasing the budget.

## Maintenance approval recommendation

**First approve only an isolated localhost Consumer shadow-acceptance test**, using fresh approved input in a dedicated DB; do not touch the running Consumer on 18766 or shared Adapter on 18765. The prior one-off DB is stale relative to the <=300-second gate and must not be used to claim a fresh snapshot. Do not issue another Production capture without separate explicit approval.

For any later live reconnect, use a separate explicitly approved window after-hours. Proposed candidate: **16:15–16:45 KST on a normal trading day**, only after confirming no competing downstream run and reviewing rollback steps. Avoid Market Master protected checkpoint windows (09:50–10:10, 10:50–11:10, 12:50–13:10, 13:50–14:10, 14:50–15:10 and 15:20–15:40), and also avoid Futures' 08:40 precheck, 09:20 capture, 09:20–11:00 retry window, and 15:50 EOD workflow.

A budget proposal alone does not authorize enabling config, running the producer, or restarting/reconfiguring Consumer/Adapter.

## Acceptance and rollback gates

Before any rollout:
1. The grouped offline validation already recorded on 2026-10-22 is PASS (57 passed, 1 warning), but live recovery is still unproven.
2. The producer must persist all six market/endpoint combinations with correct provider return codes, payload hash/size, increasing store sequence and fresh timestamps.
3. In isolated shadow Consumer, diagnostics must be present/enabled with cursor progressing and zero stale/integrity/capture failures; KOSPI and KOSDAQ snapshots must each return HTTP 200 with fresh timestamps, expected three source event types and no BLOCK quality gate.
4. Investigate reason-specific event rejections, including the historical 198-rejection evidence; do not dismiss unexplained rejects.
5. For an approved live maintenance run, immediately verify Adapter/Consumer identity, diagnostics, health and both snapshots. If any hard gate fails, perform the approved rollback and leave Issue #22 open.
6. Keep `consumer.market_capture.enabled=false`, `execution_enabled=false`, `orders_authorized=false` until the required separate approval.

Issue #22 remains open until current live KOSPI/KOSDAQ snapshots and diagnostic/freshness/quality evidence pass.