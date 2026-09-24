# OpenAPI+ Windows Adapter Batch 3 v0.1

Date: 2026-09-24  
Status: PASS / C# SELF-TEST + PYTHON BRIDGE REGRESSION VERIFIED

## Goal

Bridge every extracted futures realtime event into the cross-platform Python Core
without depending on broker-native APIs outside the Windows Adapter.

## Adapter event buffer

The C# adapter keeps a bounded 4096-event FIFO buffer.

`GET /futures/realtime/events?after_sequence=N&limit=500`

returns:

- oldest_sequence
- latest_sequence
- overflow_detected
- ordered events after N

This prevents the Core from relying on a single latest-value slot.

If the Core falls behind the bounded buffer, `overflow_detected=true` forces
continuity `RESET_REQUIRED`.

## Python Core

`OpenApiWindowsClient` is localhost-only and read-only.

`OpenApiFuturesCollector`:

- requests events after the last persisted adapter sequence
- preserves AdapterSequence as collector_sequence
- converts each adapter event into immutable Raw capture
- does no unit/sign normalization
- stops sequence advancement when persistence fails
- exposes CONTIGUOUS / RESET_REQUIRED

## Safety

No order method exists in this bridge. The client rejects non-local adapter URLs.


## Validation result

2026-09-24:

- self-contained win-x86 Adapter publish: PASS
- Adapter structural/FID/extractor/buffer self-test: PASS
- Python localhost client/Raw bridge focused tests: 5 PASS
- full repository regression: 101 PASS
- actual market-time OCX realtime validation: pending
