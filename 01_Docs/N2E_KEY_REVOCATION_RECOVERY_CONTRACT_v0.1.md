# N2-E Key Revocation, Root Rotation, and Recovery Contract v0.1

Status: DESIGN PROPOSAL — NOT PRODUCTION APPROVED. No production root, recovery custodian, backend, identity, or key is selected.

## 1. Fail-closed lifecycle model
PENDING_PROVISION -> ACTIVE -> SUSPENDED -> ACTIVE (only after documented reinstatement) or REVOKED -> RETIRED.
REVOKED is irreversible for signing authorization. RETIRED stops new signing but retains public verification material for historical signatures. Key IDs and purpose are immutable and never reused.

## 2. Revocation semantics
- Immediately deny new signatures and new installations for a revoked key.
- Writer must not accept a newly presented Receipt signed after effective revocation.
- Existing receipts: default RECOMMENDATION is compromise-time semantics. If evidence proves key compromise at T, reject signatures issued at/after T; signatures before T may remain historically verifiable only if trusted timestamp/append-only evidence proves pre-T existence. Without reliable time evidence, block pending incident adjudication.
- For suspected compromise with unknown start time, suspend immediately and treat affected signatures as untrusted until scoped review.
- Revoking a trust root blocks all descendants not independently chained to another pinned root. No automatic trust through a replacement bundle.

## 3. Root rotation
- New root public fingerprint must be distributed via independently reviewed bootstrap, not solely by a bundle signed by the old root.
- Rotation statement requires old-root authorization AND new-root proof-of-possession. Recovery rotation additionally requires two distinct custodians/approvers (recommended minimum; owner approval needed).
- Monotonic bundle sequence never resets on root rotation; new root records prior root and sequence floor. Reject rollback, forks, repeated IDs and unsigned downgrade.
- During overlap, both roots may validate only explicitly scoped bundles; old root cannot issue new trust after overlap_until.
- Preserve historical public keys, root statements and bundles needed to verify retained artifacts.
- If old root is compromised/unavailable, do not self-authorize; use separately pre-pinned recovery quorum and audited out-of-band procedure.

## 4. Recovery scenarios
A. Routine signer rotation: publish successor, confirm fingerprint independently, activate successor, overlap, stop predecessor signing, retire predecessor.
B. Signer compromise: suspend immediately, quarantine releases/receipts in scope, determine compromise window, publish signed revocation, reissue new artifacts under new key and sequence; do not mutate historical evidence.
C. Root compromise: globally block trust updates, preserve last independently pinned bundle, invoke offline recovery quorum, bootstrap new root out-of-band, issue new chain with higher sequence floor.
D. Root loss without compromise: restore only from independently backed-up encrypted root material or rotate using pre-authorized recovery quorum; never recreate under same key_id.
E. Monotonic state rollback/loss/fork: set affected channel/target BLOCKED, compare independent append-only audit evidence and signed state checkpoints, reconcile with dual approval, advance sequence beyond highest proven value; if highest value cannot be proven, do not resume.
F. Receipt store outage/ambiguous write: keep transaction INDETERMINATE; exact read-after-write and byte comparison; never mint a second differing Receipt for same transaction.
G. Installation host compromise/ACL drift: isolate target, stop Provider loading, remeasure from trusted offline artifact, reinstall into a new immutable version root; do not repair in place and call it trusted.
H. Clock rollback: rely on signed time evidence and monotonic state; if validity cannot be established, block.

## 5. Separation of duties
- Root sign/recovery: two distinct custodians recommended.
- Release signer cannot administer root or Receipt key.
- Receipt issuer cannot authorize RAS.
- Writer verifier is verify-only.
- Administrators who change ACLs, identities, storage policies or trust bundle distribution are separately audited; runtime identity cannot administer its own trust.

## 6. Required recovery runbook gates
1. Declare incident ID and affected key/purpose/scope.
2. Freeze signing and installations for the scope.
3. Preserve bundles, signatures, RAS/IR, logs, monotonic checkpoints and host evidence.
4. Establish compromise interval and evidence confidence.
5. Approve rotation/revocation through independent authorization quorum.
6. Publish new trust data and verify via pinned bootstrap.
7. Revalidate monotonic sequence, host ACL and installed inventory.
8. Reissue where required, keeping original evidence immutable.
9. Resume only after independent verification and explicit owner approval.

`N2E_RECOVERY_CONTRACT: PROPOSAL_NOT_PRODUCTION_APPROVED`
