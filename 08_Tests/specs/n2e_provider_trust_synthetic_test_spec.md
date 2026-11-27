# Synthetic Test Specification — Provider Trust Hardening

All tests must use ephemeral Ed25519 keys, fake Provider objects, monkeypatched Entry Point metadata, mocked transport/issuer/collector, temporary directories, and synthetic SQLite files. No production API, credentials, Gateway/Consumer process, operational DB/WAL/SHM, or runtime_data directory is permitted.

## Provider discovery
- zero candidates: error
- one approved candidate: factory invoked once
- two candidates: error before factory invocation
- entry point load raises: normalized Provider error
- loaded object is not callable: error
- factory raises: normalized Provider error
- returned Provider lacks get_manifest_signer: error

## Signer self-check
- valid signer and trusted matching public key: accepted
- 64-byte random signature: rejected by public-key verification
- signer exception: rejected
- wrong public key for key_id: rejected
- empty key_id: rejected
- unknown, inactive, expired, and revoked key: rejected
- unsupported algorithm or invalid public-key length: rejected
- challenge must be unpredictable per invocation and domain-separated

## Side-effect ordering
For every negative signer/Provider case, patch credential creation, HTTP transport construction, SQLiteStore.open, and collector construction with functions that raise AssertionError. Assert none is called.

## Output path matrix
Run in a temporary current working directory:
- db + manifest specified: both exact paths used and no default run directory created
- db only: explicit DB used; generated Manifest path under isolated default run directory
- manifest only: explicit Manifest used; generated DB path under isolated default run directory
- neither: both generated under isolated default run directory
- ensure path parent creation is limited to intended temporary paths
- ensure path collisions / existing-file policy is explicit and tested

## Test result recording
Record interpreter, dependency versions, exact pytest command, test count, skipped count, compile result, diff-check result, and whether each test used only synthetic resources. Existing PR #125 tests must not be claimed as rerun unless executed.
