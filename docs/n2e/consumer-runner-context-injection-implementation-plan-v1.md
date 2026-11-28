# N2-E Consumer Runner Trust Context Injection — implementation plan

Date: 2026-11-28

## Status

Implementation-slice proposal on a dedicated branch based on PR #134 Head `738d1ef18f635a0ab5f96c5914c04e6b3fa9a70f`.

This plan defines the production Runner composition boundary and fail-closed behavior. It does not provision or pretend to provision production trust material.

## Confirmed runtime path

1. `10_Ops/config/ops_config_v0.1.json` selects `09_Validation/tools/run_consumer_api.py`.
2. `10_Ops/scripts/restart_consumer.ps1` resolves and starts that runner.
3. `run_consumer_api.py:main()` parses CLI args and composes bridges, the FastAPI app and optional Market Capture poller.
4. The current Runner calls `create_app(runtime)`; it does not pass a ConsumerTrustContext.
5. The current optional Market Capture path loads legacy pinned Writer public keys and calls `verify_writer_manifest(..., pinned_public_keys=...)`.
6. PR #134 adds `ConsumerTrustContext` support to `create_app()` and `verify_writer_manifest()`, but no production Runner passes it.

## Implementation boundary

### A. Separate trust provider from CLI parsing

Add an explicit, injectable Runner composition interface/factory. It must provide exactly:
- `ConsumerTrustSnapshotSource`
- independent `ConsumerTrustRoot`
- validated `ConsumerTrustPolicy`
- protected `ConsumerTrustRevisionState`

The Runner composition function should accept a `trust_context_factory` parameter (defaulting to an unavailable provider that raises `ConsumerTrustError`) so unit tests can inject synthetic dependencies without making an ephemeral provider discoverable or usable in the production process. The factory is a Python composition seam, not a CLI flag or ordinary config value. `main()` uses the default unavailable provider unless a separately approved deployment composition supplies one.

The Runner must not construct a production root from a public mutable JSON file, default key, environment guess, test fixture or repository constant. No production provider/backend ships in this slice unless separately approved and independently validated.

A missing provider is an unavailable trust boundary, not permission to fall back to the old static pinned-key trust path.

### B. Fail-closed mode behavior

- When `--market-capture-db` is absent, keep the existing localhost read-only API behavior; no Market Capture Poller is created.
- When `--market-capture-db` is present, require an injected valid ConsumerTrustContext before reading/verifying the Writer Manifest or constructing the Poller.
- Missing provider, invalid provider, Snapshot source outage, invalid Snapshot, unknown/revoked Writer key, invalid Manifest, rejected revision CAS, or DB path mismatch must stop Runner composition before Poller construction and before Uvicorn starts.
- No silent fallback to `pinned_public_keys` in the N2-E Market Capture path.
- Keep execution disabled, orders unauthorized, localhost-only binding and existing read-only constraints.

### C. Single-context composition and ordering

For Market Capture startup, the same ConsumerTrustContext instance is supplied to:
1. `create_app(runtime, trust_context=context)`
2. `verify_writer_manifest(manifest, trust_context=context)`

For the implementation slice, the Runner obtains one `VerifiedConsumerTrustSnapshot` from `context.read_verified_snapshot()` and passes this verified result into an internal Manifest-verification helper together with the same `ConsumerTrustContext` (for revision state). The public `verify_writer_manifest(..., trust_context=...)` API remains available and continues to read/verify the current Snapshot itself for standalone callers. The internal helper must not reread the Snapshot; it commits the exact already-verified snapshot revision only after Manifest signature and payload validation. The App startup path must accept an optional preverified Snapshot result so health reflects the same Snapshot that authorized the Manifest. Do not advance revision merely because `create_app()` starts.

The accepted startup sequence is:
1. Validate CLI mode and read-only binding.
2. Obtain the injected trust provider/context; otherwise fail.
3. Read and authenticate signed Snapshot.
4. Load the requested Writer Manifest.
5. Resolve active Writer key from authenticated Snapshot.
6. Verify Manifest signature and payload/path invariants.
7. Atomically commit Snapshot revision (CAS).
8. Obtain `VerifiedDatabaseIdentity`.
9. Construct `SQLiteMarketCapturePoller`, which verifies the physical Consumer SQLite HANDLE.
10. Create/serve the app with trust status and poller state.
11. Start Uvicorn.

No Poller may be created before step 8. No revision CAS may be committed before step 6.

## Compatibility policy

- Preserve the existing basic read-only Consumer endpoints when Market Capture is not requested.
- Do not claim those endpoints are globally authenticated or globally gated by Snapshot authentication alone.
- Legacy pinned-key verification must not be used for the N2-E Market Capture path. If a migration/compatibility mode is retained temporarily, it must be explicit, clearly labeled non-N2-E, and must not be selected by the production operations configuration by default.
- Do not change `10_Ops/config/ops_config_v0.1.json` in this slice to enable Market Capture or invent provider names/values.

## Tests required

All tests use temporary directories, synthetic Snapshot data, ephemeral keys and in-memory fake CAS only. They must not read actual ops runtime paths or connect to a running Gateway/Consumer.

1. No Market Capture request preserves the non-capture read-only app path.
2. Market Capture request with no Context provider fails before manifest file read, poller construction and Uvicorn startup.
3. Invalid context factory/provider fails closed.
4. Snapshot source outage/invalid signature fails closed before Manifest verification.
5. Manifest signature or safety payload failure does not commit revision CAS.
6. Revision CAS rejection prevents identity return and poller construction.
7. Successful synthetic flow passes the exact same context object to app creation and Manifest verification.
8. Poller construction occurs only after `VerifiedDatabaseIdentity` exists.
9. DB path mismatch prevents poller construction.
10. Legacy static pinned-key CLI inputs cannot activate the N2-E Market Capture path.
11. Uvicorn is never called on any fail-closed path.

## Not included / operational blockers

- No production Trust Root public key, identifier, registry/authority/audience values, signing private key or custody mechanism.
- No real Snapshot distribution service/file source.
- No durable production revision-state/CAS backend.
- No production host/CLI secret-manager integration.
- No actual running Gateway/Consumer, open Writer/Consumer handles, operational DB/WAL/SHM, REST, live capture, Collector/Scheduler, account or order operations.
- No GitHub Actions, merge, PR #133 or main modification.

## Acceptance status

This plan is not implementation evidence. Until a production provider and persistent protected revision backend are separately provisioned and proven, Market Capture via N2-E must remain unavailable. PR #134 remains Draft and overall N2-E acceptance remains **NOT PROVEN**.
