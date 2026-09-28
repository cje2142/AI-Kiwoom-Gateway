# Snapshot / Feature Engine Batch 1 v0.1

Date: 2026-09-24  
Status: PASS / FINAL EVENT + STATE + RESEARCH FEATURE + SNAPSHOT REGRESSION VERIFIED

## Boundary

```text
Normalized Candidate
-> Data Quality
-> Final Common Event
-> Latest Event State
-> Feature Engine
-> Stock Snapshot / Futures Context
```

No strategy, signal, regime, support/resistance or execution logic exists here.

## Initial RESEARCH features

Feature version: `microstructure-0.1.0`

- signed trade imbalance since the latest continuity reset
- level-1 OFI from sequential absolute orderbook snapshots
- top-book imbalance
- microprice
- sequential absolute open-interest delta
- deterministic price/OI position-flow state

All features begin with usage_class=RESEARCH. No automatic promotion to CORE.

## Safety rules

- price-dependent features require verified price-sign semantics
- PENDING_DIRECT_RUNTIME price semantics => price/microprice/OFI remain null
- GAP_DETECTED / RESET_REQUIRED resets every sequential feature baseline
- OFI never bridges a gap
- participant identity remains HOLD and is never inferred
- provider orderbook delta fields are not primary OFI inputs
- state rejects Raw store_sequence rollback

## Trade imbalance

The initial statistic uses all signed trade quantity since the latest reset:

```text
sum(signed trade quantity) / sum(abs(trade quantity))
```

There is no arbitrary rolling-window default.

## OFI

Level-1 OFI uses consecutive absolute snapshots only. Broker-provided delta fields
remain diagnostics and are not substituted for the previous absolute snapshot.

## Position-flow state

This is a deterministic descriptive feature, not a trading signal:

- price up + OI up -> NEW_LONG
- price down + OI up -> NEW_SHORT
- price up + OI down -> SHORT_COVERING
- price down + OI down -> LONG_LIQUIDATION
- zero/insufficient input -> UNCLASSIFIED/null


## Validation result

2026-09-24:

- Finalizer / Latest State / Feature / Snapshot focused tests: 9 PASS
- full Python repository regression: 118 PASS
- self-contained win-x86 Adapter publish: PASS
- Adapter structural/FID/extractor/buffer self-test: PASS
- Production source/snapshot runtime paths required by the v0.1 read-only contract: COMPLETE
- longer prospective feature-performance validation: POST-FREEZE / NON-BLOCKING
- all feature usage remains RESEARCH; no CORE or trading-signal promotion
