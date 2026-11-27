# N2-E D1 Deployment Decisions Register v1

Status: **D1 BLOCKED — deployment decisions are not approved**  
Date: 2026-11-27  
Branch: `docs/n2e-d1-deployment-decisions-20261127`  
Design parent: `bb11cf7e6048872ea0902f1d049ae3275e3b0b3d`  
Scope: Decision record only. No production deployment choices, credentials, keys, endpoints, or operational configuration are created here.

## 1. Purpose and decision rule

This register converts the Installer/Receipt deployment architecture into an owner-approved decision process. It is not an implementation plan that presumes a particular platform or vendor.

**No decision is approved by this document.** Every entry begins as `BLOCKED / UNDECIDED`. An entry may move to `APPROVED` only when the named decision owner records the selected option, rationale, evidence, approval reference and date. If an owner or evidence is unknown, the entry remains blocked.

Values in examples, synthetic tests, earlier branches, local paths, GitHub repository settings or installed packages are not production decisions.

## 2. Decision status vocabulary

| Status | Meaning | Permitted downstream action |
|---|---|---|
| `BLOCKED / UNDECIDED` | No approved decision and evidence is not supplied | No production implementation or provisioning |
| `PROPOSED` | Candidate option documented but not approved | Threat-model and owner review only |
| `APPROVED` | Authorized owner approved a specific option with evidence | Bounded implementation may begin for that decision |
| `REJECTED` | Candidate explicitly rejected | Must not be used |
| `SUPERSEDED` | Replaced by a later approved decision | Retain history; follow replacement |
| `NOT APPLICABLE` | Owner documented why this decision does not apply | Only if rationale and approver are recorded |

A decision is not `APPROVED` merely because an implementation is technically available, a plugin is connected, or a synthetic test passes.

## 3. Decision record template

Use this exact record for each decision:

- Decision ID:
- Status:
- Decision owner / approving authority:
- Selected option:
- Rejected alternatives:
- Rationale and threat addressed:
- Scope (development / test / staging / production):
- Evidence location and immutable reference:
- Approval / change-control reference:
- Approved date:
- Security review:
- Dependencies / impacted contracts:
- Revisit trigger / review date:

Do not include credentials, private-key bytes, secret handles, access tokens, or sensitive deployment values in this register. Reference a protected evidence record by opaque, non-secret ID where necessary.

## 4. D1 decision inventory

All rows below are currently **BLOCKED / UNDECIDED**.

| ID | Decision area | Required owner | Information required for decision | Current status |
|---|---|---|---|---|
| D1-01 | Deployment execution platform and isolation boundary | Deployment/platform owner | Windows service, managed host, container or other approved boundary; process identity, isolation, patching and lifecycle | BLOCKED |
| D1-02 | Installer ownership and release authority | Software supply-chain owner | Authorized installer principal, code approval, versioning, signing, separation of duties and update authority | BLOCKED |
| D1-03 | Artifact source and immutability | Package/release owner | Exact source class, source authentication, immutable artifact/version addressing, retention and mirror policy | BLOCKED |
| D1-04 | Release provenance format and root | Build/release security owner | Signed metadata/provenance format, trusted issuer, independent public root, validity and revocation process | BLOCKED |
| D1-05 | Dependency lock and environment identity | Build/platform owner | Lock format, digest input bytes, dependency closure, platform markers, resolver prohibition and reproducibility requirements | BLOCKED |
| D1-06 | Pre-install staging and TOCTOU protection | Installer owner | Download/staging boundary, digest-before-install method, file immutability/re-hash, quarantine and cleanup evidence | BLOCKED |
| D1-07 | Receipt issuer authority and signing boundary | Security/key-custody owner | Issuer identity, claims policy, signing API, signer authorization and separation from Provider/Writer keys | BLOCKED |
| D1-08 | Receipt signing key custody | Security/key-custody owner | Protected key boundary, access approval, non-exportability, audit, backup/recovery, rotation and revocation | BLOCKED |
| D1-09 | Receipt store and immutability semantics | Platform/data owner | Append-only or equivalent guarantee, atomic write, read-after-write, durability, retention, backup and deletion controls | BLOCKED |
| D1-10 | Writer read-only Receipt adapter | Writer deployment owner | Workload identity, per-deployment authorization, transport integrity, exact lookup, bounded response and outage behavior | BLOCKED |
| D1-11 | Deployment/environment/installation identity source | Deployment identity owner | Authoritative issuer for each ID, lifecycle, uniqueness, tamper resistance and binding to actual runtime | BLOCKED |
| D1-12 | Receipt sequence and anti-rollback state | State/security owner | Atomic compare-and-set, unique receipt ID enforcement, durable high-water mark, concurrency, failover, restore and recovery authority | BLOCKED |
| D1-13 | Time, validity and freshness policy | Security/policy owner | Trusted time source, receipt lifetime, maximum age, not-before semantics and clock-skew bound | BLOCKED |
| D1-14 | Receipt trust-root publication and rotation | Trust authority owner | Out-of-band Writer root provisioning, authenticated key status, bounded overlap, revocation and emergency update | BLOCKED |
| D1-15 | Writer Manifest trust registry source | Writer security owner | Independently authenticated registry snapshot source/root/audience/revision/state and read-only adapter | BLOCKED |
| D1-16 | Consumer trust authority and source | Consumer security owner | Independent Consumer root, audience, snapshot source, anti-rollback/freshness and revocation; no Writer trust inheritance | BLOCKED |
| D1-17 | Audit evidence ownership and retention | Audit/compliance owner | Required evidence set, tamper-evidence, access, retention, review cadence and export process | BLOCKED |
| D1-18 | Incident response and revocation SLA | Security operations owner | Detection, emergency denial, propagation target, offline behavior, recovery and post-incident review | BLOCKED |
| D1-19 | Rollback and recovery procedure | Release/platform/security owners | Failed installation rollback, replacement receipt, preservation of history and monotonic state; approvals | BLOCKED |
| D1-20 | Acceptance authority and operational authorization | N2-E system owner | Who may authorize bounded deployment evidence collection and who approves each acceptance gate | BLOCKED |

## 5. Non-negotiable constraints

These are project safety constraints, not unresolved vendor selections:

1. Release signing, Receipt signing, Writer Manifest signing and trust-snapshot signing are separate cryptographic roles. Do not reuse one private key across roles.
2. The Provider package must not declare its own trust roots, deployment identity, approved digest or monotonic state.
3. Wheel SHA-256 is measured over the exact artifact bytes before installation. Installed package metadata is not a substitute for wheel provenance.
4. Writer may only read Receipts through a read-only, deployment-authorized interface. Writer cannot issue, modify, revoke or delete Receipts.
5. Receipt acceptance requires authenticated identity/context, signature verification, freshness, anti-rollback and exact artifact/policy binding before Provider code is loaded.
6. Monotonic state must provide durable atomic acceptance external to mutable package/application files. No volatile production fallback.
7. Consumer independently authenticates its own trust snapshot and verifies the actual Manifest and physical database identity. Writer approval does not grant Consumer trust.
8. Missing, stale, ambiguous, revoked or unverifiable authority/state results in fail-closed behavior.
9. Synthetic test keys, local files, ephemeral stores and fake deployment IDs are test-only and must be unmistakably segregated from production.
10. No deployment choice can be inferred from existing local Windows environment, current repository host, connectors, previous tests or personal credential-store entries.

## 6. Required evidence by decision group

### D1-01 to D1-06 — platform, installer and artifact supply chain

Required before any production Installer integration:
- Platform architecture and threat model approved by platform/security owners.
- Installer principal and exact approved installer release identity.
- Artifact source authentication and immutable object/version reference.
- Release signing/provenance policy and independently provisioned verification root.
- Dependency lock digest definition including exact canonical bytes and platform-specific closure.
- Evidence that staging content cannot change between digest verification and installation.
- Install result evidence that exact package, version and Entry Point metadata match policy.

### D1-07 to D1-10 and D1-14 — Receipt authority, custody, store and Writer read path

Required before Writer can consume production Receipts:
- Receipt signer authority and claims authorization policy.
- Protected key-custody design with access-control and audit evidence; never private-key export.
- Immutable receipt storage, atomic publication and read-after-write proof.
- Writer workload authentication and exact deployment-scoped read-only authorization.
- Independently provisioned Writer receipt verification root and key lifecycle procedure.
- Negative tests proving unavailable/tampered/stale/revoked Receipt prevents EntryPoint.load() and factory invocation.

### D1-11 to D1-13 — identity, sequence and time

Required before production anti-replay acceptance:
- Independent deployment/environment/installation identity source.
- Durable uniqueness and atomic issuer/deployment sequence allocation.
- Durable runtime high-water mark and atomic compare-and-set acceptance.
- Concurrency, restart, failover, stale-backup restore and recovery evidence.
- Approved time source, receipt lifetime, max-age and clock-skew policy.

### D1-15 and D1-16 — Writer and Consumer trust separation

Required before signer lifecycle acceptance:
- Writer registry independently authenticated and audience-bound.
- Consumer registry independently authenticated with Consumer-specific audience and root.
- Explicit key status, activation/expiry, rotation overlap and revocation semantics.
- Inventory of every Consumer verification path; no accidental legacy production fallback.
- Evidence that Consumer does not rely on Writer challenge success or Provider Receipt as a trust grant.

### D1-17 to D1-20 — audit, incident handling and acceptance

Required before operational evidence collection:
- Evidence owner and immutable audit reference scheme.
- Revocation propagation and offline fail-closed policy.
- Recovery procedure that does not lower sequence/revision high-water marks or erase history.
- Written bounded authorization defining exact systems, time window, observers and allowed read-only operations.
- Named acceptance authority and independent review record.

## 7. Decision workflow

1. Assign an owner for each D1 ID; an unassigned item remains BLOCKED.
2. Owner supplies candidate options and threat-model rationale. No option is presumed preferred by this register.
3. Security and operational stakeholders review separation of duties, failure behavior and evidence availability.
4. Record an explicit approval/change-control reference and date.
5. Update only the relevant decision row and its full decision record. Preserve rejected alternatives and prior revisions.
6. Re-evaluate downstream gates when a decision changes.
7. Only after D1-01 through D1-14 are approved may the team propose a bounded Installer/Receipt integration implementation plan. D1-15/16 remain independent trust workstreams; D1-17 through D1-20 are required before their corresponding operational acceptance.
8. Production provisioning or access still requires separate explicit authorization; a D1 approval alone is not permission to access live keys, credentials, processes or databases.

## 8. Current gate result

| Gate | Result | Reason |
|---|---|---|
| D0 architecture document | DESIGN WRITTEN | Architecture is documented; owner review/approval is not recorded here |
| D1 deployment decisions | **BLOCKED** | No owner-approved selections or evidence supplied |
| D2 synthetic Installer prototype | BLOCKED pending scoped design review | May use test-only artifacts/keys only after a bounded prototype scope is separately recorded |
| D3 Receipt issuer prototype | BLOCKED pending issuer/key-interface decision | No issuer authority or claims boundary approved |
| D4 immutable Receipt publication | BLOCKED | No store semantics/backend selected |
| D5 Writer read-only adapter | BLOCKED | No workload identity/source/authorization decision |
| D6 protected monotonic state | BLOCKED | No durable state implementation or recovery semantics approved |
| D7 Writer deployment composition | BLOCKED | Depends on D1, D3-D6 and independent trust-root decision |
| D8 Consumer trust lifecycle | SEPARATE BLOCKED WORKSTREAM | Must retain independent Consumer authority and physical DB identity controls |
| D9 operational acceptance | **NOT AUTHORIZED / NOT PROVEN** | No production evidence collection authorization or evidence submitted |

No item is upgraded to `APPROVED` by this document.

## 9. Explicit exclusions

- No provider, cloud, HSM, key vault, OS credential store, database, package registry, workflow or network endpoint is selected.
- No actual key pair, certificate, token, credential, production configuration or environment variable is created or read.
- No Installer, Receipt issuer, trust adapter or anti-rollback backend is implemented by this document.
- No Gateway/Consumer process, operational SQLite/WAL/SHM, `runtime_data`, live API, production capture or real order is accessed.
- No GitHub Actions is run.
- No `main` change, PR creation/merge/update, branch deletion or local worktree cleanup is performed.
- Overall N2-E operational acceptance remains **NOT PROVEN**.

## 10. Decision owner completion record

Add one subsection per decision only after the responsible owner supplies evidence:

```text
### D1-XX — <decision title>
Status: APPROVED | REJECTED | BLOCKED
Decision owner:
Approving authority:
Selected option:
Alternatives considered:
Rationale / threat addressed:
Scope:
Evidence reference:
Approval/change-control reference:
Approved date:
Security review:
Dependencies:
Revisit trigger:
```

Until populated with an authenticated owner decision and evidence reference, each item remains **BLOCKED / UNDECIDED**.
