# ka90005 Gateway Demo Raw Runtime Validation — 2026-09-24

Status: GATEWAY RAW CAPTURE PASS / RAW REPLAY NEXT

## Local runtime result

The user executed the Gateway-owned one-shot demo validation tool from the local repository.

Sanitized result:

```text
status              = PERSISTED
capture_id          = 9b65b90b-d960-41dd-b595-9236dbb76fff
store_sequence      = 1
source_endpoint     = ka90005
payload_sha256      = d7dacee507cb3bf294bcd41647da7e1960879406ffeb3b6fc9a5854c5df5d277
payload_size_bytes  = 48589
response_root       = prm_trde_trnsn
row_count           = 100
return_code         = 0
return_msg          = 정상적으로 처리되었습니다
```

Observed double-sign fields:

```text
all_netprps
ndiffpro_trde_netprps
ndiffpro_trde_netprps_qty
```

## What this validates

The response passed through the actual Gateway runtime path:

```text
APP_KEY_MOCK / APP_SECRET_MOCK
-> KiwoomTokenIssuer
-> TokenManager
-> HttpxRestTransport
-> BaseRestCollector
-> RawCaptureBuilder
-> StorageWriter
-> SQLite Raw Store
```

This validates provider connectivity, Gateway authentication wiring, HTTP transport, endpoint binding, Raw construction, storage queue/write and SQLite persistence for ka90005 in demo mode.

## What is still pending

DIRECT_RUNTIME is intentionally not granted yet.

Pending gates:

1. Raw byte-size and SHA-256 read-back check
2. offline Raw replay determinism
3. request-context secret-safety check
4. field-specific sign arithmetic replay check
5. ka90005 Normalizer implementation
6. Data Quality replay
7. expected semantic-output freeze/regression

Demo `cntr_tm` remains excluded from wall-clock freshness validation.


## Replay arithmetic discovery

The first offline replay attempt stopped at row index 9 because the provider Raw values were:

```text
ndiffpro_trde_sel      = 6986025
ndiffpro_trde_buy      = 6234531
buy - sell             = -751494
ndiffpro_trde_netprps  = --751493
residual               = +1
```

This does not indicate Raw corruption: SHA/size verification had already completed before the arithmetic check. It demonstrates that provider amount aggregates must not be assumed to reconcile exactly on every row.

Validation policy was therefore corrected:

- quantity net fields remain exact arithmetic checks
- amount net fields are analyzed as source residuals
- no arbitrary tolerance is introduced
- no source amount is overwritten or recomputed
- residual distribution and examples are reported for review
- DIRECT_RUNTIME remains withheld until the source residual pattern is characterized and Normalizer/Data Quality replay pass


## Quantity residual discovery

The next replay attempt reached row index 11 and exposed the same reconciliation issue in quantity:

```text
ndiffpro_trde_sell_qty      = 71452
ndiffpro_trde_buy_qty       = 57394
buy - sell                  = -14058
ndiffpro_trde_netprps_qty   = --14059
residual                    = -1
```

Therefore the previous policy that quantity must reconcile exactly was also too strong.

Revised rule:

- Raw provider net values remain authoritative Source Truth
- buy-minus-sell arithmetic is a consistency diagnostic, not a replacement formula
- amount and quantity residual distributions are both reported
- no arbitrary tolerance is used to convert a mismatch into a pass
- no value is repaired, recomputed, or overwritten
- a non-zero residual alone does not classify the Raw capture as corrupt
- DIRECT_RUNTIME still requires Normalizer/Data Quality semantics and regression validation


## Full Raw replay result

Offline replay completed successfully:

```text
status                         = RAW_REPLAY_PASS
payload_sha256                 = d7dacee507cb3bf294bcd41647da7e1960879406ffeb3b6fc9a5854c5df5d277
payload_size_bytes             = 48589
semantic_sha256                = cc5169e68a38898e89e370283557b3fa649966c125973a8cb6fa5f20577441b5
row_count                      = 100
amount checks                  = 300
amount exact                   = 255
amount mismatch                = 45
amount max abs residual        = 1
amount residual histogram      = {-1: 19, +1: 26}
quantity checks                = 200
quantity exact                 = 181
quantity mismatch              = 19
quantity max abs residual      = 1
quantity residual histogram    = {-1: 13, +1: 6}
```

Request context was recovered without credentials or authorization fields.

Conclusion:

- Raw byte integrity PASS
- offline semantic JSON determinism PASS
- request-context secret-safety PASS
- validated double-sign field set PASS
- arithmetic reconciliation retained as diagnostic only
- no source repair/recomputation authorized

The next gate is deterministic ka90005 Normalizer replay, followed by Data Quality replay.


## Normalizer replay result

```text
status                         = NORMALIZER_REPLAY_PASS
candidate_count                = 100
semantic_hash                  = 1789d7cb88250d1ce6b46ba33f9407aaa484535062e732b3b7076565de5560c9
candidate_ids_unique           = true
double_sign_transformed_rows   = 100
normalizer_version             = ka90005-0.1.0
unit_conversion                = NONE_UNVERIFIED_NATIVE_SCALE_PRESERVED
provider_net_recomputation     = false
```

The 100 Raw rows therefore produce deterministic PROGRAM_FLOW candidates. The next gate is Data Quality replay. Until native unit scale is directly verified, Data Quality is intentionally capped at PARTIAL/DEGRADED even if the source later receives DIRECT_RUNTIME status.


## Data Quality replay result

```text
status             = DATA_QUALITY_REPLAY_PASS
candidate_count    = 100
semantic_hash      = 13c24326898bf21e26a415ff8f901d3f08cd53d54291d08dcfa3a2b74765e86e
quality_counts     = PARTIAL: 100
gate_counts        = DEGRADED: 100
total_anomalies    = 64
anomaly_code       = SOURCE_NET_RECONCILIATION_RESIDUAL
freshness_mode     = DEMO_REPLAY_EXCLUDED_FROM_WALL_CLOCK
```

This is the expected conservative result because the source is still PENDING_DIRECT_RUNTIME and native unit scale is not fully runtime-crosschecked.

## Official unit-selector evidence

The official Kiwoom-Securities/Kiwoom-REST-API ka90005 example documents:

```text
amt_qty_tp=1 -> amount (million KRW)
amt_qty_tp=2 -> quantity (thousand shares)
```

Gateway policy: treat this as OFFICIAL_SPEC_VERIFIED selector semantics, but perform a second quantity-mode Gateway runtime capture before final runtime-unit promotion. KOSPI200 scale remains independently pending.


## Frozen expected-output regression result

```text
status                    = EXPECTED_OUTPUT_REGRESSION_PASS
freeze_version            = ka90005-demo-2026-09-24-v0.1
capture_id                = 9b65b90b-d960-41dd-b595-9236dbb76fff
capture_id check          = PASS
payload_sha256            = PASS
payload_size_bytes        = PASS
raw_semantic_sha256       = PASS
row_count                 = PASS
normalizer_semantic_hash  = PASS
candidate_count           = PASS
candidate_ids_unique      = PASS
quality_semantic_hash     = PASS
failed_checks             = none
```

The frozen regression baseline is now validated locally. The next validation gate is a Gateway-owned `amt_qty_tp=2` quantity-mode capture, followed by amount-vs-quantity selector runtime comparison.


## Quantity-mode Gateway demo capture

```text
capture_id          = 5b1bc0a9-9b16-49cf-8134-eeb38a2e9e23
request mode        = amt_qty_tp=2
payload_sha256      = d7dacee507cb3bf294bcd41647da7e1960879406ffeb3b6fc9a5854c5df5d277
payload_size_bytes  = 48589
row_count           = 100
return_code         = 0
```

The Raw response SHA-256 and size are exactly identical to the earlier `amt_qty_tp=1` amount-mode demo capture.

Conclusion:

- Gateway request construction for quantity mode executed successfully.
- The demo/mock provider response is byte-identical across selector modes.
- Therefore this demo environment cannot independently validate that response values change scale/unit with `amt_qty_tp`.
- Official selector documentation remains valid as SPEC evidence.
- Runtime unit verification is INCONCLUSIVE, not failed.
- Do not promote ka90005 to DIRECT_RUNTIME on the basis of demo selector comparison.


## Selector-mode runtime crosscheck result

```text
status                  = UNIT_RUNTIME_CROSSCHECK_COMPLETE
amount rows             = 100
quantity rows           = 100
common timestamps       = 100
all compared fields     = 100/100 equal
KOSPI200                = 100/100 equal
basis                   = 100/100 equal
```

Conclusion:

- Gateway correctly persisted distinct request contexts for `amt_qty_tp=1` and `amt_qty_tp=2`.
- The demo/mock response body is selector-insensitive in this sample.
- Therefore selector semantics are confirmed by official specification, not by demo runtime behavior.
- The demo crosscheck gate is COMPLETE and classified as MOCK_LIMITATION_CONFIRMED.
- KOSPI200 native scale still requires independent direct verification.


## KOSPI200 scale cross-API verification

Independent Kiwoom demo query:

```text
ka20001
market = kospi200
code   = 201
cur_prc = +1126.12
```

The ka90005 demo Raw capture reported:

```text
kospi200 = +112612
```

These values match exactly under:

```text
ka90005 kospi200 native / 100 = KOSPI200 index point
112612 / 100 = 1126.12
```

Status: DIRECT_CROSS_API_DEMO_VERIFIED.

Normalizer v0.1.1 therefore preserves `kospi200_native` and additionally emits canonical `kospi200_index_point`. Amount and quantity unit scales remain conservative/pending because the mock server returned byte-identical payloads for amt_qty_tp 1 and 2.


## Normalizer v0.1.1 replay result

```text
status                         = NORMALIZER_REPLAY_PASS
candidate_count                = 100
semantic_hash                  = 0f249e020d35686035c477174e76c44c57593d1fad92cd0f866ccc36b1e7a6eb
candidate_ids_unique           = true
double_sign_transformed_rows   = 100
normalizer_version             = ka90005-0.1.1
provider_net_recomputation     = false
```

Normalizer v0.1.1 replay passed after adding canonical KOSPI200 index-point conversion. The replay summary label was updated to reflect that KOSPI200 is now converted while amount/quantity native scales remain preserved pending non-demo verification.


## Data Quality replay after Normalizer v0.1.1

```text
status             = DATA_QUALITY_REPLAY_PASS
candidate_count    = 100
semantic_hash      = 4603fe3286e9c2133be8e1842e0040f9f73a770c5a816e5c7e92642a260f65f5
quality_counts     = PARTIAL: 100
gate_counts        = DEGRADED: 100
total_anomalies    = 64
unverified_units   = amount_scale, quantity_scale
KOSPI200 scale     = VERIFIED
```

The KOSPI200 verification did not destabilize Data Quality semantics. Remaining unit uncertainty is limited to amount/quantity scale because the demo/mock server is selector-insensitive. A new expected-output freeze `ka90005-demo-2026-09-24-v0.1.1` is created for regression validation.


## v0.1.1 frozen regression result

```text
status                    = EXPECTED_OUTPUT_REGRESSION_PASS
freeze_version            = ka90005-demo-2026-09-24-v0.1.1
capture_id                = 9b65b90b-d960-41dd-b595-9236dbb76fff
capture_id                = PASS
payload_sha256            = PASS
payload_size_bytes        = PASS
raw_semantic_sha256       = PASS
row_count                 = PASS
normalizer_semantic_hash  = PASS
candidate_count           = PASS
candidate_ids_unique      = PASS
quality_semantic_hash     = PASS
failed_checks             = none
unit_runtime_crosscheck   = DEMO_COMPLETE_MOCK_LIMITATION_CONFIRMED
```

Conclusion: the ka90005 demo validation pipeline is COMPLETE. DIRECT_RUNTIME is intentionally not promoted until amount/quantity units are confirmed through a non-demo, read-only runtime path.


## Production read-only amount-mode capture

```text
environment          = PRODUCTION
read_only            = true
execution_enabled    = false
capture_id           = c3d3d422-0d97-4b70-b6fc-38575aafed8c
request_amt_qty_tp   = 1
payload_sha256       = d7dacee507cb3bf294bcd41647da7e1960879406ffeb3b6fc9a5854c5df5d277
payload_size_bytes   = 48589
row_count            = 100
return_code          = 0
```

The production amount-mode payload is byte-identical to the earlier demo amount-mode payload. This verifies production connectivity and the read-only Gateway path, but does not by itself prove selector-dependent unit behavior. The next gate is a production quantity-mode capture and production amount-vs-quantity comparison.


## Production read-only quantity-mode capture

```text
environment          = PRODUCTION
read_only            = true
execution_enabled    = false
capture_id           = 38f315b6-9ce2-49fc-b376-5bffb96a04af
request_amt_qty_tp   = 2
payload_sha256       = d7dacee507cb3bf294bcd41647da7e1960879406ffeb3b6fc9a5854c5df5d277
payload_size_bytes   = 48589
row_count            = 100
return_code          = 0
```

The production quantity-mode payload is byte-identical to the production amount-mode payload and to the demo payload.

Conclusion:

- Production connectivity and read-only request construction are verified for both selector values.
- `amt_qty_tp` does not discriminate the returned payload in the observed production runtime.
- Selector-based runtime unit validation is therefore retired for ka90005.
- Unit verification must instead be grounded in field-level semantics and authoritative field-unit evidence.


## Official ka90005 response-unit evidence

Authoritative source: Kiwoom-Securities/Kiwoom-REST-API `kiwoom/_data/kiwoom_api_spec.json`.

The ka90005 response metadata explicitly defines:

```text
dfrt_trde_sel/buy/netprps        = million KRW
ndiffpro_trde_sel/buy/netprps    = million KRW
all_sel/all_buy/all_netprps      = million KRW
*_qty                             = 1000 shares
```

Gateway canonical unit contract requires money=KRW and quantity=SHARE. Normalizer v0.2.0 therefore performs exact integer scaling:

```text
million KRW -> KRW    x 1,000,000
1000 shares -> SHARE  x 1,000
KOSPI200 native -> INDEX_POINT / 100
```

The production selector-insensitive response is no longer treated as a unit-verification blocker because response field units are independently and explicitly specified by the authoritative field schema.


## Normalizer v0.2.0 canonical-unit replay

```text
status              = NORMALIZER_REPLAY_PASS
candidate_count     = 100
semantic_hash       = 79e51a44ffed785489d33234929013522c2ca6dcf08ff674a700cf4e46c8ac74
normalizer_version  = ka90005-0.2.0
amount conversion   = million KRW x 1,000,000 -> KRW
quantity conversion = 1000 shares x 1,000 -> SHARE
KOSPI200 conversion = native / 100 -> INDEX_POINT
```

## Data Quality replay after canonical-unit conversion

```text
status             = DATA_QUALITY_REPLAY_PASS
candidate_count    = 100
semantic_hash      = 07ff16a353c387f591eaaa21b0848d431b2c7a010f4d10267f701ddffcb44f46
quality_counts     = PARTIAL: 100
gate_counts        = DEGRADED: 100
total_anomalies    = 64
unverified_units   = none
```

PARTIAL/DEGRADED now reflects only the source verification state (PENDING_DIRECT_RUNTIME), not unit uncertainty. The remaining promotion gate is actual market-data freshness/continuity validation.


## v0.2.0 frozen regression result

```text
status                    = EXPECTED_OUTPUT_REGRESSION_PASS
freeze_version            = ka90005-demo-2026-09-24-v0.2.0
capture_id                = PASS
payload_sha256            = PASS
payload_size_bytes        = PASS
raw_semantic_sha256       = PASS
row_count                 = PASS
normalizer_semantic_hash  = PASS
candidate_count           = PASS
candidate_ids_unique      = PASS
quality_semantic_hash     = PASS
failed_checks             = none
unverified_unit_fields    = none
```

Canonical ka90005 semantics are now frozen at Normalizer v0.2.0. The remaining DIRECT_RUNTIME gate is freshness/continuity validation against actual market-time behavior, not field mapping or unit semantics.


## Production freshness/continuity audit — current sample rejected

Stored production captures were received at approximately 16:22:34 and 16:24:06 KST.

The response rows reported `cntr_tm` values spanning 18:26:00 through 20:05:00 on the same request date. Those source times are in the future relative to `received_at`, so they cannot be used as valid current-market freshness evidence.

The two production payloads were also byte-identical. Payload identity alone is not treated as a failure because a market may be static or closed; the decisive blocker for this sample is the future source time.

Result:

```text
production transport/auth path = VERIFIED
canonical field/unit semantics = FROZEN / VERIFIED
current freshness sample        = NOT ELIGIBLE
DIRECT_RUNTIME                  = NOT PROMOTED
next evidence                   = new valid market-time capture series
```


## Freshness audit execution result

```text
status                  = FRESHNESS_AUDIT_FAIL_FUTURE_SOURCE_TIME
capture_count           = 2
received_span_sec       = 92.044
future_tolerance_sec    = 60
capture 1 future lead   = 13345.438 sec
capture 2 future lead   = 13253.393 sec
payloads_all_identical  = true
progression_observed    = false
source_time_regression  = false
direct_runtime_eligible = false
full regression tests   = 41 PASS
```

This is an expected safety failure, not a test-framework failure. The audit correctly blocks DIRECT_RUNTIME promotion for the current sample.
