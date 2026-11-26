# N2-E Provider Trust and Challenge Implementation

## Base
- PR #128 HEAD: `5e4a6a96465e9a01b6452f03c049520d6be7a885`.
- Implementation branch is a child of PR #128; PR #128 remains Open/Draft.
- GitHub-only authoring. No local interpreter or isolated worktree was used in this session.

## Change
- Adds `provider_trust.py` with immutable Provider distribution allow-list (distribution name, exact version, installed entry-point module-content hash).
- Requires exactly one entry point in the approved Provider distribution and verifies the actual globally loaded Entry Point's owning distribution name/version match the allow-list.
- Adds immutable independently pinned Ed25519 public-key records with SHA-256 fingerprint self-consistency validation.
- Runs a fixed, domain-separated Ed25519 challenge through the actual Provider signer and verifies it against the independent pinned public key.
- Adds a controlled deployment policy module `ai_kiwoom_gateway_writer_trust_policy` for the approved Provider distribution record; the CLI does not accept package trust identity through command-line overrides or environment-variable overrides.
- Writer CLI requires an independently supplied raw 32-byte public-key file in `KEY_ID=PATH` form and completes Provider distribution and Challenge validation before `asyncio.run(run(...))`. Credential provider, HTTP transport, SQLite and collection setup are downstream of the trust gate.
- Adds synthetic tests for allow-list match, wrong name/version/hash, duplicate entry points, valid challenge, wrong-key signature with the correct 64-byte shape, unknown key ID, fingerprint mismatch, missing controlled deployment policy and missing public-key policy.

## Important limitation
The allow-listed digest hashes installed Python files under the Provider entry-point module. It is not the original wheel archive SHA-256 and is not signed publisher/build provenance. A separately controlled wheel intake/release record must bind the original approved wheel hash/provenance to the installed distribution. The current gate does not claim cryptographic wheel provenance attestation.

The deployment policy module and production Provider are intentionally not supplied or installed here. Until an approved policy record and public key are deployed, the production CLI fails closed. The immutable Writer build identity argument remains a separate release-binding item noted in PR #128.

## Verification
- Local pytest: NOT RUN.
- py_compile: NOT RUN.
- git diff --check: NOT RUN.
- Tests and exact offline commands are committed as evidence instructions; test status is NOT VERIFIED.
- Historical PR #125 (54 PASS / 1 SKIP) and PR #126 (7 PASS) are not rerun or reclassified by this change.

## Safety
No production key generated/imported/exported/installed. No Provider package installed. No credentials, secret stores, Gateway/Consumer processes, operational database, runtime_data, API, REST/OAuth/TR, capture, or Actions accessed.
Overall N2-E remains NOT PROVEN.
