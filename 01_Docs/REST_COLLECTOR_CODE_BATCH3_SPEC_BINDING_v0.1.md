# AI-Kiwoom-Gateway
## REST Collector Code Batch 3 — Spec Binding v0.1

Status: IMPLEMENTED / OFFLINE TESTED  
Date: 2026-09-24

## 1. Verification Levels

OAuth token contract:

```text
OFFICIAL_VERIFIED
```

Verified from current Kiwoom official REST guide:

- POST /oauth2/token
- JSON body
- grant_type=client_credentials
- appkey
- secretkey
- response: expires_dt / token_type / token

ka90005 and ka10063 endpoint binding:

```text
SPEC_MIRROR_VERIFIED
```

Recent independent spec mirrors agree on:

```text
POST /api/dostk/mrkcond
```

The default endpoint registry remains disabled because the local/direct official spec has not yet been compared.

## 2. ka90005

Bound request fields:

- date
- amt_qty_tp
- mrkt_tp
- min_tic_tp
- stex_tp

Market mapping is endpoint-specific and tied to stex_tp. Shared generic market constants are intentionally not used.

## 3. ka10063

Bound request fields:

- mrkt_tp
- amt_qty_tp
- invsr
- frgn_all
- smtm_netprps_tp
- stex_tp

Participant identity remains request-context data and is preserved for replay.

## 4. Safety

Both endpoints remain:

```text
enabled = false
verification = SPEC_MIRROR_VERIFIED
```

Therefore BaseRestCollector still blocks live calls through the default registry.

No endpoint is promoted to DIRECT_RUNTIME.

## 5. Offline Regression

Full isolated regression:

```text
27 passed
```

This result covers code behavior only and is not a broker-runtime validation.

## 6. Next Validation Gate

Before enabling ka90005 / ka10063:

1. compare local `kiwoomcli spec` or direct official downloaded spec
2. confirm path and all required request fields
3. confirm MOCK credentials are loaded from environment
4. enable one endpoint at a time
5. capture one Raw response
6. compare Raw fields with registry
7. replay and validate
8. only then consider DIRECT_RUNTIME promotion
