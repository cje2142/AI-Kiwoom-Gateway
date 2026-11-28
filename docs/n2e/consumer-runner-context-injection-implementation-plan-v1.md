# N2-E Consumer Runner Trust Context Injection — implementation plan

Date: 2026-11-28

## Status

Implementation slice is complete for this dedicated branch based on PR #134 Head `738d1ef18f635a0ab5f96c5914c04e6b3fa9a70f`.

Owner-run isolated Windows validation passed at Head `4aa800092febfedd58597d174f0c900a92b21a3a`: Python compile passed; the focused three-file pytest set reported 23 passed, 0 failed; and `git diff --check` passed. This result applies only to that exact Head. The later expected-DB-path-before-CAS change at current Head `c33852d77bd5633523032f18ab0528015babc379` still requires owner-run local validation. All validation is limited to synthetic/local tests. No production trust provider/backend is provisioned.

## Confirmed runtime path

1. `10_Ops/config/ops_config_v0.1.json` selects `09_Validation/tools/run_consumer_api.py`.
2. `10_Ops/scripts/restart_consumer.ps1` resolves and starts that runner.
3. `run_consumer_api.py:main()` parses CLI args and calls `build_consumer_runtime()` before invoking Uvicorn.
4. `build_consumer_runtime()` obtains a ConsumerTrustContext through the injectable factory only when Market Capture is requested.
5. The default factory is intentionally unavailable and fails before Manifest loading, App creation, Poller construction or Uvicorn startup.
6. An injected Context authenticates one Snapshot; the same Context and Verified Snapshot are passed to Manifest verification and App creation. Legacy pinned-key arguments are explicitly rejected for this N2-E path.

## Implementation boundary

### A. Separate trust provider from CLI parsing

Implemented: `build_consumer_runtime(...)` accepts explicit injectable factories for the Trust Context, runtime, app, poller and Manifest loader. The default Trust Context provider always fails closed. The injection seam is a Python function parameter, not a CLI option or deployment config. It must provide exactly:
- `ConsumerTrustSnapshotSource`
- independent `ConsumerTrustRoot`
- validated `ConsumerTrustPolicy`
- protected `ConsumerTrustRevisionState`

The Runner composition function accepts a `trust_context_factory` parameter, defaulting to an unavailable provider that raises `ConsumerTrustError`. Unit tests inject synthetic dependencies through that function parameter. The factory is not a CLI flag or ordinary config value. `main()` uses the unavailable provider unless separately supplied a deployment composition.

The Runner must not construct a production root from a public mutable JSON file, default key, environment guess, test fixture or repository constant. No production provider/backend ships in this slice unless separately approved and independently validated.

A missing provider is an unavailable trust boundary, not permission to fall back to the old static pinned-key trust path.

### B. Fail-closed mode behavior

- When `--market-capture-db` is absent, keep the existing localhost read-only API behavior; no Market Capture Poller is created.
- When `--market-capture-db` is present, require an injected valid ConsumerTrustContext before reading/verifying the Writer Manifest or constructing the Poller. Implemented in `build_consumer_runtime()`.
- Missing provider, invalid provider, Snapshot source outage, invalid Snapshot, unknown/revoked Writer key, invalid Manifest, rejected revision CAS, or DB path mismatch must stop Runner composition before Poller construction and before Uvicorn starts.
- No silent fallback to `pinned_public_keys` in the N2-E Market Capture path. The legacy CLI key options are retained only to return an explicit migration error.
- Keep execution disabled, orders unauthorized, localhost-only binding and existing read-only constraints.

### C. Single-context composition and ordering — implemented

For Market Capture startup, the same ConsumerTrustContext instance is supplied to:
1. `create_app(runtime, trust_context=context, verified_consumer_trust=verified_snapshot)`
2. `verify_writer_manifest(manifest, trust_context=context, verified_consumer_trust=verified_snapshot)`

The Runner reads one `VerifiedConsumerTrustSnapshot`, then passes the same `ConsumerTrustContext` and verified Snapshot to both `verify_writer_manifest(..., verified_consumer_trust=...)` and `create_app(..., verified_consumer_trust=...)`. The verifier does not reread the Snapshot on this path; it commits that exact Snapshot revision only after Manifest signature and payload validation. App health uses the same verified result. No revision is committed merely because the App starts.

The implemented Runner composition sequence is:
1. Validate CLI mode, required Market Capture options and localhost-only binding.
2. Obtain the injected Trust Context; otherwise fail closed.
3. Read and authenticate one signed Consumer Snapshot.
4. Resolve the approved repository-relative DB path lexically (no DB open).
5. Load the Writer Manifest.
6. Verify the Manifest signature and payload invariants using the same Context and already-verified Snapshot.
7. Compare the signed Writer Manifest DB path with the canonical Consumer DB path inside `verify_writer_manifest(..., expected_database_path=...)`, after signature/payload validation and before CAS. A mismatch raises `ManifestVerificationError` without consuming the Snapshot revision.
8. Commit the Snapshot revision with CAS only after signature, payload and expected DB path validation; then mint `VerifiedDatabaseIdentity`.
9. Construct the runtime and App, passing the same Context and Snapshot.
10. Construct `SQLiteMarketCapturePoller` with the verified identity; its startup poll verifies the physical Consumer SQLite HANDLE.
11. Return the completed composition; `main()` invokes Uvicorn only after this succeeds.

No Poller may be constructed before the Manifest is accepted and a `VerifiedDatabaseIdentity` exists. The Runner no longer performs a duplicate DB-path comparison after verifier return. A DB-path mismatch is rejected inside the verifier before CAS, App or Poller creation, and the direct verifier test asserts the revision high-water mark remains `0`. No revision CAS is committed before Manifest signature, payload and expected DB path validation.

## Compatibility policy

- Preserve the existing basic read-only Consumer endpoints when Market Capture is not requested.
- Do not claim those endpoints are globally authenticated or globally gated by Snapshot authentication alone.
- Legacy pinned-key verification must not be used for the N2-E Market Capture path. If a migration/compatibility mode is retained temporarily, it must be explicit, clearly labeled non-N2-E, and must not be selected by the production operations configuration by default.
- Do not change `10_Ops/config/ops_config_v0.1.json` in this slice to enable Market Capture or invent provider names/values.

## Tests added — synthetic coverage present; current Head validation pending

`08_Tests/unit/consumer/test_run_consumer_api_isolation.py` now contains 11 isolated tests, and `08_Tests/unit/consumer/test_manifest_signing.py` includes Snapshot reuse/binding coverage plus the expected-DB-path-before-CAS test. The runner isolation file has 11 tests and the Manifest signing file has 8 tests, for the following focused coverage:

- Market Capture without Context: fail before Manifest file loader, Poller factory and App factory.
- Invalid provider result and Snapshot source outage.
- Legacy static pinned-key CLI options rejected for the N2-E Market Capture path.
- Basic non-capture read-only App composition with no Trust Context.
- Synthetic success path passes the same Context and exact same Verified Snapshot to Manifest verifier and App; source is read once; Poller created after Manifest acceptance.
- Manifest failure and DB path mismatch prevent Poller/App creation; a direct verifier test proves a DB path mismatch is rejected before revision CAS and leaves the revision high-water mark at `0`.
- Manifest verifier reuses the already verified Snapshot without a second source read, requires the owning Context, and keeps CAS after Manifest payload validation.
- `main()` does not invoke Uvicorn on missing Context; ordinary non-capture path invokes injected Uvicorn runner only after successful composition.

All tests use synthetic objects and monkeypatched factories. They do not access actual Ops runtime paths, run Gateway/Consumer processes or open operational DB/WAL/SHM.

## Not included / operational blockers

- No production Trust Root public key, identifier, registry/authority/audience values, signing private key or custody mechanism.
- No real Snapshot distribution service/file source.
- No durable production revision-state/CAS backend.
- No production host/CLI secret-manager integration.
- No actual running Gateway/Consumer, open Writer/Consumer handles, operational DB/WAL/SHM, REST, live capture, Collector/Scheduler, account or order operations.
- No GitHub Actions, merge, PR #133 or main modification.

## Acceptance status

Implementation code and synthetic test coverage are present. Owner-run focused validation passed at earlier Head `4aa800092febfedd58597d174f0c900a92b21a3a`; the current Head `c33852d77bd5633523032f18ab0528015babc379` has not yet been locally revalidated. This does not prove production readiness. Until a production provider, independent Trust Root, real Snapshot source, protected persistent revision/CAS backend, signing-key custody and actual Writer–Consumer physical DB-handle identity are separately provisioned and proven, Market Capture via N2-E must remain unavailable. PR #135 remains Draft; PR #134 remains Draft; overall N2-E production acceptance remains **NOT PROVEN**.
