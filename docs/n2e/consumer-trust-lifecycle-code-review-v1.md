# N2-E Consumer Trust Lifecycle — code review addendum

Date: 2026-11-28

## Change reviewed

Branch: `codex/n2e-consumer-trust-lifecycle-implementation-20261128`

This is an isolated implementation slice based on the prior trust-lifecycle design branch. It adds:
- typed Consumer-owned trust records and signed snapshot object;
- canonical JSON encoding and parser duplicate-key rejection;
- injected independent Ed25519 snapshot trust root;
- registry, authority, audience, issued/expiry/maximum-age checks;
- key record algorithm/length/status/validity/provenance checks;
- injected monotonic revision state protocol and replay/rollback rejection;
- exact Consumer Manifest key lookup limited to active valid Ed25519 records;
- synthetic-only tests and implementation-scope documentation.

## Review findings

### R1 — Integration gate intentionally remains open

The existing `verify_writer_manifest()` has not yet been migrated to consume `ConsumerTrustSnapshotSource` and the trust verifier. Existing pinned-key call sites therefore remain active. This branch is an interface/model slice, not completion of Consumer lifecycle integration.

**Required next:** inventory every call site; redesign the single verification function to require an authenticated Consumer snapshot and policy; ensure verification failure never calls `_verified_database_identity()`; remove production static-pin fallback while keeping a clearly isolated offline test adapter.

### R2 — Trust snapshot sequence commit ordering needs an atomic acceptance design

Current interface exposes separate `highest_accepted_revision()` and `accept_revision()` methods. The implementation reads the previous revision before signature record resolution and commits the new revision within snapshot validation. A production implementation must provide atomic compare-and-set and must avoid accepting a snapshot revision before the requested Manifest key has passed ACTIVE/validity checks and the Manifest signature/payload/physical identity all pass. Otherwise an unusable but authenticated higher snapshot could advance the high-water mark and cause availability denial.

**Required next:** make validation pure; then have the single Consumer acceptance transaction commit revision only after all trust and Manifest checks are successful, with atomic CAS. Protocol should clearly specify concurrency and idempotent retry semantics.

### R3 — Structural model validation needs stricter types

The parser currently constructs dataclasses without validating every scalar's type before object construction. Direct callers can also construct dataclasses with mutable/noncanonical values. Before integrating into the acceptance path, add exact type/range checks for schema_version, string identifiers, positive non-boolean revision, timestamps, record string fields, and optional predecessor/successor/revocation references. Reject duplicate records, malformed ordering if canonical ordering is required, and any invalid signature envelope at construction or verification.

### R4 — Canonical signed payload excludes signature envelope but has no explicit domain separator

The payload serialization is deterministic, but the Ed25519 message currently contains only canonical JSON. Add a fixed Consumer Trust Snapshot domain prefix and version marker before integrating to prevent cross-protocol signature reuse. This is a new contract detail and must be reflected in the snapshot contract.

### R5 — Public trust root and monotonic persistence remain deployment-only

Protocols are injection points; no production root, source or persistent monotonic state is selected or implemented. This is intentional. Do not add environment-variable or ordinary config fallback.

## Positive boundaries

- No production trust root, key, secret, credentials, process, operational database, live request, collector, scheduler, or order was used.
- Existing `VerifiedDatabaseIdentity` physical SQLite open-handle check is untouched.
- Writer Trust Registry and PR #133 are not modified.
- No Actions were run.
- Overall N2-E remains **NOT PROVEN**.

## Review disposition

**CODE SLICE: PARTIAL / NOT READY FOR PRODUCTION INTEGRATION.** Continue with R1–R4 on this isolated branch and owner-run synthetic Windows validation before requesting review.
