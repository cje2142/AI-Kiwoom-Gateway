# N2-E minimal continuation checkpoint — 2026-11-17

## Objective
Continue the minimum-scope N2-E operational normalization work: validate an explicit Production credential path, then prove the PR #99 Writer and Consumer use the same physical SQLite database without disturbing the already-running Gateway.

## Scope and protected state
- Repository: `cje2142/AI-Kiwoom-Gateway`
- Local repo: `D:\\chatgpr\\AI-Kiwoom-Gateway`
- Do not change Main, merge/retarget PRs, run GitHub Actions, restart/re-login the Gateway, modify runtime configuration, or clean up branches/worktrees.
- Preserve the live SQLite DB and its WAL/SHM files.
- No real orders/trades. Keep `read_only=true`, `execution_enabled=false`, `orders_authorized=false`, localhost-only.
- Do not commit credentials, tokens, credential hashes, account identifiers, or token response bodies.

## Current GitHub state (read-only inspection)
- Main default branch; README and Ops operating rules inspected.
- PR #99: Draft / Open / Unmerged.
- PR #99 branch: `integration/n2e-credential-provider-source-time-20261116`
- PR #99 HEAD: `65dad5089f36cd52e291b473532c49f1c6e317a7`
- PR #99 base: `fix/n2e-source-time-fail-closed-20261116`
- Base SHA: `d7dcef3de6c8e41d2c6eee8c22107ceb61778f81`
- Exact HEAD offline validation previously reported: 65 focused tests passed; compile, diff-check and isolated clean-worktree checks passed.
- No Main, PR, branch, workflow, or runtime changes were made during this checkpoint.

## N2-E operational evidence

### Existing production DB / manifest (preserve)
- DB: `runtime_data/market_capture/market_raw.sqlite3`
- Existing manifest: `runtime_data/validation/market_snapshot_pr90_20261116_112917/manifest.json`
- Existing manifest status: `MARKET_SNAPSHOT_PRODUCTION_CAPTURE_PASS`, six captures, physical DB identity:
  - `identity_method=WINDOWS_VOLUME_SERIAL_FILE_INDEX`
  - `identity_key=1E8F739C:000100000005CE81`
- Existing PR #99 strict compatibility scan found 22 parsed manifests and zero compatible manifests for the stricter `MARKET_SNAPSHOT_RAW_PERSISTENCE_PASS` contract. Do not edit old manifests or claim compatibility.

### Previous Credential Manager Writer attempt
- One previously approved bounded Writer attempt failed during OAuth.
- It created a capture session marked `CRASHED` with `AuthError: capture failed before successful completion`, but did not add raw captures.
- DB read-only after attempt showed raw count and max sequence unchanged at six.
- This session row is a real DB mutation and must remain as evidence; do not claim Writer was mutation-free.
- Do not rerun Writer until credential-source correction is complete and renewed bounded authorization is given.

### Credential source diagnosis
- Windows Credential Manager targets exist:
  - `AI-Kiwoom-Gateway/KIWOOM_APP_KEY`
  - `AI-Kiwoom-Gateway/KIWOOM_APP_SECRET`
- Both values were successfully read through the candidate's Win32 Credential Manager provider.
- Profile mapping inspection found:
  - Profile A is local Kiwoom `realprofile` / `real`; its key pair matched Gateway's legacy Credential Manager pair.
  - Profile B is local `모의계좌` / `demo`; its key pair differed.
- Prior Production OAuth using Credential Manager pair returned detail code `8001`.
- A public library's credential fingerprint algorithm was tried as a diagnostic but is not proven to be the local Kiwoom desktop app's algorithm. Its mismatch is inconclusive; do not repeat fingerprint comparison.

### Portal / network checks (user-provided screenshots)
- REST API application status: `등록`; registered on 2026-09-23 10:21:49.
- Production key issuance screen: application date 2026-09-23; expiry 2027-09-23; download buttons disabled.
- Registered allowed IP: `121.150.129.155`.
- User checked current public IP; it also returned `121.150.129.155`.
- These prove registration/expiry/IP alignment as displayed, but not successful key-pair authentication.

### Direct terminal-input Production OAuth — PASS (2026-11-17)
User entered the Production App Key and App Secret locally using PowerShell `Read-Host -AsSecureString`. The test performed exactly one POST to:
`https://api.kiwoom.com/oauth2/token`
with `grant_type=client_credentials`, `appkey`, and `secretkey`.
Observed output:
- `HTTP_STATUS=200`
- `OAUTH_RESULT=PASS`
- `TOKEN_PRESENT=True`
- `TOKEN_TYPE_PRESENT=True`
- `EXPIRES_DT_PRESENT=True`
- `PYTHON_EXIT=0`
The script did not print the key, secret, or token. It removed the temporary environment variables and cleared BSTR buffers on exit. Token was not persisted.
Conclusion: the manually entered Production key pair is valid against the Production OAuth endpoint. The previous Credential Manager pair is the likely source of the 8001 discrepancy, but actual value equality/difference between manually entered and stored pair has not been established. Do not claim otherwise.

## Runtime process state (last independently recorded; not rechecked in this operation)
- Adapter PID 3512 on 127.0.0.1:18765
- Consumer PID 11412 on 127.0.0.1:18766
- Do not restart either.
- PR #99 candidate Shadow Consumer on 127.0.0.1:18767 was previously approved but not started.
- Runtime DB and WAL/SHM must remain intact.

## Next minimum executable step
1. Update the two existing Windows Credential Manager Generic Credential entries with the manually verified Production App Key and App Secret locally, using secure prompt input and never echoing values. Do not store them in Git, files, transcript, or logs. This changes local credentials and therefore must be performed by the user in PowerShell; provide a single safe script with preflight and read-back validation using a safe comparison against freshly entered credentials (no printing values or hashes).
2. After the credential entries are updated, perform one isolated OAuth-only check using the existing explicit `windows-credential-manager` provider (no DB and no Writer).
3. Only after OAuth succeeds, request bounded approval before rerunning Writer, because Writer initializes/opens the DB and creates a session row before authentication/capture.
4. After a successful unique manifest is produced, preflight and run the already-approved PR #99 candidate Shadow Consumer separately on 127.0.0.1:18767 with `--disable-openapi-bridges`, leaving current Gateway/Consumer untouched. Verify `database_identity_handshake_status` and physical DB identity match. Do not claim actual market event delivery from this test.
5. Keep Source-Time freshness and N3/N4/N5 gates distinct; current OAuth success does not prove those gates.

## Status
PARTIAL. Production OAuth using manually entered credentials is proven. Credential Manager correction/provider OAuth, production Writer persistence, PR #99 Shadow Consumer identity handshake, and live Writer–Consumer same-physical-DB operational proof remain incomplete.


## Credential Manager correction and provider OAuth — PASS (2026-11-17)
- User entered the already-verified Production App Key and App Secret locally using secure PowerShell prompts.
- Existing Windows Generic Credential targets were updated:
  - `AI-Kiwoom-Gateway/KIWOOM_APP_KEY`
  - `AI-Kiwoom-Gateway/KIWOOM_APP_SECRET`
- Win32 `CredReadW` read-back compared each stored UTF-8 blob against the corresponding secure prompt input in memory.
- Observed output: `CREDENTIAL_PAIR_MATCH=PASS`.
- No credential values or hashes were printed.
- PR #99 candidate `WindowsCredentialManagerSecretProvider` was then used explicitly for one isolated Production OAuth request (no DB, Writer, or Gateway process interaction).
- Observed output:
  - `HTTP_STATUS=200`
  - `OAUTH_RESULT=PASS`
  - `TOKEN_PRESENT=True`
  - `TOKEN_TYPE_PRESENT=True`
  - `EXPIRES_DT_PRESENT=True`
  - `PYTHON_EXIT=0`
- This proves the candidate's explicit Windows Credential Manager provider now authenticates against Production OAuth.
- No token was persisted; no DB, running Gateway process, PR status, or Main branch was changed.

## Updated immediate next step
- Credential source and candidate provider OAuth are now PASS.
- Next perform read-only DB/runtime preflight only: inspect DB file identity/path, current table counts/session state, and exact Writer CLI arguments/manifest destination without opening DB read-write or starting Writer.
- Do not run Writer until a separate explicit bounded approval is obtained, because Writer creates a session and initializes/opens the DB before capture success.
- Once approved, use a unique manifest directory and verify raw persistence plus manifest safety flags. Then run the already-approved candidate Shadow Consumer on 127.0.0.1:18767 with `--disable-openapi-bridges`, without restarting the current Gateway/Consumer.
- Same-physical-DB handshake remains unproven until that Shadow Consumer reports a matching physical identity.
