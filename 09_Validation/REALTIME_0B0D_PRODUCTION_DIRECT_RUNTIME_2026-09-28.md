# Realtime 0B/0D Production DIRECT_RUNTIME Validation — 2026-09-28

Status: PASS / EXPLICIT PROMOTION REVIEW COMPLETE

## Scope

Validated read-only Kiwoom realtime endpoints:

- `0B` stock trade
- `0D` stock orderbook
- symbol: `005930`
- environment: Production
- execution/orders: disabled

This validation promotes the observed 0B/0D field, price-sign, freshness and Gateway transport-continuity semantics. It does **not** claim provider source-sequence completeness because Kiwoom 0B/0D expose no provider sequence in this contract.

## Bounded Production capture

Manifest:

`runtime_data/validation/realtime_0b0d_production_20260928T001806Z.json`

Raw segment files stay under ignored `runtime_data/raw/realtime` and are not committed.

### 0B

- event_count: 23
- segment_sha256: `12f1ae82335bc10db9b61cf74621aa9b32881c4aac78dd2674194c4900b58da0`
- source_time: 09:18:09..09:18:10 KST
- max source-to-receive age: 1.425 sec
- unique payload hashes: 23
- progression observed: true

### 0D

- event_count: 10
- segment_sha256: `aa4507769501d459d1a9edfa754e9c84e5b043ff558e13fa7b433331a524b4fe`
- source_time: 09:18:09..09:18:10 KST
- max source-to-receive age: 1.288 sec
- unique payload hashes: 10
- progression observed: true

Runtime audit:

- invalid rows: 0
- future violations: 0
- stale violations: 0
- missing endpoints: none
- source-time regressions: none
- direct_runtime_candidate: true
- auto promotion: false
- gap claim: `TRANSPORT_CONTINUITY_ONLY_NO_PROVIDER_SEQUENCE`

## Price-sign validation

### 0B

Production 23 trade events:

- FID10 current-price sign vs FID11 previous-difference sign: 23/23 consistent
- FID25 sign code vs previous-difference direction: 23/23 consistent
- change-percent reconstruction using `abs(FID10)`: 23/23 within 0.01 percentage point
- maximum change-percent error: about 0.0041 percentage point
- `abs(FID27) >= abs(FID28)` best ask/bid relation: 23/23
- signed-native ask/bid relation without absolute conversion: 0/23

Validated 0B rule:

```text
native signed stock price = direction-prefixed native value
canonical stock price = abs(native signed stock price)
price_sign_semantics = VERIFIED_DIRECTION_PREFIX
```

Native signed fields remain preserved.

### 0D

Production 10 full-depth snapshots:

- 10-level absolute ask ordering ascending: 10/10
- 10-level absolute bid ordering descending: 10/10
- absolute level-1 ask >= bid: 10/10
- signed-native full-depth ordering without absolute conversion: 0/10
- signed-native level-1 spread relation without absolute conversion: 0/10

Across all 200 observed 0D level prices, signs varied with price relative to the reference direction, while absolute prices formed a valid book.

### Cross-feed validation

For all 23 0B events with a same-second 0D snapshot:

- 0B best ask absolute price == 0D level-1 ask: 23/23
- 0B best bid absolute price == 0D level-1 bid: 23/23
- both sides exact simultaneously: 23/23

This independently cross-validates the same direction-prefix interpretation across two realtime types.

## Normalizer + DQ replay

Normalizer versions:

- 0B: `realtime-0B-0.1.1`
- 0D: `realtime-0D-0.1.1`

Replay inputs:

- 23 0B Raw records
- 10 0D Raw records
- total: 33

Replay settings:

- source_verification: `DIRECT_RUNTIME`
- continuity_status: `CONTIGUOUS`
- continuity scope: `TRANSPORT_RECONNECT_ONLY_NO_PROVIDER_SEQUENCE`

Result:

- status: `REALTIME_NORMALIZER_DQ_REPLAY_PASS`
- VERIFIED: 33
- ACCEPT: 33
- unverified_fields: none
- semantic_hash: `597c9fae0d6c4f889047b995574b666b45c3a53ea6e4bdfaf47c4217aa7b6f3d`
- auto promotion: false

## Continuity boundary

For 0B/0D, `CONTIGUOUS` means:

```text
healthy transport connection
+ received realtime messages
+ no reconnect/disconnect evidence requiring reset
```

It does **not** mean provider-level sequence completeness. The Gateway must continue to expose:

```text
gap_capability = HEARTBEAT_TRANSPORT_ONLY
source_sequence = UNAVAILABLE_DO_NOT_INVENT_GAP
```

Sequential features must reset after reconnect / RESET_REQUIRED.

## Regression

- focused 0B/0D Normalizer + DQ tests: 11 PASS
- full Gateway regression after current semantic updates: 173 PASS
- JSON config parse: PASS
- `git diff --check`: PASS

## Promotion decision

Explicit review result:

```text
0B source verification -> DIRECT_RUNTIME
0D source verification -> DIRECT_RUNTIME
0B Normalizer -> realtime-0B-0.1.1
0D Normalizer -> realtime-0D-0.1.1
price_sign_semantics -> VERIFIED_DIRECTION_PREFIX
continuity -> transport/reconnect scope only
Execution/Orders -> DISABLED / NOT AUTHORIZED
```

Promotion does not enable any broker execution path and does not expand continuity claims beyond the available transport evidence.
