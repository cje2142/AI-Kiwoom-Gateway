# Post-Freeze Research Probe Cleanup — 2026-10-01

Status: PASS / PRODUCTION ADAPTER RESTORED / RESEARCH ARCHIVED

## Frozen source boundary

AI-Kiwoom-Gateway remains a Kiwoom-only shared infrastructure layer:
- Kiwoom REST
- Kiwoom OpenAPI+

No additional external market-data provider is part of the Gateway contract.

## Cleanup

Temporary F5 historical/rollover diagnostics were removed from the compiled Windows adapter:
- F5HistoricalProbe.cs
- F5RolloverProbe.cs
- probe-only CLI options
- probe-only no-bridge runtime branch
- probe calls from OpenApiHostForm

The code and investigation documents were preserved under:
- 10_Research/openapi_f5_probes/

They are not compiled and are not part of the v0.1 adapter CLI or runtime contract.

## Validation

- active adapter probe references: 0
- Windows adapter Release build: PASS / 0 errors
- adapter self-test: PASS
- full Gateway pytest regression: 354 passed
- execution/orders: DISABLED / NOT AUTHORIZED

This cleanup reduces post-freeze diagnostic surface without discarding research evidence.
