# Consumer Bundle Interleaving Characterization — 2026-10-12

## Status
The isolated Gateway draft PR now contains a deterministic synthetic test that invokes the real `ConsumerRuntime.ingest_event()` path between an outer bundle read's cached snapshot acquisition and its quality/feature read.

- Draft PR: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/1
- Branch: `test/consumer-bundle-interleaving-2026-10-12`
- Latest test commit: `0d524b431e51dd5094b33feefb71568b950cab3a`
- Test: https://github.com/cje2142/AI-Kiwoom-Gateway/blob/test/consumer-bundle-interleaving-2026-10-12/08_Tests/integration/test_consumer_bundle_interleaving.py
- Current test blob: `b508bdf29f00619fa2ea9f61c491cef79e07d57a`

## What the synthetic test models
1. Accept a trade and first orderbook event.
2. Call `bundle()`; its `current_payload()` reads the cached snapshot.
3. Before the outer call reads quality/features, inject a second accepted orderbook through `ConsumerRuntime.ingest_event()`.
4. Assert the outer call still has the prior snapshot's best bid/microprice while its feature member reports the newer book's microprice; snapshot generation has advanced during the interleaving.

Expected synthetic values are old snapshot best bid 99.0 and microprice 100.5, versus newer feature microprice 110.8. The test is deterministic and uses no live market/Gateway data.

## Interpretation
This demonstrates a source-level path for a mixed-generation response under an event interleaving. It does not prove that this occurred in a live process and does not decide whether the API contract should require atomic generation alignment or explicitly permit independently as-of fields.

## Validation limits
The test file was fetched back from GitHub and verified. No CI workflow run or commit status check was returned for the latest test commit; the test has not been executed in a confirmed Python environment. Do not call it passing until a run confirms it.

## Recommended next step
1. Execute this test and existing Consumer API tests in CI or an isolated local test environment.
2. Decide/document the consistency contract.
3. If atomic alignment is required, design an immutable snapshot envelope with component generation/sequence metadata and regression tests.
4. If independent as-of semantics are intended, document the contract and add component timestamps/lineage where supported.

## Safety boundary
Test and documentation only. No production runtime code changes, live Gateway/Adapter calls, restarts, configuration changes, orders, signing, publishing, or deployment. Preserve `read_only=true`, `execution_enabled=false`, and `orders_authorized=false`.
