# N2-E D1 Deployment Decisions Register v1

Status: **D1 BLOCKED — deployment decisions are not approved**  
Date: 2026-11-27  
Branch: `docs/n2e-d1-deployment-decisions-20261127`  
Design parent: `bb11cf7e6048872ea0902f1d049ae3275e3b0b3d`  
Scope: Decision record only. No production deployment choices, credentials, keys, endpoints, or operational configuration are created here.

## 1. Project authority and decision rule

This project has exactly two project-level authorities:

1. **ChatGPT — Project Lead:** responsible for investigation, technical assessment, architecture, implementation proposals, validation, risk identification, prioritization and execution within the approved scope.
2. **User — Final Decision Authority:** sole final approver for project direction, material policy/deployment choices, production authorization, and acceptance of project-level risk.

There are no assumed department heads, external project owners, platform owners, security officers or other internal approvers in this project. Role names below identify the subject-matter decision area, not additional people or approval authorities. External vendors or service providers may supply evidence or operate a component, but do not acquire project decision authority.

ChatGPT may make and record technical recommendations as Project Lead. A recommendation does not become a project decision until the User approves it. ChatGPT must not represent an external vendor's documentation, technical availability, repository state or its own recommendation as User approval.

This register converts the Installer/Receipt deployment architecture into a two-authority decision process. It is not an implementation plan that presumes a particular platform or vendor.

**No deployment option is approved by this document.** Every deployment decision remains `BLOCKED / UNDECIDED` until ChatGPT has assessed and recommended a specific option, the User has explicitly approved it, and the approval is recorded with its rationale and evidence reference. If any of these elements is missing, the entry remains blocked.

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
- Technical recommendation (ChatGPT / Project Lead):
- Final decision (User / Final Decision Authority):
- User approval reference and date:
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

All rows below are currently **BLOCKED / UNDECIDED**. ChatGPT is responsible for the technical assessment and recommendation for every row; the User is the sole final approver.

| ID | Decision area | Technical lead | Final approver | Information required for decision | Current status |
|---|---|---|---|---|
| D1-01 | Deployment execution platform and isolation boundary | ChatGPT | User | Windows service, managed host, container or other approved boundary; process identity, isolation, patching and lifecycle | BLOCKED |
| D1-02 | Installer ownership and release authority | ChatGPT | User | Authorized installer principal, code approval, versioning, signing, separation of duties and update authority | BLOCKED |
| D1-03 | Artifact source and immutability | ChatGPT | User | Exact source class, source authentication, immutable artifact/version addressing, retention and mirror policy | BLOCKED |
| D1-04 | Release provenance format and root | ChatGPT | User | Signed metadata/provenance format, trusted issuer, independent public root, validity and revocation process | BLOCKED |
| D1-05 | Dependency lock and environment identity | ChatGPT | User | Lock format, digest input bytes, dependency closure, platform markers, resolver prohibition and reproducibility requirements | BLOCKED |
| D1-06 | Pre-install staging and TOCTOU protection | ChatGPT | User | Download/staging boundary, digest-before-install method, file immutability/re-hash, quarantine and cleanup evidence | BLOCKED |
| D1-07 | Receipt issuer authority and signing boundary | ChatGPT | User | Issuer identity, claims policy, signing API, signer authorization and separation from Provider/Writer keys | BLOCKED |
| D1-08 | Receipt signing key custody | ChatGPT | User | Protected key boundary, access approval, non-exportability, audit, backup/recovery, rotation and revocation | BLOCKED |
| D1-09 | Receipt store and immutability semantics | ChatGPT | User | Append-only or equivalent guarantee, atomic write, read-after-write, durability, retention, backup and deletion controls | BLOCKED |
| D1-10 | Writer read-only Receipt adapter | ChatGPT | User | Workload identity, per-deployment authorization, transport integrity, exact lookup, bounded response and outage behavior | BLOCKED |
| D1-11 | Deployment/environment/installation identity source | ChatGPT | User | Authoritative issuer for each ID, lifecycle, uniqueness, tamper resistance and binding to actual runtime | BLOCKED |
| D1-12 | Receipt sequence and anti-rollback state | ChatGPT | User | Atomic compare-and-set, unique receipt ID enforcement, durable high-water mark, concurrency, failover, restore and recovery authority | BLOCKED |
| D1-13 | Time, validity and freshness policy | ChatGPT | User | Trusted time source, receipt lifetime, maximum age, not-before semantics and clock-skew bound | BLOCKED |
| D1-14 | Receipt trust-root publication and rotation | ChatGPT | User | Out-of-band Writer root provisioning, authenticated key status, bounded overlap, revocation and emergency update | BLOCKED |
| D1-15 | Writer Manifest trust registry source | ChatGPT | User | Independently authenticated registry snapshot source/root/audience/revision/state and read-only adapter | BLOCKED |
| D1-16 | Consumer trust authority and source | ChatGPT | User | Independent Consumer root, audience, snapshot source, anti-rollback/freshness and revocation; no Writer trust inheritance | BLOCKED |
| D1-17 | Audit evidence ownership and retention | ChatGPT | User | Required evidence set, tamper-evidence, access, retention, review cadence and export process | BLOCKED |
| D1-18 | Incident response and revocation SLA | ChatGPT | User | Detection, emergency denial, propagation target, offline behavior, recovery and post-incident review | BLOCKED |
| D1-19 | Rollback and recovery procedure | ChatGPT | User | Failed installation rollback, replacement receipt, preservation of history and monotonic state; approvals | BLOCKED |
| D1-20 | Acceptance authority and operational authorization | ChatGPT | User | Who may authorize bounded deployment evidence collection and who approves each acceptance gate | BLOCKED |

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
- ChatGPT's technical recommendation and the User's explicit approval of the platform architecture and threat model.
- ChatGPT's recommendation for the installer principal and exact installer release identity, followed by the User's explicit approval.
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
- ChatGPT's recommended evidence collection and immutable audit reference scheme, explicitly approved by the User.
- Revocation propagation and offline fail-closed policy.
- Recovery procedure that does not lower sequence/revision high-water marks or erase history.
- Written bounded authorization defining exact systems, time window, observers and allowed read-only operations.
- The User's explicit acceptance decision and the recorded technical review performed by ChatGPT.

## 7. Decision workflow

1. ChatGPT assesses each D1 item and records a bounded technical recommendation with alternatives, risks and evidence.
2. ChatGPT reports only decisions that require the User's final choice; unknown vendor or deployment facts remain explicitly unresolved.
3. The User approves, rejects or defers the recommendation. Silence, prior preferences, tool availability or a synthetic pass are not approval.
4. ChatGPT records the User's explicit decision, date and traceable approval reference. Until then the item remains BLOCKED.
5. ChatGPT maintains the decision history and updates only the affected record; rejected alternatives and prior revisions are preserved.
6. ChatGPT re-evaluates downstream gates when a decision changes.
7. Only after D1-01 through D1-14 have been recommended and explicitly approved by the User may the team proceed with a bounded Installer/Receipt integration plan. D1-15/16 remain separate trust workstreams; D1-17 through D1-20 are required for their corresponding operational acceptance.
8. Production provisioning or access still requires the User's separate explicit authorization. A D1 design approval alone is not permission to access live keys, credentials, processes or databases.

## 8. Current gate result

| Gate | Result | Reason |
|---|---|---|
| D0 architecture document | DESIGN WRITTEN | Architecture is documented; owner review/approval is not recorded here |
| D1 deployment decisions | **BLOCKED — TECHNICAL REVIEW COMPLETE / USER DECISION PENDING** | ChatGPT technical recommendations recorded for D1-01 through D1-20; User has not explicitly approved any deployment selection |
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
Technical recommendation: ChatGPT / Project Lead
Final decision authority: User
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

Until populated with ChatGPT's technical recommendation, the User's explicit final decision and a traceable evidence/approval reference, each item remains **BLOCKED / UNDECIDED**.


## 11. Project Lead technical recommendations — D1 review

Review basis: the existing Provider Installation Attestation Contract v1, Installer Receipt Issuance & Deployment Trust Architecture v1, Writer Trust Registry contract, Consumer Trust Lifecycle contract, current Writer verifier implementation, and the user's established repository safety constraints.

These are **ChatGPT's technical recommendations only**. They are not deployment selections or User approvals. Vendor/product names and live deployment values are intentionally omitted. Every D1 row remains **BLOCKED** until the User explicitly approves a recommendation and required evidence exists.

| ID | ChatGPT technical recommendation | Main reason / required proof | User decision |
|---|---|---|---|
| D1-01 | Keep the current Windows 11 environment as the first candidate for a bounded local prototype only. Separate the Installer process from Writer runtime with a dedicated least-privilege process identity and isolated staging/install directory. Do not choose a production hosting model yet. | Existing project environment is Windows 11, but no production service boundary, isolation design or operational owner evidence has been approved. | BLOCKED — User approval required |
| D1-02 | Use a versioned, reviewed Installer release with a narrowly scoped install identity. Separate artifact read, install, receipt signing request and receipt storage permissions. Do not use GitHub Actions as an installer by default. | Prevents one mutable workflow or runtime process from becoming the full supply-chain authority. | BLOCKED — User approval required |
| D1-03 | Require immutable, version-addressed wheel and lock artifacts from an explicitly approved source. No floating/latest package resolution in the install transaction. | The verifier requires exact pre-install bytes and source binding; the source itself remains unselected. | BLOCKED — User approval required |
| D1-04 | Separate release provenance from installation receipt issuance. Verify signed release metadata against an independently provisioned public root before install. Prefer a standardized provenance statement and signed artifact metadata, but do not choose a specific format/authority until reviewed. | A receipt cannot turn an unverified package into an approved release. | BLOCKED — User approval required |
| D1-05 | Use a fully pinned, platform-specific dependency lock. Define the digest over exact canonical lock bytes and bind platform/Python ABI and dependency closure. | Avoids a digest that ambiguously represents different environments. | BLOCKED — User approval required |
| D1-06 | Hash the exact staged wheel before install, then install from the same immutable staged object or re-hash immediately before use. Quarantine on any mismatch; no receipt. | Closes the verification-to-use substitution gap. | BLOCKED — User approval required |
| D1-07 | Use a dedicated Receipt issuer that accepts only structured, validated Installer evidence and policy-bound claims. Writer and Provider must not have receipt-issuance capability. | Prevents the runtime or Provider package from self-attesting its own installation. | BLOCKED — User approval required |
| D1-08 | Require a protected, non-exportable signing operation for the Receipt key. Keep it distinct from release, Writer Manifest and trust-snapshot signing roles. Do not generate or provision a production key during this D1 step. | Limits private-key exposure and prevents cross-role signing authority. | BLOCKED — User approval required |
| D1-09 | Require immutable/append-only receipt records, atomic publication and read-after-write verification. No Writer update/delete permission. | A signed receipt must remain retrievable as the exact issued statement. | BLOCKED — User approval required |
| D1-10 | Expose exact installation-ID lookup through an authenticated, deployment-scoped read-only adapter. No ambient credential fallback, list-all endpoint or Writer mutation endpoint. | Minimizes runtime authority and cross-deployment receipt disclosure. | BLOCKED — User approval required |
| D1-11 | Obtain deployment, environment and installation IDs from a deployment-controlled source outside the Provider package. Bind each ID to a unique lifecycle and installed target. | Package metadata or Provider-supplied values cannot be the identity trust root. | BLOCKED — User approval required |
| D1-12 | Use a durable transactional sequence allocator and atomic compare-and-set acceptance, keyed by issuer/deployment. Protect receipt-ID uniqueness and recovery from stale backups. | An in-memory check followed by a separate write is not sufficient anti-replay control. | BLOCKED — User approval required |
| D1-13 | Define timezone-aware UTC issuance/not-before/expiry plus a maximum receipt age, bounded clock skew and trusted time source. Reject stale/future/expired data; never extend validity on outage. | Makes freshness behavior deterministic and fail-closed. Actual numeric limits remain for approval. | BLOCKED — User approval required |
| D1-14 | Provision the Receipt verification root independently from application code and Provider package. Publish authenticated key status, validity and revocation; successor keys must be trusted before bounded overlap/cutover. | Receipt signatures are only meaningful when their verification root has independent integrity. | BLOCKED — User approval required |
| D1-15 | Keep the Writer Manifest trust registry separate from the Receipt trust root. Writer receives read-only, audience-bound signed snapshots and protected revision anti-rollback state. | Receipt authenticity and Manifest signer authorization are different trust questions. | BLOCKED — User approval required |
| D1-16 | Keep Consumer trust authority and snapshot independent from Writer. Consumer alone decides Manifest acceptance after its trust lifecycle, payload validation and physical SQLite identity checks. | Writer challenge/receipt success must never mint Consumer trust. | BLOCKED — User approval required |
| D1-17 | Preserve a minimal tamper-evident evidence record for each install and receipt state transition: artifact/lock digests, source, build identity, installer identity, policy revision, deployment IDs, receipt ID/sequence/key ID and outcome. Never log secrets or key handles. | Enables later offline review without exposing signing authority. Retention/access duration remains undecided. | BLOCKED — User approval required |
| D1-18 | Define revocation as a signed higher-revision state update with a measurable propagation target. Offline/stale trust data fails closed after a bounded freshness period. Include emergency deny and recovery evidence. | Prevents indefinite acceptance of a compromised issuer or stale trust snapshot. | BLOCKED — User approval required |
| D1-19 | Roll back failed installation by restoring the previous known-good deployment artifact, but never delete issued receipt/audit history or decrease sequence/revision high-water marks. Replacement uses a new installation ID and higher sequence. | Runtime rollback must not become trust-state rollback. | BLOCKED — User approval required |
| D1-20 | Require the User's explicit bounded authorization before any production key, credential, running process, operational database or production capture is touched. ChatGPT performs the technical evidence review and reports the result; the User makes the final acceptance decision. | Keeps the two-person project authority explicit and separates design approval from operational permission. | BLOCKED — User approval required |

### 11.1 Mandatory engineering invariants recommended for acceptance

The following are recommended as non-negotiable implementation invariants, not vendor choices:

1. No Provider import/load or factory invocation before signed receipt authentication, deployment binding and installed Entry Point metadata validation.
2. No receipt issuance before pre-install wheel digest, release authorization, lock digest and post-install checks all pass.
3. No Writer-side receipt write/issue/revoke/delete capability.
4. No receipt sequence acceptance without one atomic, durable compare-and-set operation.
5. No Consumer trust inheritance from Writer, Installer, Receipt issuer or Provider.
6. Every negative test must prove that the protected Provider factory was not called and no Writer collection/credential/SQLite/HTTP side effect started.
7. Missing, unavailable, stale, revoked, ambiguous or mismatched trust input fails closed.
8. Production private keys are never exported to application files, environment variables, ordinary configuration, logs or Provider package.

### 11.2 D1 technical conclusion

ChatGPT recommends proceeding with **a Windows-local, test-only Installer prototype** as the smallest next engineering step, after the User explicitly approves that limited scope. This recommendation does not select the production deployment platform, installer authority, package source, signing service, receipt store, key custody provider or production identity source.

The current D1 review therefore produces technical recommendations for all 20 items, but **zero approved deployment decisions**. All 20 items and the D1 gate remain **BLOCKED / UNDECIDED** pending explicit User approval and evidence.

No production Installer, key, Receipt, trust adapter or operational integration is authorized by this recommendation.
