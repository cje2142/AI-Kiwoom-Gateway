# ka90005 CLI Demo Runtime Validation — 2026-09-24

Status: PASS FOR SOURCE PAYLOAD / NOT YET GATEWAY DIRECT_RUNTIME

## Request

```text
API: ka90005
Mode: demo
Date: 20260924
Basis: amount
Market: P00101
Interval: minute
Exchange: KRX
Pages: 1
```

## Result

Provider returned:

```text
return_code = 0
return_msg = 정상적으로 처리되었습니다
response_root = prm_trde_trnsn
```

The runtime payload contained the full documented row field family.

## Double-sign observation

Observed negative net fields:

```text
ndiffpro_trde_netprps
ndiffpro_trde_netprps_qty
all_netprps
```

Representative first-row values:

```text
ndiffpro_trde_sel       = 6988962
ndiffpro_trde_buy       = 6235489
ndiffpro_trde_netprps   = --753473

ndiffpro_trde_sell_qty  = 71488
ndiffpro_trde_buy_qty   = 57417
ndiffpro_trde_netprps_qty = --14071

all_sel                 = 7388558
all_buy                 = 6715131
all_netprps             = --673427
```

Arithmetic validation:

```text
6235489 - 6988962 = -753473
57417 - 71488 = -14071
6715131 - 7388558 = -673427
```

Interpretation: the observed double minus is a source-format quirk for negative net values in this demo payload. This observation is field-specific and sample-specific. No global string repair is authorized.

## Time caveat

The demo payload included `cntr_tm` values later than the local validation wall-clock time. Therefore this sample validates timestamp shape only. It does not validate freshness or real-time clock alignment.

## Promotion boundary

This sample verifies the Kiwoom demo REST source payload through `kiwoomcli`.

It does NOT yet verify:

- Gateway authentication wiring
- BaseRestCollector live path
- RawCaptureBuilder with live bytes
- SQLite persistence of the live provider response
- replay determinism

Therefore ka90005 remains below DIRECT_RUNTIME until a Gateway-owned Raw capture and replay check pass.
