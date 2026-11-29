# N2-E Installer Receipt Issuance & Deployment Trust Architecture v1

Status: **DESIGN ONLY — no installer, signer, registry, storage backend, or deployment adapter selected or implemented**  
Date: 2026-11-27  
Design branch: `docs/n2e-installer-receipt-deployment-design-20261127`  
Parent baseline: `e5146a7a9a9ebaacbfe27123a0fa3b841ad1558c`

## 1. Purpose and scope

This document connects the existing Provider Installation Attestation Contract v1 to a concrete deployment-owned operating model. It defines actors, trust boundaries, issuance and publication sequence, runtime read path, state transitions, failure behavior, audit evidence, deployment decisions, and acceptance gates.

It does **not** select a vendor, install a Provider, issue a real receipt, provision a key, change Writer or Consumer runtime code, or establish operational N2-E acceptance.

Related contracts (normative sources remain independently maintained):
- `provider-installation-attestation-contract-v1.md`: receipt payload, cryptographic verification and Writer pre-load order.
- `provider-artifact-provenance-implementation-v1.md`: installed package metadata versus pre-install wheel provenance boundary.
- `provider-trust-policy-v1.md`: Provider allowlist, Writer signer self-check and role separation.
- `writer-trust-registry-integration-contract-v1.md`: Writer Manifest-signing public trust snapshot.
- `consumer-trust-lifecycle-integration-contract-v1.md`: independently authenticated Consumer manifest trust.
- `trust-lifecycle-implementation-gates-v1.md`: sequencing and stop rules.

Where this architecture describes process behavior, it is a proposed design; it is not evidence that any deployment component exists.

## 2. Trust domains and actors

| Actor | Responsibility | May hold private key? | Runtime trust |
|---|---|---:|---|
| Build/release process | Produces immutable wheel and dependency lock/build metadata | No receipt key | Not a runtime authority |
| Release authority | Authenticates approved release metadata/provenance | Separate release-signing key, protected | Not trusted merely because package metadata says so |
| Installer | Downloads, validates, hashes before installation, installs exact approved bytes | May request a receipt signature through a constrained signer; must not export key | Not trusted by Writer without receipt verification |
| Receipt signing authority | Issues deployment-bound installation receipts | Dedicated receipt-signing key, protected outside Provider package | Public verification key independently provisioned to Writer |
| Provenance store/service | Persists receipt and makes it retrievable | No signing private key required | Authenticated read-only Writer access |
| Deployment identity authority | Supplies deployment/environment/installation identity | No Provider-controlled identity | Independent input to Writer |
| Writer runtime | Verifies receipt before Entry Point load, verifies Manifest signer challenge | Manifest private key remains in separate Provider custody | Does not authorize Consumer |
| Writer Manifest trust authority | Publishes Writer-side public trust snapshot | Registry snapshot signing key, separate role | Independently verified by Writer |
| Consumer trust authority | Publishes Consumer-side public trust snapshot | Separate Consumer registry authority key | Independently verified by Consumer |
| Consumer runtime | Verifies actual Manifest and physical DB identity | No Writer trust inheritance | Final acceptance authority |

Required separation:
- Release-signing, installation-receipt signing, Writer Manifest-signing and trust-registry snapshot signing are separate cryptographic roles. A deployment may choose distinct key material and authorities for each role; key reuse across roles is prohibited by this design.
- The Provider package cannot supply its own approved hash, release root, receipt root, deployment identity, monotonic state or trust-registry snapshot.
- Writer self-check does not grant Consumer trust.
- Receipt authenticity does not by itself prove that the deployment still runs the same bytes; runtime installation identity and environment binding remain required inputs.

## 3. Proposed logical deployment components

The deployment is represented by these logical interfaces; their concrete products and hosting locations remain undecided.

1. **Approved Artifact Source** — immutable wheel and exact dependency-lock retrieval.
2. **Release Metadata Verifier** — validates release signature/attestation and build provenance against an independently provisioned release root.
3. **Installer Policy Resolver** — obtains a signed, audience-bound policy revision and validates source, artifact, package, version, platform and dependency lock allowlists.
4. **Pre-install Digest Stage** — hashes the exact wheel bytes before installation and binds the digest to filename, version, source and release metadata.
5. **Isolated Install Stage** — installs only verified wheel and approved locked dependencies into a uniquely identified deployment target.
6. **Receipt Issuer** — signs a canonical receipt after successful installation and deployment identity binding. It must not accept arbitrary caller-provided claims without matching them to verified installer evidence.
7. **Append-only Receipt Store** — retains receipt bytes, signature, issuer metadata and publication time with immutable receipt identity.
8. **Read-only Receipt Adapter** — exposes the exact receipt to Writer after authenticated caller/audience authorization; no Writer runtime write or issue capability.
9. **Writer Verifier** — uses the existing code contract to authenticate receipt and compare observed deployment context and installed Entry Point metadata before load.
10. **Protected Monotonic State** — atomically records accepted receipt sequence/identity per issuer and deployment, outside mutable application/package files.

These are architectural roles, not a claim that separate processes or services must be deployed. Co-location is acceptable only where threat modelling shows that trust boundaries, permissions and key custody remain independent.

## 4. End-to-end issuance protocol

### Phase A — policy and release authorization

1. Installer obtains one policy snapshot for the target deployment.
2. Policy verification checks schema, authority, signature, audience, freshness, monotonic revision, allowed source, package name/version, expected Entry Point, approved wheel digest or release constraint, dependency-lock digest and platform constraints.
3. Installer obtains the exact immutable release object and associated signed release metadata.
4. Release metadata verifier validates signature, signer role, build identity and provenance chain against the release trust root.
5. Any missing or ambiguous policy, root, source, release metadata or artifact identity aborts before installation.

### Phase B — pre-install artifact verification

6. Installer streams the downloaded wheel to a bounded staging file while computing SHA-256 over the exact bytes. The digest is computed before installation and is not reconstructed from installed site-packages.
7. Installer validates wheel filename, package name, version, platform compatibility and digest against authenticated release metadata and policy.
8. Installer validates the exact dependency lock artifact and its digest. Dependency resolution must not silently substitute unpinned versions or sources.
9. Installer rejects duplicate/conflicting distributions, unexpected Entry Points, unexpected dependency sources and artifacts outside the allowlist.
10. Staging artifacts are made immutable to the install step or re-opened and re-hashed immediately before installation so that a path/content substitution cannot occur between verification and use.

### Phase C — isolated installation and evidence binding

11. Installer allocates a unique installation ID and obtains deployment/environment identity from the deployment identity authority, not from Provider code or wheel metadata.
12. Installer installs only the verified wheel and approved dependency closure into the designated deployment target.
13. Installer verifies the installation result: installed distribution identity/version, expected Entry Point group/name/value, and consistency with the staged artifact and lock plan.
14. Installer produces a bounded installation evidence record: artifact digest, lock digest, source identity, release/build identity, installation/deployment/environment IDs, policy ID/revision, installer identity, timestamps and result.
15. Any post-install mismatch quarantines or marks the deployment ineligible; no receipt is issued.

### Phase D — receipt issue and publication

16. Receipt issuer constructs the exact v1 payload from validated evidence and approved policy. It must not accept arbitrary payload overrides from the Provider or Writer.
17. Issuer allocates a globally unique receipt ID and monotonic sequence scoped to issuer/deployment. Sequence allocation must be concurrency-safe and durable.
18. Issuer signs canonical payload bytes using the dedicated receipt-signing key. Private key bytes never enter the Provider package, Writer runtime, receipt, logs or ordinary application configuration.
19. Store persists the complete signed receipt atomically as immutable/append-only data and returns a durable publication identifier.
20. Store verifies read-after-write integrity against the committed receipt digest/ID. Only after durable publication does the deployment status transition to `RECEIPT_PUBLISHED`.
21. Installer/deployment controller marks the installation `ELIGIBLE_FOR_WRITER` only after publication is confirmed. A failure between install and publish leaves the installation ineligible.

**No Entry Point load is permitted based solely on successful package installation. Receipt publication and Writer verification are mandatory gates.**

## 5. Receipt state machine and idempotency

Proposed deployment states:

| State | Meaning | Allowed next states |
|---|---|---|
| `REQUESTED` | Installation request accepted, not yet trusted | `POLICY_VALIDATED`, `REJECTED` |
| `POLICY_VALIDATED` | Policy and release authority verified | `ARTIFACT_VERIFIED`, `REJECTED` |
| `ARTIFACT_VERIFIED` | Wheel and dependency lock digests verified | `INSTALLED`, `REJECTED` |
| `INSTALLED` | Exact artifact installed and post-install checks passed | `RECEIPT_SIGNED`, `QUARANTINED` |
| `RECEIPT_SIGNED` | Receipt generated but not yet durably published | `RECEIPT_PUBLISHED`, `QUARANTINED` |
| `RECEIPT_PUBLISHED` | Immutable receipt durably readable | `ELIGIBLE_FOR_WRITER`, `REVOKED` |
| `ELIGIBLE_FOR_WRITER` | Deployment may attempt runtime verification | `REVOKED`, `QUARANTINED` |
| `REVOKED` | Receipt/deployment no longer accepted for new loads | Terminal except audited replacement install |
| `QUARANTINED` | Verification/publication/install inconsistency | Terminal except controlled recovery |
| `REJECTED` | Request failed before trusted installation | Terminal |

Idempotency requirements:
- Same install request ID and identical verified artifact/policy input must return the same operation result, not mint multiple independent receipts.
- Reuse of an idempotency key with changed artifact digest, deployment context or policy revision is a hard conflict.
- Receipt ID uniqueness and issuer/deployment sequence allocation must be transactionally enforced.
- Retries after `RECEIPT_SIGNED` must publish the exact same signed bytes; they must not sign a different payload with the same receipt ID or sequence.
- Receipt replacement is a new receipt with a higher sequence and explicit supersedes/revocation linkage; historical receipts are not overwritten.

## 6. Writer runtime read protocol

1. Writer obtains deployment identity and installation identity from an independently managed deployment channel.
2. Writer requests exactly one receipt for that installation ID from the read-only adapter.
3. Adapter authenticates Writer workload identity and verifies that the request audience/deployment scope is permitted. It returns receipt bytes and stable receipt metadata only.
4. Writer verifies receipt schema, canonical encoding, signature and signing-key status using its independently provisioned receipt trust root.
5. Writer verifies issuer, audience, deployment, environment, installation, policy ID/revision, source, package/version, expected Entry Point, dependency-lock digest and time window.
6. Writer enforces receipt maximum age, clock-skew policy, sequence anti-rollback and receipt-ID replay protection using protected state external to mutable package/config files.
7. Writer enumerates the designated Entry Point group, requires exactly one candidate, verifies exact distribution metadata and target, then calls EntryPoint.load() and the factory only after all receipt and package checks pass.
8. Writer validates the returned Provider interface, performs the existing independent Manifest signer challenge against the Writer Manifest trust registry, then commits receipt sequence acceptance atomically only when the complete load/interface acceptance succeeds.
9. Failure at any step blocks signer resolution and subsequent Writer side effects. Error handling must not fall back to unsigned receipt, stale cache, package-declared trust root or legacy production pins.

**Ordering note:** Discovery is permitted after authenticated receipt, because the runtime must inspect the installed candidate. Provider code import/load and factory invocation are forbidden until exact installed metadata matches policy and the authenticated receipt.

## 7. Trust roots, key custody and rotation

Receipt signing:
- Dedicated receipt signing key, held by a deployment-selected protected key service or controlled signer boundary.
- Installer receives a narrowly scoped signing operation, not private-key export.
- Signing operation accepts only validated receipt payload claims and enforces issuer/deployment policy server-side.
- Key ID, algorithm, validity period, authority and immutable revocation history are independently published.
- Rotation publishes the successor public key to Writer trust before issuer cutover; overlap is explicit and time-bounded.
- Revocation and emergency recovery use a higher-authority signed revision with an audit reference.

Release signing and registry signing:
- Release-signing key authenticates artifact/build provenance; it cannot sign installation receipts or Writer Manifests.
- Writer/Consumer trust-snapshot signing authorities remain separate from receipt signing.
- Consumer separately authenticates its own snapshot and actual Manifest; it must not trust a Writer receipt or Writer challenge as a Consumer trust grant.

Anti-rollback:
- Receipt sequence state is keyed at least by issuer ID and deployment ID.
- State update is one atomic compare-and-set/transaction that rejects sequence <= highest accepted and duplicate receipt ID.
- State durability, backup, restore, failover and recovery semantics must be defined before deployment. Restoring an old backup must not silently lower the accepted high-water mark.
- If protected monotonic state is unavailable or inconsistent, runtime fails closed; no in-memory-only production fallback.

## 8. Storage, adapter and API security requirements

Receipt store:
- Append-only/immutable receipt records; no in-place updates or deletes by Writer.
- Encryption at rest and transport protection selected by deployment threat model.
- Retention and legal/audit retention policy defined by owner; expiry of trust validity does not imply deletion of evidence.
- Store metadata must bind receipt bytes to immutable receipt ID, issuer, deployment, sequence and publication timestamp.
- Reads must be strongly consistent for a just-published receipt, or return an explicit not-yet-visible result; never return a different latest receipt silently.

Read-only adapter:
- Writer identity authentication and per-deployment authorization.
- Exact installation-ID lookup; bounded response sizes and timeouts.
- No mutation, issue, revoke, policy update, or signing endpoints exposed to Writer.
- No cross-deployment lookup and no ambient credential fallback.
- Authenticated integrity of both receipt bytes and response metadata.
- Availability failure, authorization failure, malformed response, stale result or integrity mismatch fails closed.
- Cache, if later approved, is bounded by receipt expiry and max-age policy and cannot bypass anti-rollback/revocation checks.

Installer boundary:
- Separate permissions for artifact read, deployment install, receipt issue and receipt storage.
- Installer cannot alter Writer/Consumer trust snapshots or their roots.
- Writer cannot modify installed Provider artifacts, receipts, policy, trust roots or monotonic state.
- Provider cannot access installer controls or receipt signing interface.

## 9. Audit and evidence package

Each install operation should emit a tamper-evident evidence bundle containing:
- operation/idempotency ID and final state
- installer identity and version
- policy ID/revision and policy snapshot digest
- artifact source ID, immutable object/version identifier, wheel filename, wheel SHA-256
- release signer key ID and verification result
- build ID/commit and dependency-lock digest
- package name/version and exact Entry Point identity
- platform/architecture and installation target identity (non-secret)
- deployment/environment/installation IDs
- receipt ID, issuer ID, signing key ID, sequence and signed payload digest
- issue/publication timestamps and read-after-write outcome
- explicit pass/fail stage and stable failure category

Never record private key material, passwords, access tokens, raw secret handles, or sensitive credential values. Evidence should be exportable for offline review without giving the reviewer signing or deployment permissions.

## 10. Failure matrix and required behavior

| Failure | Installer behavior | Writer behavior |
|---|---|---|
| Policy missing, invalid, stale or wrong audience | Abort before download/install | Not applicable |
| Release signature/build provenance invalid | Reject/quarantine artifact | Not applicable |
| Wheel digest mismatch or staging TOCTOU | Reject before install | Reject receipt if digest binding mismatches |
| Lock digest/source/package/version mismatch | Reject before install | Reject receipt |
| Post-install metadata mismatch | Quarantine; issue no receipt | No Provider load |
| Receipt signer unavailable/invalid | Keep deployment ineligible | No Provider load |
| Receipt publication not durable/readable | Keep deployment ineligible | Fail closed on unavailable receipt |
| Wrong receipt audience/deployment/installation | No eligibility | Fail closed before Entry Point discovery |
| Invalid signature/revoked key/stale receipt | Not eligible | Fail closed before Entry Point discovery |
| Entry Point absent/duplicate/mismatched | Quarantine or investigate | Do not load candidate/factory |
| Factory or Provider interface invalid | Installation evidence retained; deployment not eligible | Do not commit accepted sequence |
| Anti-rollback store unavailable/rollback | No new receipt accepted | Fail closed; no volatile fallback |
| Adapter outage/tampered response | Keep published receipt; report read failure | Fail closed; no stale bypass |
| Writer registry challenge failure | Deployment remains installed but Writer signer unavailable | Stop before Writer side effects |
| Consumer trust rejection/DB identity mismatch | No impact on receipt history | Consumer rejects Manifest/identity independently |

## 11. Unresolved deployment decisions — owner input required

No implementation choice may be inferred from this design. Before building adapters, record explicit decisions for:

1. **Execution platform:** Windows service, managed host, container, or another controlled deployment boundary.
2. **Installer ownership:** which principal/process is authorized to install, and how its code/version is independently approved.
3. **Artifact source:** exact immutable package source and source authentication method.
4. **Release provenance:** release signer authority, build provenance format and verification root.
5. **Receipt issuer:** whether signer is a local protected service or separate authority; issuer identity and allowed claims.
6. **Receipt key custody:** selected protected key boundary, access-control approvers, audit, backup and emergency rotation.
7. **Receipt store:** immutable/append-only guarantee, read-after-write consistency, retention and outage behavior.
8. **Read-only adapter:** Writer workload authentication, per-deployment authorization, transport and response-integrity contract.
9. **Deployment identity:** authoritative source for deployment/environment/installation IDs and resistance to local package tampering.
10. **Monotonic state:** transactional compare-and-set semantics, durability, failover/backup/restore and recovery authority.
11. **Freshness/clock:** maximum receipt age, receipt lifetime, clock-skew allowance and trusted time source.
12. **Revocation:** propagation SLA, offline behavior and emergency deny process.
13. **Audit owner:** evidence retention, review authority and tamper-evidence requirements.
14. **Consumer separation:** independent Consumer trust authority and evidence channel; no automatic inheritance from Writer.
15. **Recovery:** safe rollback of a failed install without deleting immutable receipt/audit history or lowering monotonic state.

For each decision, record: decision owner, approved option, rationale/threat addressed, evidence source, approval reference, date, and whether it affects code or deployment only. Unknown values remain **UNDECIDED**; do not use sample values in production configuration.

## 12. Implementation plan and exit gates

| Gate | Deliverable | Required evidence | Status |
|---|---|---|---|
| D0 | Architecture and trust-boundary review | Owner review of this document and related contracts | DESIGN DRAFT |
| D1 | Deployment decisions record | All decisions in §11 assigned and approved | BLOCKED |
| D2 | Installer/release verification prototype | Synthetic artifact fixtures; pre-install digest and signature verification tests | NOT STARTED |
| D3 | Receipt issuer protocol | Canonical payload, constrained signing API, uniqueness and sequence transaction tests | NOT STARTED |
| D4 | Immutable publication adapter | Read-after-write, access-control, tamper and outage tests | NOT STARTED |
| D5 | Runtime read-only adapter | Writer-only authorization, exact lookup, integrity and fail-closed tests | NOT STARTED |
| D6 | Monotonic state implementation | Atomic concurrency, restart, failover and rollback tests | NOT STARTED |
| D7 | Writer composition integration | Entry Point not loaded on every receipt/metadata failure; existing signer challenge remains | NOT STARTED |
| D8 | Consumer lifecycle integration | Independent Consumer snapshot, signature and physical DB identity tests | SEPARATE WORKSTREAM |
| D9 | Operational acceptance | Separately authorized real deployment evidence and review | NOT AUTHORIZED / NOT PROVEN |

No code implementation may choose production backends or roots until D1 is complete. Synthetic prototype work may proceed using ephemeral test-only keys, fake stores and temporary paths, clearly segregated from production settings.

## 13. Stop rules and non-goals

- Do not change `main`, merge PRs, retarget or modify PR #125/#126/#129/#130/#132, or create a PR as part of this design task.
- Do not run or rerun GitHub Actions.
- Do not select or provision a production installer, release root, receipt key, Writer trust root, Consumer trust root, HSM/keystore, cloud service or external registry without an approved deployment decision.
- Do not read, export, generate, rotate or use production private keys, credentials, secrets or secret stores.
- Do not install a Provider or change local Python environments.
- Do not access Gateway/Consumer processes, operational SQLite/WAL/SHM, `runtime_data`, REST/OAuth/TR, production capture or real orders.
- Do not claim wheel provenance from installed package metadata or infer production receipt authenticity from synthetic fixtures.
- Preserve all local worktrees, logs and evidence; no cleanup/reset/delete operation.
- Overall N2-E operational acceptance remains **NOT PROVEN** until D9 evidence is separately authorized, collected and reviewed.

## 14. Design conclusion

The safe integration pattern is a controlled pre-install verification and installation transaction followed by a constrained receipt issuer, immutable publication, and a Writer-only read path. Trust roots, deployment identity, anti-rollback state and Consumer acceptance remain independent of the Provider package and of each other.

The current repository supplies a synthetic-testable Writer receipt-verification path. It does not supply the real installer, issuer, protected key service, immutable store, deployment identity authority, read-only adapter or protected monotonic state. Those remain explicit owner decisions and implementation gates.


---

## 15. D1 owner decision addendum — recommended disposition (2026-11-29)

Status: **LOCAL/DESIGN DECISIONS RECORDED AS RECOMMENDATIONS; PRODUCTION DEPLOYMENT DECISIONS REMAIN UNAPPROVED**

Authority boundary:
- Existing owner-approved scope is `environment=local`, `Root=separate`, `approval=design`.
- This addendum resolves only design decisions that can be made without choosing/provisioning production services, keys, credentials, or operational access.
- It does not convert design approval into production approval.
- "Owner" below means the User in the existing two-party project operating model. No third-party project administrator or security team is assumed.
- No production backend, vendor, resource, key, root, endpoint, identity, or operational policy may be inferred from these recommendations.

### 15.1 Recommended decision register

| # | Decision | Recommendation | Recorded disposition | Status / boundary |
|---:|---|---|---|---|
| 1 | Execution platform | Keep the current project development and acceptance environment local on the existing Windows host. Treat any future production/service/container host as a separate deployment decision. | **LOCAL WINDOWS** for design and synthetic validation only. No production host selected. | LOCAL DESIGN DECIDED; PRODUCTION UNDECIDED |
| 2 | Installer ownership | In the two-party model, the User owns and manually initiates any future local installation. ChatGPT prepares/reviews code and evidence; it does not acquire machine or installer authority. A future unattended installer requires a separately identified, least-privilege deployment identity. | **USER-OPERATED LOCAL INSTALL** as the design model; no installer implementation or installation authorized by this record. | LOCAL DESIGN DECIDED; PRODUCTION PRINCIPAL UNDECIDED |
| 3 | Artifact source | For local validation, use an explicitly staged, immutable local Wheel file and verify filename, embedded METADATA/WHEEL/Entry Point and exact original-byte SHA-256 before any install. Do not equate GitHub source or installed package metadata with Wheel provenance. | **STAGED LOCAL ARTIFACT** for local synthetic evidence only. No production package registry selected. | LOCAL DESIGN DECIDED; PRODUCTION SOURCE UNDECIDED |
| 4 | Release provenance | Require a separately authenticated release/build statement and dependency-lock digest before a production install. For local tests, synthetic fixtures and recorded build SHA are sufficient only for the local test claim. | Keep release authority/root and production provenance format **UNDECIDED**. Do not invent a release-signing system. | PRODUCTION UNDECIDED |
| 5 | Receipt issuer | Preserve the existing constrained `ProviderInstallationReceiptIssuer.issue(payload)` interface. The issuer must derive or validate claims from installer evidence; it must not sign arbitrary caller assertions. Local tests may use an in-memory capture-only issuer with a clearly invalid placeholder signature. | **INTERFACE ACCEPTED FOR DESIGN**; no real issuer selected, provisioned or called. | DESIGN CONTRACT ONLY |
| 6 | Receipt key custody | Keep Receipt signing separate from release signing, Writer Manifest signing and registry snapshot signing. Private-key bytes must never enter the Provider, Writer, source repository, ordinary config or logs. Production custody boundary and product remain undecided. | **ROLE SEPARATION ACCEPTED**; no key or key service selected or accessed. | DESIGN PRINCIPLE DECIDED; PRODUCTION CUSTODY UNDECIDED |
| 7 | Receipt store | Preserve immutable receipt identity, append-only history, exact installation-ID lookup and read-after-write verification as requirements. Do not select S3 or another service merely because an adapter exists. | **REQUIREMENTS ACCEPTED**; no store selected, provisioned or accessed. | DESIGN REQUIREMENTS ONLY |
| 8 | Writer read-only adapter | Keep Writer capability read-only: exact receipt lookup only; no issue, publish, revoke, policy mutation or cross-deployment lookup. Fail closed on unavailable, stale or mismatched data. | **READ-ONLY CONTRACT ACCEPTED**; transport, workload authentication and adapter deployment remain undecided. | DESIGN CONTRACT ONLY |
| 9 | Deployment identity | Require deployment/environment/installation identifiers from an authority independent of the Provider artifact and mutable app configuration. Local synthetic tests may inject explicit non-secret test identifiers. | **INDEPENDENT IDENTITY PRINCIPLE ACCEPTED**; production identity authority and local host binding implementation not selected. | DESIGN PRINCIPLE DECIDED; PRODUCTION SOURCE UNDECIDED |
| 10 | Monotonic state | Require atomic per-issuer/deployment sequence acceptance and duplicate-receipt rejection for production. The approved local E1–E3 synthetic scope retains its in-memory fake; do not add a local JSON/SQLite substitute without a new approved requirement. | **LOCAL SYNTHETIC: IN-MEMORY ONLY**. Production CAS backend, durability and recovery are undecided. | LOCAL SCOPE DECIDED; PRODUCTION CAS UNDECIDED |
| 11 | Freshness / clock | Require UTC timezone-aware timestamps, explicit receipt lifetime, maximum age and bounded skew, plus a trusted time basis. Do not invent numerical production limits. | **TIME SEMANTICS ACCEPTED**; maximum age, lifetime, skew values and trusted production time source remain undecided. | DESIGN CONTRACT ONLY |
| 12 | Revocation | Require explicit higher-revision revocation, fail-closed behavior when revocation state is stale/unavailable, and an auditable recovery process. Do not define an unapproved propagation SLA. | **FAIL-CLOSED / AUDITABLE REVOCATION PRINCIPLE ACCEPTED**; SLA and deployment mechanism undecided. | DESIGN PRINCIPLE DECIDED; OPERATIONAL SLA UNDECIDED |
| 13 | Audit owner | The User is final evidence owner/reviewer in the two-party model. Evidence kept in GitHub must be sanitized and limited to identifiers, fingerprints, digests, version/SHA, dates and outcomes. | **USER AS EVIDENCE OWNER**; retention location, tamper-evidence product and retention duration not selected. | GOVERNANCE DECIDED; PRODUCTION RETENTION UNDECIDED |
| 14 | Consumer separation | Consumer trust must be independent from Writer and Provider trust. Keep a separate Consumer Root, separately authenticated Snapshot source/audience and independent anti-rollback decision path. A Writer challenge or Receipt is not a Consumer trust grant. | **SEPARATE CONSUMER ROOT REQUIRED**; no production Root, source or key selected. Local ephemeral test Root/fakes remain test-only. | DESIGN PRINCIPLE DECIDED; PRODUCTION E1 UNDECIDED |
| 15 | Recovery | Preserve immutable receipts and audit history. Failed deployment rollback must not lower accepted sequence/high-water marks or restore an older trust snapshot silently. Recovery requires an explicitly authorized higher-authority procedure. | **NO HISTORY REWRITE / NO SILENT ROLLBACK ACCEPTED**; production recovery operator, store and runbook remain undecided. | DESIGN PRINCIPLE DECIDED; PRODUCTION RECOVERY UNDECIDED |

### 15.2 Decisions explicitly not made

The following are not selected by this addendum:
- AWS KMS, S3, DynamoDB or any other production key, store, CAS or registry product.
- Windows service, container, cloud host or unattended production installer.
- Production release-signing root, Receipt signing key/root, Writer trust root or Consumer trust root.
- Production workload identities, IAM role names, policies or cross-account boundaries.
- Receipt lifetime, maximum snapshot age, clock-skew values, revocation propagation SLA or retention period.
- Production operational database path, process, access window or live observation authorization.

The existence of AWS adapters or successful synthetic/fake-client tests is not evidence that AWS is selected, configured, reachable, authorized or accepted.

### 15.3 Local acceptance versus operational acceptance

| Area | Local/design disposition | Operational/production disposition |
|---|---|---|
| E1 Consumer Root/Snapshot | Existing PR #135 synthetic evidence may be reused; test Root and Snapshot fakes remain isolated. | NOT PROVEN: no deployed independent Root/source or real signed operational Snapshot. |
| E2 revision anti-replay | Existing in-memory fake and tests are sufficient for the approved synthetic scope. | NOT PROVEN: no protected durable CAS, concurrency/restart/failover/restore evidence. |
| E3 Writer Provider/Receipt | Existing PR #132/#133/#144 evidence plus PR #148/#149/#150 synthetic evidence may be reused within each exact SHA and test scope. | NOT PROVEN: no controlled live install, valid deployed Receipt signature/publication, protected key custody or authenticated runtime provenance. |
| E4 Writer/Consumer database identity | Existing synthetic Windows open-handle implementation/tests may be reused; no operational DB access in local acceptance. | BLOCKED: requires E1–E3 deployment acceptance and a separate bounded read-only authorization before paired live handle observations. |

### 15.4 Recommended gate sequence

1. Treat the local design dispositions in §15.1 as recorded recommendations under the existing `local / separate Root / design` approval.
2. Reuse the existing local E1–E3 synthetic acceptance record; do not rerun tests solely to duplicate historical evidence. PR #150's exact-head 20-pass result is an additional Writer startup-composition proof only.
3. Keep all production selections in §15.2 **UNDECIDED** until the User separately approves the exact deployment boundary and resources.
4. Before any live Installer, signing, publication or runtime adapter work, obtain explicit scope approval naming the exact target, actions, resource classes and stop conditions.
5. Do not start E4. It remains gated on E1–E3 operational evidence and separate bounded read-only authorization.
6. The final operational acceptance decision remains with the User after evidence review; no design addendum or synthetic PASS automatically authorizes deployment.

### 15.5 Evidence provenance added for this decision review

- D1 architecture baseline: commit `bb11cf7e6048872ea0902f1d049ae3275e3b0b3d`.
- Existing local approval and bounded acceptance: PR #140 and `docs/n2e/local-e1-e3-minimal-acceptance-plan-v1.md` on `docs/n2e-local-e1-e3-acceptance-20261129-reconcile`.
- Existing four operational proof gates: `docs/n2e/four-operational-evidence-intake-v1.md`.
- Existing two-party operating model: `docs/n2e/two-party-local-project-operating-model-v1.md`.
- Writer startup composition local verification: PR #150 exact HEAD `70d70db4559d9c67673e8ca266f9d6f7754bdccd`, focused tests **20 passed in 0.65s**, with the Provider import path explicitly confirmed under the N2E-STARTUP-VERIFY worktree.

No production deployment, key access, Credential Manager access, AWS request, Writer/Consumer process action, operational DB/WAL/SHM access, REST/OAuth/TR, Market Capture, Collector/Scheduler, account/order action or GitHub Actions execution is included or authorized by this addendum.
