# Writer Manifest Trust Registry Deployment Contract v1

## Core boundary
The core `ManifestTrustRegistry` remains a read-only protocol. It receives no private key material and does not decide its own trust root.

## Authenticated snapshot
A deployment adapter must deliver a snapshot containing:
- monotonic registry revision;
- issued_at and expires_at UTC timestamps;
- issuer/deployment identity;
- authenticated integrity proof verifiable against a root provisioned independently of the snapshot;
- key records with key_id, algorithm, raw public key, status, not_before, not_after, provenance/approver, and optional predecessor/successor references.

## Validation
Reject:
- unauthenticated or malformed snapshot;
- unknown issuer;
- stale/future snapshot;
- revision rollback;
- duplicate key IDs;
- invalid public-key length or unsupported algorithm;
- ACTIVE key outside validity;
- revoked or inactive key;
- incomplete provenance;
- registry outage or failed integrity proof.

## Deployment integration
The application receives a typed adapter/factory through an explicit deployment composition root. The trust root must come from a separate protected deployment control, not from the same mutable file or API response being verified.

No trust anchor may be sourced implicitly from command line, environment variables, repository configuration, or ordinary mutable config files. No development fallback may activate silently. The standalone script continues to fail closed without an explicitly supplied trust registry.

## Operational policy decisions required
Before a real adapter is implemented, the operator/security owner must select:
- trust source/product and availability zone;
- authentication and integrity-proof model;
- root custody and rotation model;
- refresh cadence and maximum stale age;
- anti-rollback persistence and recovery;
- urgent revocation propagation objective;
- accountable approvers and audit retention.

## Status
Design contract only. No real trust source has been selected, connected, or provisioned.
