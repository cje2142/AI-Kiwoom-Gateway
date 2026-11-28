# N2-E E1–E3 — Evidence Owner Request and Intake Sheet

Date: 2026-11-28  
Parent: `docs/n2e/four-operational-evidence-intake-v1.md`  
Decision boundary: User-approved `environment=local`, `Root=separate`, `approval=design`. Production keys/secrets and production-system access remain prohibited without separate explicit authorization.

## Purpose

Turn the existing E1–E3 evidence gate checklist into a minimal owner-submission sheet. This is evidence intake only. It does not provision systems, select a vendor/backend, change code, or grant operational access.

Reuse existing implementation and tests. Do not recreate:
- E1: PR #134/#135 Consumer Trust Snapshot, Root/source interfaces, policy and fail-closed Runner integration; local synthetic result **49 passed** at exact PR #135 Head `c7a5bfbe72bef3e73e3a4dd2fe792d5ff4981899`, clean detached worktree (recorded in PR #140).
- E2: existing `ConsumerTrustRevisionState.accept_revision(registry_id, audience, revision)` contract and in-memory synthetic replay/pre-CAS tests.
- E3: PR #126 Writer signer provider contract, PR #132 trust-record challenge validation, PR #133 Installer Receipt verification design and existing synthetic tests.

Historical local test results are not production proof and are not added together to claim an operational gate pass.

## 1. E1 — Consumer Trust Root and Snapshot source

### Request from deployment/trust-authority owner

Provide only the following non-secret metadata and sanitized evidence references:

| Field | Required submission | Acceptable form |
|---|---|---|
| Root role | Consumer Snapshot signing Root | Fixed identifier |
| Root key ID | Immutable public key identifier | Text ID only |
| Algorithm | Ed25519 | Literal |
| Public-key fingerprint | SHA-256 of exact 32 raw public-key bytes | 64-hex fingerprint; never key bytes |
| Independent confirmation | How fingerprint was confirmed outside the Snapshot source and app package | Evidence reference / reviewer |
| Authority / registry | Consumer Snapshot issuing authority and registry IDs | Non-secret identifiers |
| Audience | Exact Consumer deployment audience | Non-secret identifier; do not expose host secrets |
| Source identity | Selected source class and immutable source identity | Product/class name and deployment reference; no credentials |
| Read-only proof | Evidence Consumer identity can retrieve but cannot write/replace Root or Snapshot | Sanitized ACL/authorization report |
| Snapshot evidence | One actual signed Snapshot verification outcome | Redacted result: key ID, revision, issue/expiry, digest, verifier outcome |
| Lifecycle | Activation, expiry, rotation, revocation and recovery evidence | Policy/document references |
| Time policy | Approved maximum age, clock skew and trusted-time basis | Explicit values and owner approval reference |

Never submit private keys, access tokens, passwords, secret handles, credential values, or credential-store exports to GitHub/chat.

### Evidence review checklist

- [ ] Root public-key fingerprint independently confirmed out of band.
- [ ] Root retrieval is independent of the Snapshot source and application package.
- [ ] Snapshot source is authenticated, read-only and Consumer-audience scoped.
- [ ] Actual signed Snapshot passes the existing verifier under the approved policy.
- [ ] Wrong audience, unknown/revoked key, malformed/duplicate JSON, stale/expired Snapshot, source outage and rollback are rejected.
- [ ] Issuer rotation/revocation and recovery evidence reviewed.
- [ ] Evidence bundle contains only sanitized non-secret metadata.

**Current status: BLOCKED.** No independent deployed Root, authenticated source, approved production policy, or actual signed operational Snapshot evidence has been supplied. The local design approval does not authorize production provisioning.

## 2. E2 — Protected durable Consumer revision CAS

### Request from platform/state-store owner

Do not choose or create a local JSON/SQLite substitute. The owner must identify and approve the protected state-store class and provide:

| Field | Required submission | Acceptable form |
|---|---|---|
| Store identity | Approved storage class and deployment identity | Non-secret service/resource identifier |
| Ownership boundary | Operational owner and administrative separation | Role/group names and approval reference |
| Consumer identity | Workload identity used for CAS | Non-secret identity reference |
| Namespace | Registry + audience revision namespace | Schema/key names; no credentials |
| Atomicity | How compare-and-advance is transactionally atomic | Vendor-neutral guarantee and sanitized config/evidence |
| Durability | Commit durability and restart recovery semantics | Design/restore evidence |
| Concurrency | Two writers competing for same/stale revision | Test output showing exactly one accepted transition |
| Rollback protection | Restore/failover cannot lower high-water mark | Sanitized restore/failover proof |
| Access control | Consumer can perform only required CAS operation | Sanitized policy/ACL evidence |
| Audit/recovery | Tamper-evident audit and recovery procedures | Document/evidence reference |

### Required acceptance observations

- [ ] Same revision and lower revision are rejected.
- [ ] Concurrent compare-and-advance permits only one winner.
- [ ] High-water mark survives process restart.
- [ ] Backup/restore/failover cannot roll state backwards.
- [ ] Consumer permissions are narrowly scoped.
- [ ] Audit evidence records registry, audience, prior/new revision and outcome without secret material.
- [ ] Existing verifier ordering remains: Manifest signature + payload + canonical DB path checks before CAS.

**Current status: BLOCKED.** Interface and synthetic in-memory tests exist; no approved protected store, operational adapter, or durability/restore proof exists. No adapter or backend is created in this request sheet.

## 3. E3 — Writer signing-key, Provider and Installer custody

### Request from Writer/Provider/Installer owner

Provide only non-secret custody attestations and immutable provenance references:

| Field | Required submission | Acceptable form |
|---|---|---|
| Writer identity | Exact service/workload identity allowed to request signatures | Non-secret service identity |
| Sign boundary | Approved signing provider/HSM/KMS/other boundary | Architecture and resource class |
| Key identity | Key ID, algorithm, public-key fingerprint | Non-secret identifiers/fingerprint only |
| Exportability | Whether private key is non-exportable; if not, approved exception/risk | Attestation; never export private material |
| Permissions | Evidence only the intended Writer identity can invoke signing | Sanitized ACL/policy |
| Provider artifact | Exact package/version and immutable artifact digest | SHA-256, package coordinates, lock reference |
| Trust record | Independent public-key trust-record challenge outcome | Sanitized signed challenge verification record |
| Installer provenance | Receipt issuer/root/source/storage references where receipt-gated install applies | Non-secret IDs and sanitized verifier result |
| Lifecycle | Rotation, revocation, recovery, denied-access and audit | Evidence references and outcomes |

Never retrieve, display, upload or request private key bytes, credential values, access tokens, secret handles, or credential-store exports. Do not access production secret stores under the current authorization.

### Required acceptance observations

- [ ] Signer provider is bound to exact approved Writer identity and immutable version.
- [ ] Public trust fingerprint is independently approved.
- [ ] Provider challenge is verified against the approved public record.
- [ ] Sign permission is narrowly scoped; unauthorized identity is denied.
- [ ] Key rotation and revocation are tested and auditable.
- [ ] Installer Receipt issuer/root/source and anti-rollback evidence are available where required.
- [ ] Logs and audit records contain no private or secret material.

**Current status: BLOCKED.** PR #126/#132/#133 contracts and synthetic evidence are reusable; no production key/provider/installer custody attestation has been supplied.

## 4. Submission and review workflow

1. Evidence owner returns one sanitized evidence bundle per gate, with a stable evidence ID, issuer, date/time, scope, immutable version/digest and reviewer contact/role.
2. Project review checks completeness against the gate checklist and records PASS/FAIL/INSUFFICIENT without copying secrets into repository history.
3. Any missing evidence remains BLOCKED; a design document, synthetic fixture or owner assertion alone cannot substitute for the requested runtime/administrative proof.
4. User makes the final gate decision. A gate is not accepted merely because its documentation or implementation exists.
5. E4 remains out of scope until E1–E3 pass and separate bounded read-only authorization is granted.

## 5. Explicit scope stops

This document authorizes no:
- production key generation/import/export/read/rotation/revocation;
- secret-store or Windows Credential Manager access;
- production Snapshot issuer/source connection or publication;
- protected CAS backend selection/provisioning;
- Writer signing service or Installer changes;
- Gateway/Consumer process, operational DB/WAL/SHM/runtime_data, REST, capture, Collector/Scheduler, account or order operation;
- GitHub Actions;
- `main`, PR #133, PR #134 or PR #135 modification or merge.

Market Capture remains disabled. PR #135 remains Draft. Overall N2-E operational acceptance remains **NOT PROVEN** until the actual E1–E3 evidence is independently supplied and accepted.
