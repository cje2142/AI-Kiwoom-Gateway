# N2-E E1 — Consumer Trust Root and Snapshot Source Readiness

Date: 2026-11-28
Status: **TECHNICAL DESIGN READY — DEPLOYMENT ROOT/SOURCE NOT PROVISIONED**
Parent evidence intake: `docs/n2e/four-operational-evidence-intake-v1.md`
Implementation reuse base: PR #135 Head `c7a5bfbe72bef3e73e3a4dd2fe792d5ff4981899`

## 1. Scope and decision boundary

This document prepares only E1: the Consumer's independent Trust Root and authenticated read-only Snapshot source.

It does not:
- generate, store, publish or install a production key;
- choose a production source, endpoint, account, hosting product, key service or storage product;
- set registry, authority, audience, maximum-age or clock-skew production values;
- access credentials, secret stores, Windows Credential Manager, Gateway/Consumer processes or operational DB;
- enable Market Capture or change the Consumer Ops configuration.

The User remains the final authority for deployment and production access. Technical recommendations below are proposals, not approvals.

## 2. Existing implementation to reuse

At PR #135 Head:
- `consumer/trust_snapshot.py` already defines `ConsumerTrustRoot.get_public_key(key_id)`.
- `ConsumerTrustSnapshotSource.read_snapshot()` is the read-only source protocol.
- `ConsumerTrustPolicy` validates exact registry ID, authority ID, audience, maximum Snapshot age and clock skew.
- `ConsumerTrustContext` requires the Snapshot source, independent Trust Root, policy and revision-state adapter.
- Snapshot verification checks canonical signed bytes, Ed25519 signature, authority/audience, issue/expiry/freshness and Writer key status/validity.
- The Runner accepts an explicitly injected `ConsumerTrustContext`; its default provider intentionally fails closed.
- Consumer ops config remains Market Capture disabled.

No second parser, verifier, public-key pin format, or static-key fallback should be added for E1.

## 3. Recommended trust separation

Use a Consumer-specific Root and Consumer-specific Snapshot authority/audience. Do not reuse or inherit the Writer Manifest key, Writer Provider challenge key, Installer Receipt key, release signing key, or application/package trust.

The Consumer Root should be a public verification key obtained through an independently approved deployment channel. The private signing key for Consumer trust Snapshots belongs to the separate issuing authority and must never be placed in this repository or Consumer runtime.

### Root identity record (non-secret)

The operational evidence record should contain only:
- trust-root role: Consumer Snapshot signing;
- immutable root key ID;
- algorithm: Ed25519;
- SHA-256 fingerprint of the exact 32 raw public-key bytes;
- public-key provisioning method and independent confirmation reference;
- issuer/authority identity and approval/change reference;
- activation time, validity/retirement state, rotation predecessor/successor and revocation reference;
- evidence bundle ID and reviewer outcome.

Never publish private-key bytes, secret handles, tokens or credential values.

## 4. Snapshot source contract

The deployment-owned source adapter must:
1. Read exactly one current signed Consumer Snapshot as typed data or canonical UTF-8 JSON parsed by the existing parser.
2. Be authenticated independently from the Snapshot's own signature check. Transport/source authentication is not a substitute for the Root signature.
3. Be read-only to the Consumer runtime.
4. Be audience/deployment scoped. A Writer registry or general shared feed cannot silently become the Consumer authority.
5. Return bounded data and explicit failure; no "latest unsigned" or mutable local fallback.
6. Preserve exact signed bytes/canonical payload semantics; reject duplicate fields, malformed encoding and ambiguous versions.
7. Expose safe provenance metadata: source identity, immutable version/ETag or revision reference, retrieval timestamp, content digest and outcome. Do not expose secrets.
8. Fail closed on timeout, authorization failure, source tampering, malformed data, stale/expired Snapshot, wrong audience, unknown Root ID, invalid signature or rollback.
9. Never silently accept an expired cached Snapshot. Any cache policy must be separately approved and bounded by the signed validity and policy freshness.
10. Keep Root retrieval independent: the Snapshot source must not be able to supply or replace its own trust anchor.

The adapter must implement the existing `ConsumerTrustSnapshotSource` protocol. The Root resolver must implement `ConsumerTrustRoot`. They are deployment composition components, not new CLI flags or values guessed from ordinary config/environment variables.

## 5. Proposed deployment-neutral sequence

1. The User selects and approves a deployment/source model through the D1 register.
2. The Consumer Root public key and fingerprint are provisioned independently of the application package and Snapshot source.
3. The Snapshot issuer publishes a signed Consumer-specific Snapshot.
4. The read-only source adapter retrieves that exact Snapshot for the Consumer deployment.
5. The Consumer obtains the matching Root public key from the independent Root resolver.
6. Existing `ConsumerTrustContext.read_verified_snapshot()` verifies signature, policy claims, freshness and records.
7. Existing Manifest verifier later validates the Writer Manifest and commits revision through the separately supplied durable CAS adapter.
8. Any missing or invalid dependency fails closed; no Market Capture Poller is built.

E1 does not pass until Root and source evidence are both independently verified. E1 does not by itself satisfy E2 durable CAS or E3 Writer signing-key custody.

## 6. Required owner decisions

These decisions are mapped to the parent D1 register and remain unapproved until explicit user decision:

| D1 item | Required choice/evidence | Status |
|---|---|---|
| D1-01 | Deployment boundary and process identity for Consumer | BLOCKED |
| D1-13 | Trusted time source, max Snapshot age, clock skew and validity policy | BLOCKED |
| D1-15 | Independent Consumer Snapshot Root, registry/authority/audience and read-only source | BLOCKED |
| D1-16 | Consumer trust authority separation, rotation/revocation and recovery | BLOCKED |
| D1-17 | Evidence retention and review/reference scheme | BLOCKED |
| D1-18 | Revocation propagation target and offline fail-closed behavior | BLOCKED |
| D1-20 | Bounded operational evidence authorization and acceptance authority | BLOCKED |

Technical recommendation: retain the existing Windows deployment as a candidate for a bounded local integration only; use a dedicated Consumer-specific signing authority and independently provisioned public Root; use an authenticated read-only, deployment-scoped Snapshot source; keep Root resolver separate from Snapshot source; keep production numeric policies undecided until explicitly approved.

Rejected for E1:
- Root key embedded in source code, repository JSON, ordinary mutable config, CLI or environment guess;
- Snapshot signed by the same key used for Writer Manifest, Provider challenge or Installer Receipt;
- Consumer accepting Writer-supplied registry as its trust authority;
- a local file written by the Consumer runtime as the production authority;
- synthetic test Root, ephemeral key or in-memory fixture promoted to production;
- unsigned latest pointer or stale cached Snapshot fallback.

## 7. Acceptance evidence checklist

### Root
- [ ] Owner-approved Consumer trust authority and Root key ID.
- [ ] Public-key fingerprint independently confirmed out of band.
- [ ] Proof that Root public key is delivered independently of Snapshot source and app code.
- [ ] Root custody, access, activation, rotation, revocation and recovery records for the issuer side.
- [ ] Consumer deployment identity/audience binding verified.

### Source
- [ ] Selected source and source identity approved in D1.
- [ ] Read-only Consumer workload authorization verified.
- [ ] Authenticated retrieval and integrity/provenance evidence recorded.
- [ ] Snapshot source read outcome, immutable version/revision and content digest recorded.
- [ ] Unavailable, tampered, malformed, stale, expired and wrong-audience cases fail closed.
- [ ] Source cannot supply or modify the Consumer Root.

### Existing verifier integration
- [ ] Same approved Context reaches Runner and Manifest verifier.
- [ ] The same authenticated Snapshot instance is reused; source is read once per startup.
- [ ] No legacy pinned-key fallback for N2-E Market Capture.
- [ ] Invalid/missing E1 dependency prevents Manifest acceptance, identity minting, Poller construction and Uvicorn startup.
- [ ] Exact PR Head local tests and diff-check recorded after any implementation changes.

### Audit
- [ ] Non-secret Root fingerprint, key ID, Snapshot revision/digest, source version, retrieval timestamp, policy ID/revision and result recorded.
- [ ] No private keys, access tokens, passwords, raw secret handles or production payloads recorded.

## 8. Current evidence status

| Evidence | Status |
|---|---|
| Snapshot schema and canonical signature verification | IMPLEMENTED; synthetic tests reused |
| Root lookup protocol | IMPLEMENTED as interface only |
| Snapshot source protocol | IMPLEMENTED as interface only |
| Policy validation | IMPLEMENTED as generic typed contract; production values not selected |
| Runner fail-closed wiring | IMPLEMENTED and owner-run focused tests recorded at PR #135 Head |
| Independent production Root | NOT PROVISIONED / NOT PROVEN |
| Authenticated read-only production Snapshot source | NOT IMPLEMENTED / NOT PROVEN |
| Production policy/authority/audience approval | NOT APPROVED |
| Issuer custody and rotation/revocation evidence | NOT SUPPLIED |
| E1 operational acceptance | **BLOCKED / NOT PROVEN** |

## 9. Stop rules

Until the User explicitly approves the relevant D1 choices and separately authorizes bounded provisioning:
- do not generate, import, read, export, rotate or revoke production keys;
- do not read credential stores or secret services;
- do not create a live Snapshot issuer or publish a production Snapshot;
- do not alter Ops config, Runner defaults or Market Capture setting;
- do not start/stop/restart Gateway/Consumer;
- do not access operational DB/WAL/SHM/runtime_data;
- do not run REST, capture, Collector/Scheduler, account or order operations;
- do not run GitHub Actions;
- do not merge or modify `main`, PR #133, #134 or #135.

**E1 stays NOT PROVEN until Root provisioning, source authentication and actual signed Snapshot evidence are supplied and independently reviewed.**
