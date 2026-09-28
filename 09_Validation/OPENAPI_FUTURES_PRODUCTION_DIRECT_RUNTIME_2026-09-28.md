# OpenAPI+ Futures Production DIRECT_RUNTIME Validation — 2026-09-28

Status: PASS / EXPLICIT PROMOTION REVIEW COMPLETE

## Scope

Validated read-only Kiwoom OpenAPI+ futures realtime paths:

- front contract discovery: `GetFutureCodeByIndex(0)`
- symbol: `A016C000`
- name: `F 202612`
- environment: Production
- transport: OCX realtime through localhost Adapter bridge
- execution/orders: disabled

This validation promotes observed futures trade/orderbook field semantics, source-time freshness, AdapterSequence continuity and price-direction semantics. It does not promote participant identity and does not enable any order capability.

## Production login and Adapter state

Production login completed successfully with:

- `State=READY`
- `Connected=true`
- `ServerType=PRODUCTION`
- `RealtimeRegistered=true`
- `ExecutionEnabled=false`
- `LastError=null`

The Adapter spawned the Kiwoom login child correctly under the synchronous `[STAThread] Main` entrypoint.

## Bounded Production capture

Manifest:

`runtime_data/validation/openapi_futures_production_20260928T023549Z/manifest.json`

Capture window:

- 10 seconds
- total events: 68
- orderbook: 42
- trades: 26
- AdapterSequence start: 832
- captured sequence range: 835..925
- strictly increasing: true
- unique sequences: true
- overflow detected: false
- both required endpoints present: true
- execution used: false
- auto promotion: false

Segments:

- orderbook SHA-256: `c813ff9348358bc0773682ed6fbc9febe3cc819cc46632344284ceec9e7de86c`
- trade SHA-256: `5984cd962f9e7466e72fbe6078241ececb5de1abea0c5945d3b4f91404e4d137`

Raw NDJSON remains under ignored `runtime_data/` and is not committed to Git.

## Freshness

Source time comes from FID20 (trade) / FID21 (orderbook), with date derived from Production `received_at` in Asia/Seoul.

Observed source-to-receive latency:

- trade: 0.074..0.876 sec
- orderbook: -0.026..0.980 sec
- future violations beyond tolerance: 0
- stale trade violations: 0
- stale orderbook violations: 0

The small negative orderbook age is within the existing 5-second future tolerance and is consistent with sub-second timestamp granularity.

## Trade price-sign semantics

Production 26 trade events:

- FID10 current-price direction vs FID11 previous-difference direction: 26/26
- change-percent reconstruction using `abs(FID10)`: 26/26 within 0.02 percentage point
- maximum absolute reconstruction error: about 0.0049 percentage point
- absolute best ask >= best bid: 26/26
- absolute OHLC structural relation: 26/26
- open price within absolute low/high range: 26/26

Validated rule for traded/quoted/OHLC futures prices:

```text
native signed futures price = direction-prefixed native value
canonical futures price = abs(native signed futures price)
price_sign_semantics = VERIFIED_DIRECTION_PREFIX
```

Native signed values remain preserved.

Theoretical price, market/theoretical basis, divergence and KOSPI200 context remain native context fields and are not reinterpreted by this promotion.

## Orderbook price-sign semantics

Production 42 five-level orderbook snapshots:

- absolute ask levels ascending: 42/42
- absolute bid levels descending: 42/42
- absolute level-1 ask >= bid: 42/42
- signed-native level-1 ask >= bid without conversion: 0/42

This directly verifies direction-prefix semantics for the five-level quote prices.

Same-second trade/orderbook best-price comparison was used only as secondary evidence because realtime event delivery is not atomic across the two feed types.

## Normalizer + DQ replay

Normalizer versions:

- trade: `openapi-futures-trade-0.1.1`
- orderbook: `openapi-futures-orderbook-0.1.1`

Replay settings:

- source_verification: `DIRECT_RUNTIME`
- continuity_status: `CONTIGUOUS`
- continuity scope: `ADAPTER_SEQUENCE_NO_OVERFLOW`

Result:

- status: `OPENAPI_FUTURES_NORMALIZER_DQ_REPLAY_PASS`
- records: 68
- VERIFIED: 68
- ACCEPT: 68
- unverified_fields: none
- semantic_hash: `c7aac88ee5d27eac7a2d0a157155780cab51f7c608c16228efabeab749dba49d`
- auto promotion: false

## Continuity boundary

For OpenAPI+ Futures, `CONTIGUOUS` means the bounded Adapter event stream had:

- strictly increasing AdapterSequence
- unique AdapterSequence values
- no Adapter buffer overflow
- both required realtime endpoints present

An Adapter reconnect or overflow still requires reset before sequential features can resume.

This is Gateway/Adapter continuity. It does not claim a separate provider-native sequence that Kiwoom does not expose through these realtime events.

## Participant identity boundary

Participant identity remains:

```text
verification_status = HOLD
foreign_net_buy = null
institution_net_buy = null
```

No participant identity is reconstructed from trade sign, orderbook pressure, open interest or basis.

## Promotion decision

Explicit review result:

```text
openapi_plus.futures.trades source verification -> DIRECT_RUNTIME
openapi_plus.futures.orderbook source verification -> DIRECT_RUNTIME
trade Normalizer -> openapi-futures-trade-0.1.1
orderbook Normalizer -> openapi-futures-orderbook-0.1.1
price_sign_semantics -> VERIFIED_DIRECTION_PREFIX
continuity -> AdapterSequence/no-overflow scope
participant identity -> HOLD
Execution/Orders -> DISABLED / NOT AUTHORIZED
```

Promotion does not enable any broker order path and does not perform automatic runtime promotion.
