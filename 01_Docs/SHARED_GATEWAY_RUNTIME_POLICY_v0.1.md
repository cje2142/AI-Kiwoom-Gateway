# SHARED_GATEWAY_RUNTIME_POLICY_v0.1

Date: 2026-10-02
Status: ACTIVE
Scope:
- AI-Futures-Trading-Master
- AI-Kiwoom-Gateway
- AI Trading Market Master and any other downstream consumer using the same Gateway runtime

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

## 3. Restart eligibility

Restart/relogin is allowed only when one or more of the following is true:
- Adapter is not running;
- Adapter health/status is unreachable;
- OpenAPI+ disconnected and cannot recover in-process;
- explicit code change requires process replacement;
- controlled research probe requires a new startup flag;
- operator explicitly approves a controlled restart.

Before restart:
1. record current shared Gateway state;
2. identify all active downstream consumers/checkpoints;
3. assume every downstream project may be affected;
4. stop via Gateway Ops scripts, not ad-hoc process termination, unless Ops identity is broken.

## 4. Restart sequence

Required sequence:
1. stop Consumer;
2. stop Adapter;
3. start Adapter;
4. complete manual OpenAPI+ login;
5. verify Adapter READY / PRODUCTION / realtime registered / execution disabled;
6. start or verify Consumer;
7. verify Consumer health and data flow;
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

Projects should persist:
- Gateway Adapter PID
- Adapter sequence or equivalent runtime marker
- ServerType
- FrontFutureCode
- last realtime timestamp
- restart/relogin timestamp when relevant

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
- owns broker connectivity, OpenAPI+ session, runtime safety, normalization, DQ, shared localhost transport.

AI-Futures-Trading-Master:
- consumes Gateway data;
- may request read-only research TRs through approved Gateway hooks;
- must not directly manage OpenAPI+ lifecycle except through Gateway Ops.

AI Trading Market Master:
- consumes Gateway/Consumer outputs;
- must not restart Gateway just to recover one missing feature/bundle;
- should recover its own bridge/consumer first.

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

## 11. Current example

2026-10-02:
- Futures Master work required a controlled Gateway restart to enable an in-process historical research hook.
- Trading Market Master Consumer F5 bundle temporarily returned 404.
- Adapter itself returned to READY/PRODUCTION.
- Consumer was reconnected and the final checkpoint was restored to READY.

This event is the reference case for why shared-runtime coordination is required.
