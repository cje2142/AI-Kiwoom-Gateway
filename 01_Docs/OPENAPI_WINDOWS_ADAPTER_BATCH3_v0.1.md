# OpenAPI+ Windows Adapter Batch 3 v0.1

Date: 2026-09-28
Status: PASS / PRODUCTION OCX RUNTIME + C# SELF-TEST + PYTHON BRIDGE VERIFIED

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

2026-09-24 offline baseline:

- self-contained win-x86 Adapter publish: PASS
- Adapter structural/FID/extractor/buffer self-test: PASS
- Python localhost client/Raw bridge focused tests: 5 PASS
- full repository regression at that checkpoint: 101 PASS

2026-09-28 Production:

- real OCX login: READY / ServerType=PRODUCTION
- front contract discovery: A016C000 / F 202612
- bounded realtime capture: 68 events (42 orderbook / 26 trade)
- AdapterSequence strictly increasing / unique / no overflow
- Normalizer+DQ DIRECT_RUNTIME replay: VERIFIED 68 / ACCEPT 68
- execution_enabled=false throughout
- Production validation: COMPLETE
