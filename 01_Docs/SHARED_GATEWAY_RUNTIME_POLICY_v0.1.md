# SHARED_GATEWAY_RUNTIME_POLICY_v0.1

Date: 2026-10-02
Status: ACTIVE / SHARED ACROSS THREE PROJECTS
Scope:
- AI-Kiwoom-Gateway
- AI-Futures-Trading-Master
- AI-Trading-Market-Master
- any other downstream consumer using the same Gateway/OpenAPI+ runtime

## 1. Shared runtime principle

AI-Kiwoom-Gateway is a single shared runtime.

Downstream projects MUST NOT treat the Gateway/OpenAPI+ session as project-local.

Canonical ownership:
- OpenAPI+ session: owned by AI-Kiwoom-Gateway
- Adapter process: owned by AI-Kiwoom-Gateway
- Consumer process: owned by AI-Kiwoom-Gateway
- downstream projects: read/consume/request only

## 2. No-restart rule

If Gateway state is:
- Adapter = READY
- Connected = true
- ServerType = PRODUCTION
- RealtimeRegistered = true
- ExecutionEnabled = false

then downstream projects MUST:
- reuse the existing session;
- avoid restart;
- avoid relogin;
- avoid replacing the running Adapter binary;
- use existing read-only API/TR paths.

A research task that only needs additional TR/API data is not, by itself, a reason to restart a healthy shared runtime.

## 3. Restart eligibility

Restart/relogin is allowed only when one or more of the following is true:
- Adapter is not running;
- Adapter health/status is unreachable;
- OpenAPI+ disconnected and cannot recover in-process;
- explicit code change requires process replacement;
- controlled research probe requires a new startup flag and cannot use the existing session;
- operator explicitly approves a controlled restart.

Before restart:
1. record current shared Gateway state;
2. identify active downstream consumers/checkpoints;
3. assume every downstream project may be affected;
4. check protected checkpoint windows;
5. stop via Gateway Ops scripts, not ad-hoc process termination, unless Ops identity is broken.

## 4. Restart sequence

Required sequence:
1. stop Consumer;
2. stop Adapter;
3. start Adapter;
4. complete manual OpenAPI+ login;
5. verify Adapter READY / PRODUCTION / realtime registered / execution disabled;
6. start or verify Consumer;
7. verify Consumer health and actual data flow/bundle readiness;
8. only then resume downstream checkpoints.

Do not treat Consumer READY_NO_DATA immediately after Adapter restart as final READY.

## 5. Consumer recovery rule

If Adapter remains READY/PRODUCTION and only a downstream endpoint/bundle returns:
- 404
- READY_NO_DATA
- stale snapshot
- missing bundle

then first action is:
- recover/reconnect Consumer or downstream bridge only.

Do NOT restart Adapter/OpenAPI+ unless Adapter health itself is degraded.

## 6. Checkpoint coordination

A Gateway restart is a shared event.

If one project restarts Gateway:
- all concurrent downstream project checkpoints from that interval must be treated as potentially interrupted;
- checkpoint continuity must be revalidated;
- affected projects must not silently continue using pre-restart sequence assumptions.

Projects should persist when relevant:
- Gateway Adapter PID
- Adapter sequence or equivalent runtime marker
- ServerType
- FrontFutureCode
- last realtime timestamp
- restart/relogin timestamp
- Consumer readiness after restart

## 7. Research/probe rule

Research probes should prefer:
- existing in-process read-only hooks;
- localhost-only endpoints;
- current logged-in Gateway session.

Avoid:
- launching a second OpenAPI+ OCX process;
- duplicate login;
- duplicate realtime registration;
- changing normal production contract behavior for a one-off probe.

Research hooks must be:
- opt-in;
- OFF by default;
- execution disabled;
- free of account/order/amend/cancel paths.

## 8. Project boundaries

AI-Kiwoom-Gateway:
- owns broker connectivity, OpenAPI+ session, runtime safety, normalization, DQ, shared localhost transport;
- is the only project allowed to own lifecycle/restart policy.

AI-Futures-Trading-Master:
- consumes Gateway data;
- may request read-only research TRs through approved Gateway hooks;
- must not directly manage OpenAPI+ lifecycle except through Gateway Ops;
- if Gateway is already READY/PRODUCTION, reuse that session.

AI-Trading-Market-Master:
- consumes Gateway/Consumer outputs;
- must not restart Gateway just to recover one missing feature/bundle;
- should recover its own bridge/Consumer first;
- scheduled intraday checkpoints are protected shared-runtime consumers.

## 9. Safety invariants

Always preserve:
- execution_enabled = false unless explicitly changed by a future authorized phase;
- orders_authorized = false;
- localhost-only Gateway transport;
- no hidden auto-login;
- no hidden auto-restart;
- manual OpenAPI+ login policy remains active.

## 10. Operational decision tree

If data is missing:
1. check downstream consumer/bundle;
2. check Consumer health;
3. check Adapter health;
4. check OpenAPI+ connection/realtime;
5. restart only the lowest failed layer.

Preferred recovery order:
downstream consumer -> Consumer -> Adapter -> OpenAPI+ relogin.

## 11. Reference incident

2026-10-02:
- Futures Master work required a controlled Gateway restart to enable an in-process historical research hook.
- Trading Market Master Consumer F5 bundle temporarily returned 404.
- Adapter itself returned to READY/PRODUCTION.
- Consumer was reconnected and the final checkpoint was restored to READY.

This event is the reference case for why shared-runtime coordination is required.

## 12. Protected intraday checkpoint windows

When AI-Trading-Market-Master is running its scheduled Korean-market validation, the following KST checkpoints are protected:
- 10:00
- 11:00
- 13:00
- 14:00
- 15:00
- 15:30 close

For planned maintenance/research work, avoid Gateway restart/relogin from 10 minutes before until 10 minutes after each checkpoint.

Inside a protected window:
- reuse the current READY session;
- postpone non-urgent restart/relogin work;
- if restart is required for safety or data correctness, allow it but mark the affected checkpoint as interrupted/late and revalidate continuity.

The actual capture timestamp must always be preserved; never backdate a delayed checkpoint.

## 13. Cross-project coordination rule

Before any planned Gateway lifecycle action, the initiating project must conceptually perform this preflight:
- GATEWAY_STATE: READY / DEGRADED / STOPPED
- ACTIVE_CONSUMERS: Futures / Trading Market / other
- PROTECTED_CHECKPOINT_NOW: true/false
- RESTART_REASON: explicit
- LOWEST_FAILED_LAYER: downstream / Consumer / Adapter / OpenAPI+
- ACTION: reuse / reconnect Consumer / restart Adapter / relogin

If Gateway is READY and the lowest failed layer is downstream or Consumer, Adapter/OpenAPI+ restart is prohibited.

Until a machine-readable shared lock is implemented, this document is the canonical coordination contract across all three repositories.

## 14. Machine-readable state and guard

Implemented operational helpers:

- `10_Ops/config/shared_gateway_runtime_v0.1.json`
- `10_Ops/scripts/shared_gateway_state.ps1`
- `10_Ops/scripts/shared_gateway_guard.ps1`

The state script writes the canonical local runtime snapshot to:

`runtime_data/ops/state/shared_gateway_state.json`

It records:
- Gateway reusable-session state
- Adapter PID / connection / server type / front future / realtime marker
- Consumer health
- lowest failed layer
- recommended recovery action
- protected checkpoint-window state
- read-only / execution / order safety invariants

The guard is preflight-only. It performs no process control and no login.

Examples:

`shared_gateway_guard.ps1 -Requester AI-Futures-Trading-Master -Action READ`

`shared_gateway_guard.ps1 -Requester AI-Trading-Market-Master -Action CONSUMER_RECONNECT`

`shared_gateway_guard.ps1 -Requester AI-Futures-Trading-Master -Action ADAPTER_RESTART -Reason "controlled research hook"`

A healthy reusable Gateway session blocks Adapter restart/relogin. A protected checkpoint window requires explicit operator review for lifecycle recovery.

## 15. Controlled lifecycle wrapper

The machine guard is now connected to an explicit controlled wrapper:

- `10_Ops/scripts/controlled_gateway_action.ps1`
- `10_Ops/scripts/restart_consumer.ps1`

The wrapper supports:
- READ
- CONSUMER_RECONNECT
- ADAPTER_RESTART
- OPENAPI_RELOGIN

Default behavior is preflight-only. Process control occurs only with `-Execute`.

Examples:

`controlled_gateway_action.ps1 -Requester AI-Futures-Trading-Master -Action READ -Reason "research TR"`

`controlled_gateway_action.ps1 -Requester AI-Trading-Market-Master -Action CONSUMER_RECONNECT -Reason "F5 bundle missing" -Execute`

Lifecycle actions are blocked when the healthy shared session should be reused. Protected-window lifecycle recovery requires explicit `-OperatorApproved`; the wrapper still records the reason and preserves manual OpenAPI+ login.

The raw start/stop scripts remain separate low-level Ops primitives. Downstream projects should use the controlled wrapper for shared-runtime lifecycle work.
