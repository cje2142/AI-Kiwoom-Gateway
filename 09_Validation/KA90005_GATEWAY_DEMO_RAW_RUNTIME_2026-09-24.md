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
