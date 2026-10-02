# MASTER HANDOFF — 2026-10-02 Shared Gateway Runtime Policy

Status: SHARED_GATEWAY_POLICY_ACTIVE

Applies to:
- AI-Kiwoom-Gateway
- AI-Futures-Trading-Master
- AI Trading Market Master
- any future downstream project consuming the same Gateway runtime

Core rule:
AI-Kiwoom-Gateway/OpenAPI+ is one shared runtime, not one runtime per project.

When Adapter is READY / PRODUCTION:
- reuse session
- no restart
- no relogin
- request only needed read-only TR/API paths

Recovery order:
1. downstream bridge/consumer
2. Gateway Consumer
3. Gateway Adapter
4. OpenAPI+ relogin

A Gateway restart is considered a shared event and may invalidate concurrent downstream checkpoints until continuity is revalidated.

Required restart order:
Consumer stop -> Adapter stop -> Adapter start -> manual login -> Adapter READY/PRODUCTION -> Consumer verify/reconnect -> downstream checkpoints resume.

Research probes:
- in-process
- read-only
- localhost-only
- opt-in
- OFF by default
- no account/order APIs

Reference incident:
2026-10-02 Futures Master research restart temporarily affected Trading Market Master F5 bundle; Consumer-only recovery restored final READY checkpoint.

This policy is now the common operating rule for shared Gateway work.
