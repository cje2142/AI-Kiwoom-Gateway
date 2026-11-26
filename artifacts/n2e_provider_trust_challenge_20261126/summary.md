# N2-E Provider Trust and Challenge Implementation

## Base
- PR #128 HEAD: `5e4a6a96465e9a01b6452f03c049520d6be7a885`.
- PR #128 remains Open/Draft; this implementation is a separate child branch.

## Change
- Adds `provider_trust.py` with an immutable Provider distribution allow-list (name, exact version, installed entry-point package file hash).
- Requires exactly one Writer signer entry point in the approved distribution.
- Adds immutable independently pinned Ed25519 public-key records with SHA-256 fingerprint self-consistency validation.
- Executes a domain-separated fixed Ed25519 challenge using the Provider signer and verifies the signature with the independent pinned public key.
- Provides `load_trusted_manifest_signer()` as a fail-closed composition point. It must run before credentials, transport, SQLite, or collection setup.
- Adds synthetic tests for approved/mismatched name, version, hash, duplicate entry points, correct challenge, wrong-key 64-byte signature, unknown key ID and fingerprint mismatch.

## Important limitation
The installed module file digest is not a signed wheel provenance attestation. A separate approved wheelhouse process must bind the exact downloaded wheel SHA-256, publisher/build provenance and installed distribution to this release. The current PR #126 Writer CLI is not yet wired to the new loader and its approved allow-list configuration. That integration is a required next patch.

## Verification
This branch was authored through GitHub file APIs only. Local pytest, py_compile and git diff-check were NOT RUN here. Commands are recorded in `commands.txt`.

## Safety
No production key generated/imported/exported/installed. No Provider package installed. No credentials, secret stores, Gateway/Consumer processes, operational database, runtime_data, API, REST/OAuth/TR, capture, or Actions accessed.
Overall N2-E remains NOT PROVEN.
