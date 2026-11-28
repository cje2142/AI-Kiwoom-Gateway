# N2-E Consumer Runner Trust Context Injection — implementation plan

Date: 2026-11-28

## Status

Implementation slice is complete for this dedicated branch based on PR #134 Head `738d1ef18f635a0ab5f96c5914c04e6b3fa9a70f`.

Owner-run isolated Windows validation passed at Head `09e899fe18ce7872d9a4c0339956d4a0c1aaa23e`: Python compile passed; the focused three-file pytest set reported 24 passed, 0 failed, 5 non-fatal warnings; `git diff --check` passed; and the isolated worktree was clean. This result applies only to that exact Head. A subsequent cleanup commit removing an unused legacy verifier helper is present at the current branch Head and requires a fresh owner-run compile, focused pytest and diff-check. All validation remains synthetic/local. No production trust provider/backend is provisioned.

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

## Tests added — synthetic coverage present; last owner-run Head passed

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

## Final code review and operational proof status

### Code-level review — reviewed, limited to the changed integration slice

- Runner fails closed by default because `_unavailable_trust_context_factory()` has no production provider configured.
- Market Capture rejects legacy pinned Writer key arguments; requires a `ConsumerTrustContext`; authenticates one Snapshot; verifies the signed Writer Manifest and canonical DB path before revision CAS; then builds the App and Poller with the same Context/Snapshot and verified identity.
- The obsolete `_load_expected_database_identity()` helper, which retained a second post-CAS path check, was removed because it had no call sites. The verifier is the single DB-path enforcement point.
- `create_app()` reports trust state through `/health` and disables Market Capture diagnostics when the trust state or Poller is unavailable. The ordinary read-only Consumer API endpoints remain available without global authentication; this slice does not claim they are globally protected by the N2-E Snapshot.
- The Poller opens the DB with SQLite read-only/URI flags and `PRAGMA query_only=ON`; it compares the physical identity obtained from its own SQLite main-file HANDLE with the signed Writer identity, and checks identity again on each read connection. The source-level path is reviewed, but no production Writer/Consumer HANDLE pair was opened or proven in this work.

### Owner-run validation

Latest completed owner-run Windows validation: Head `09e899fe18ce7872d9a4c0339956d4a0c1aaa23e`; py_compile PASS; focused pytest 24 passed / 0 failed (5 non-fatal warnings); diff-check PASS; worktree clean. The subsequent cleanup commit removing the unused helper has not yet been owner-run. The current branch Head must be revalidated before treating the final PR state as locally validated.

### N2-E operational proof register

| Evidence item | Current state | Required acceptance evidence |
|---|---|---|
| Runner trust-context composition and fail-closed default | Implemented; synthetic tests passed at `09e899f` | Re-run focused tests at current Head; inspect approved deployment wiring |
| Consumer Trust Snapshot source | Contract only; no production source | Read-only source, availability/rotation behavior, provenance and recovery evidence |
| Independent Trust Root | Contract only; no production root | Out-of-band root provisioning, immutable identity, rotation/revocation control and custody record |
| Trust Policy values | Synthetic policy only | Approved registry/authority/audience, max age and clock-skew values with owner approval |
| Persistent anti-rollback revision CAS | Protocol only; test fakes are in-memory | Durable protected backend proving atomic monotonic compare-and-advance across restart/concurrency/rollback cases |
| Writer signing-key custody | Not proven | Private-key protection, access control, rotation/revocation and audit evidence; no private key in repository |
| Signed Writer Manifest | Synthetic signature tests only | Real Writer-generated signed Manifest with trusted key lifecycle and verified provenance |
| Canonical DB path binding | Code-level path equality and negative test | Deployment path/alias/symlink semantics and approved canonical path confirmed |
| Physical Writer–Consumer SQLite identity | HANDLE comparison implemented in Poller/identity layer; no production pair tested | Independent Writer and Consumer open-handle observations match on Windows volume serial + file index; repeat across connection lifecycle/restart |
| Read-only DB access | Read-only flags and query_only in source | Runtime proof no writes, no WAL/SHM mutation outside explicitly approved read behavior |
| Market Capture source freshness and lineage | Synthetic tests / existing validation gates only | Real source-time semantics, received_at freshness, payload hash/size and lineage verified with captured evidence |
| End-to-end operational capture | Not run | Approved production-like run with provider, root, durable CAS, signed Manifest and physical handle match; no trading execution |
| REST / Collector / Scheduler / order side effects | Not exercised in this slice | Separate scope-specific authorization and evidence; not required to claim this slice's implementation-only status |

### Acceptance status

The code-level Runner injection slice is implemented and its focused synthetic tests passed at the previously validated Head. The current cleanup Head still awaits owner-run revalidation. Production N2-E acceptance remains **NOT PROVEN**. Market Capture must remain unavailable until the missing trust source/root/policy, durable revision CAS, key custody and real Writer–Consumer physical DB-handle evidence are independently provided and reviewed. PR #135 remains Draft; PR #134 remains Draft; no merge or main change is part of this work.
