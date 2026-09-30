# Master Integration Contract v0.1

Date: 2026-09-24  
Status: PASS / MACHINE-READABLE CAPABILITIES + READINESS CONTRACT VERIFIED

## Goal

Define one broker-independent contract between AI-Kiwoom-Gateway and:

- AI Market Master
- AI Trading Master

Neither Master may depend on Kiwoom TR names, FIDs, credentials, account
identifiers or Raw tick/orderbook payloads.

## Preferred consumer product

Use:

```text
GET /v1/bundle/{asset}/{symbol}
WS  /v1/ws/bundle/{asset}/{symbol}
```

The bundle contains:

- latest usable compact snapshot
- research feature snapshot
- latest DQ state, including blocked events
- data-readiness state
- generation numbers
- hard safety constraints

## Data-readiness states

These are DATA states, never trading actions.

### READY

All required event components are present, latest gates are ACCEPT, a usable
snapshot exists and continuity is CONTIGUOUS/NOT_APPLICABLE.

### DEGRADED

A usable snapshot exists but a required component is missing/degraded or
continuity is not yet fully confirmed.

Consumer may use the data only with the degraded state preserved. Gateway does
not decide whether a strategy should act.

### HOLD

No usable snapshot exists, a latest required component is BLOCKED, or sequential
continuity is RESET_REQUIRED/GAP_DETECTED.

HOLD means the data contract is not currently suitable for normal downstream
consumption. It is not a market/trading recommendation.

## Generation

- `generation`: increments for every recognized latest DQ/event change, including BLOCK
- `snapshot_generation`: increments only when a usable snapshot advances

Therefore a BLOCK event can increase generation while leaving the last good
snapshot unchanged.

## Feature policy

All current microstructure features remain usage_class=RESEARCH.

Market Master and Trading Master must not treat RESEARCH as CORE evidence until
the feature-validation pipeline explicitly promotes it.

## Current product availability

Available:

- stock snapshot
- futures context
- quality state
- consumer bundle
- compact snapshot/bundle WebSocket

Pending:

- full market snapshot
- sector snapshot

Therefore Market Master integration is currently partial by capability, while
Trading Master can already consume stock/futures bundles. This contract does not
claim full Market Master data coverage yet.

## Safety

- read-only
- localhost runner
- no execution/order API
- no Raw market stream
- no broker-native TR/FID exposure
- no participant identity reconstruction

## 2026-09-30 status clarification

The earlier `Current product availability` section reflects the 2026-09-24 checkpoint. Subsequent Production validation promoted both aggregate Market Snapshot and representative same-schema Sector Snapshot paths. See the corresponding Production DIRECT_RUNTIME validation records.

The Gateway-side Master integration contract/process adapter being PASS means transport/schema/readiness integration is verified. It does not claim that AI Market Master external-data coverage or AI Trading Master strategy/application development is complete.

External and alternative market context such as FX, rates, VIX, global indices and macro/liquidity sources should be assembled outside AI-Kiwoom-Gateway by the Market Master data-context layer. The detailed boundary is recorded in `MASTER_DATA_BOUNDARY_v0.1.md`.
