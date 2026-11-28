# N2-E Four Operational Evidence Intake — 2026-11-28

Status: **INTAKE PREPARED — OPERATIONAL EVIDENCE NOT YET SUPPLIED**
Parent decision register: `docs/n2e/d1-deployment-decisions-register-v1.md`
Parent decision register base: `bb11cf7e6048872ea0902f1d049ae3275e3b0b3d`
Scope: collect deployment-owner decisions and sanitized evidence references for the four N2-E operating proof gates. This document does not approve a vendor, backend, key, endpoint, production configuration, or operational access.

## 0. Reuse policy

Reuse existing implementation and historical validation without rerunning or duplicating it:
- PR #125: synthetic Windows SQLite open-handle identity and read-only/WAL evidence (54 passed, 1 skipped at its recorded commit).
- PR #126: external Writer signer provider seam (7 passed).
- PR #132: Writer challenge and trust-record validation (19 passed).
- PR #133: Installer receipt verification contracts and Writer integration code; no production Installer/issuer/store/root has been provisioned.
- PR #134: Consumer signed Snapshot/Trust Context lifecycle (43 passed at exact recorded Head).
- PR #135: Runner composition (24 passed at exact Head `c7a5bfbe72bef3e73e3a4dd2fe792d5ff4981899`, owner-run Windows record).

These are historical, scope-limited proofs. They are not production evidence and are not aggregated into operational acceptance.

## 1. Evidence gate E1 — Consumer Trust Root and Snapshot source

### Existing controls to reuse
- `ConsumerTrustRoot`, `ConsumerTrustSnapshotSource`, `ConsumerTrustPolicy`, and `ConsumerTrustContext` contracts in `consumer/trust_snapshot.py`.
- Snapshot canonicalization, Ed25519 signature, audience, authority, freshness, key-status and revocation checks.
- Runner requires the Context for Market Capture and fails closed when no provider is installed.

### Required owner input
- Independently provisioned root identifier and public-key fingerprint (never private bytes).
- Authority, registry ID, Consumer audience/deployment binding.
- Authenticated read-only Snapshot source and its provenance.
- Snapshot freshness and clock-skew policy.
- Rotation/revocation procedure and sanitized evidence reference.

### Acceptance evidence
- Out-of-band root fingerprint confirmation.
- Sanitized authenticated source-read record.
- Valid signed Snapshot verification result and rejection evidence for wrong audience, stale/expired Snapshot, unknown/revoked key and unavailable source.
- No private key or credential in repository or logs.

**Current result: BLOCKED — deployment source, root, policy and approval not supplied.**

## 2. Evidence gate E2 — Protected durable revision CAS

### Existing controls to reuse
- `ConsumerTrustRevisionState.accept_revision(registry_id, audience, revision)` atomic contract.
- Manifest verifier commits revision only after signature, payload and expected DB path checks.
- Existing synthetic in-memory tests for replay/rejection and pre-CAS failure.

### Required owner input
- Selected protected state-store class and operational owner/administrative boundary.
- Atomic transaction/CAS semantics, key namespace and access-control model.
- Durability, restart, failover, backup/restore and emergency recovery procedures.
- Tamper-evident audit reference.

### Acceptance evidence
- Concurrent compare-and-advance proof with only one winner for same/stale revisions.
- Restart recovery preserving high-water mark.
- Replay and lower-revision rejection.
- Restore/failover proof that stale backup cannot lower the high-water mark.
- Evidence of access control and durable commit behavior.

**Current result: BLOCKED — no selected store, operational adapter or restore proof. No local JSON/SQLite substitute is introduced.**

## 3. Evidence gate E3 — Writer signing-key and Provider custody

### Existing controls to reuse
- PR #126 external `ManifestSignerProvider` contract.
- PR #132 independent public-key trust-record challenge verification.
- PR #133 signed Installer Receipt verification before Provider load, with separate trust roles.
- Existing Provider/Installer synthetic tests and policy documents.

### Required owner input
- Selected protected signing boundary and its approved operating model.
- Writer service identity and narrowly scoped sign permission.
- Provider distribution exact name/version and pre-install wheel SHA-256 provenance.
- Independent public-key fingerprint and key ID approval.
- Key lifecycle, rotation, revocation, recovery and audit records.
- Installer receipt issuer/root/source/storage evidence, where receipt-gated install is used.

### Acceptance evidence
- Sanitized attestation that the private key is non-exportable or an explicitly accepted alternative risk model is documented.
- ACL/permission record proving only the intended Writer identity can invoke signing.
- Provider artifact and dependency-lock provenance matching approved immutable identifiers.
- Challenge signature verified against independently approved public key.
- Rotation/revocation and denied-access test results.
- Audit record without private material, secret handles or credentials.

**Current result: BLOCKED — no production key/provider/installer provisioning or custody attestation supplied.**

## 4. Evidence gate E4 — Actual Writer/Consumer database identity

### Existing controls to reuse
- PR #125 Windows SQLite VFS open-handle identity implementation and synthetic same-file/mismatch/reconnect/read-only tests.
- PR #135 Manifest identity verification and Consumer Poller integration.
- Consumer read-only SQLite connection and physical identity comparison.

### Preconditions
- E1-E3 have passed for the approved deployment.
- Separate explicit, bounded authorization for the exact Windows hosts/processes and read-only observations.
- A maintenance/evidence window and rollback/stop conditions.
- No REST capture, Collector/Scheduler, order or account activity is included.

### Acceptance evidence
- Writer independently reports its already-open SQLite main-handle volume serial and file index.
- Consumer independently reports its already-open SQLite main-handle volume serial and file index.
- Both observations reference the same approved database identity and a common correlation/evidence bundle.
- Repeat after reconnect/reopen and approved process lifecycle check.
- Read-only behavior is evidenced; no operational DB/WAL/SHM mutation is performed by the proof.
- Evidence is sanitized; do not publish secret handles, credentials or raw private material.

**Current result: BLOCKED — no bounded operational authorization or live paired observations supplied.**

## 5. Evidence ledger

| Gate | Owner decision | Evidence reference | Technical review | Result |
|---|---|---|---|---|
| E1 Consumer Root/Snapshot | PENDING | NOT SUPPLIED | PENDING | BLOCKED |
| E2 Durable CAS | PENDING | NOT SUPPLIED | PENDING | BLOCKED |
| E3 Writer key/Provider custody | PENDING | NOT SUPPLIED | PENDING | BLOCKED |
| E4 Live DB handle identity | PENDING | NOT SUPPLIED | PENDING | BLOCKED |

Never place key bytes, secrets, tokens, passwords, raw handles, operational database content or unredacted sensitive logs in this repository. Store only non-secret evidence identifiers, fingerprints and sanitized outcomes.

## 6. Stop conditions

- No production provisioning, key generation/import/export, key read, credential read or secret-store access.
- No Gateway/Consumer start/stop/restart/reconfiguration.
- No operational SQLite/WAL/SHM or runtime_data access.
- No REST/OAuth/TR, live capture, Collector/Scheduler, account or order activity.
- No GitHub Actions.
- No change to `main`, PR #133, PR #134 or PR #135.
- PR #135 remains Draft and Market Capture remains disabled.
- If any trust source, state backend or physical identity evidence is unavailable, retain BLOCKED/NOT PROVEN; do not substitute synthetic fixtures.

## 7. Next collection order

1. User approves or rejects the proposed deployment decision records in the parent D1 register; unresolved values remain BLOCKED.
2. Collect E1 trust-root/source metadata and sanitized authentication evidence.
3. Collect E2 durable CAS adapter and failure/recovery evidence.
4. Collect E3 Writer key/Provider/Installer custody evidence.
5. Obtain separate bounded authorization for E4 and perform read-only paired-handle observation only after E1-E3 pass.
6. Project Lead reviews the exact evidence references; User makes final N2-E acceptance decision.

No implementation work is automatically authorized by completing this intake document.
