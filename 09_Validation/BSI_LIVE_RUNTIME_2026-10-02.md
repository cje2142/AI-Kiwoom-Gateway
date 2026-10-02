# BSI Live Runtime Validation — 2026-10-02

Status: PASS / CURRENT-LIVE INPUT PATH VERIFIED

## Environment

- Kiwoom OpenAPI+: connected
- ServerType: PRODUCTION
- Front future: A016C000 / F 202612
- RealtimeRegistered: true
- ExecutionEnabled: false

## Runtime evidence

A bounded sample of current futures order-book events was read from the existing localhost Gateway adapter.

Observed current order-book sample:
- source_time: 12:39:58
- total_bid_size / FID125: 1128
- total_ask_size / FID121: 634
- paper-form BSI: 1128 / (1128 + 634) = 0.6401816118
- baseline directional classification: LONG
- adapter_sequence: 135184
- source_verification: VERIFIED_DIRECT_FID_REGISTRY
- sample order-book events inspected: 390

This is a transport/field-semantics validation sample only.
It is NOT an OPEN+5/+10/+15 strategy result and must not be counted as a paper or modern strategy trade.

Local raw validation artifact:
- runtime_data/validation/bsi_live_runtime_20261002.json
- raw runtime data remains local/gitignored.

## Conclusion

Current/live Kiwoom OpenAPI+ -> Gateway path directly provides the two fields required by the paper-form BSI:
- total bid resting quantity: FID125
- total ask resting quantity: FID121

No KRX API is required for current/live BSI collection.

Historical 2001-2018 reproduction remains a separate question.
OPT50010/11 local definitions were found, but arbitrary historical-date reach is not yet verified.

## Probe note

The standalone research probe compiled and self-tested, but a separate OCX process did not reuse the already logged-in Gateway adapter session. To avoid unnecessary duplicate login/session disruption, the currently logged-in adapter was left untouched.
