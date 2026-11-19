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

## Consumer Runner OAuth integration inspection — 2026-11-19

### Exact GitHub state observed
- PR #99 remains Draft / Open / Unmerged.
- Current PR #99 head branch: `integration/n2e-credential-provider-source-time-20261116`
- Current PR #99 HEAD observed via GitHub: `da68f2e752f1b4ca173c6b22e6b3aea07b3189f4`.
- This supersedes the earlier HEAD reference `65dad5089f36cd52e291b473532c49f1c6e317a7` for current-state discussions. The previously reported 65-test validation applies only to that earlier exact HEAD; it is NOT evidence that current HEAD `da68f...` passed the same suite.
- PR #99 currently reports 17 changed files. Do not assume the earlier seven-file inventory is current.

### Existing authentication components inspected on the PR #99 branch
- `config/secrets.py`: Environment and Windows Generic Credential Manager providers exist. Credential Manager targets remain `AI-Kiwoom-Gateway/KIWOOM_APP_KEY` and `AI-Kiwoom-Gateway/KIWOOM_APP_SECRET`; blob contract is UTF-8; no environment fallback.
- `validation/secret_provider_selection.py`: explicit provider factory exists; default is environment; Windows Credential Manager must be selected explicitly. Factory construction does not read credential values.
- `auth/kiwoom_issuer.py`: accepts base URL, token path, transport, secret provider and timeout; performs OAuth only when `issue_token()` is invoked.
- `auth/token_manager.py`: concurrency-safe in-memory token lifecycle; obtains/refreshes token only when `get_valid_token()` or `refresh()` is invoked.
- `transport/httpx_transport.py`: real HTTP request is issued only when `request()` is invoked.
- Typed REST auth configuration includes token path and refresh safety margin.

### Consumer Runner integration finding
- `09_Validation/tools/run_consumer_api.py` imports Consumer app/runtime, OpenAPI bridges, market-capture read-only bridge, and DB path resolution only.
- Its CLI currently has no REST auth configuration or secret-provider option.
- Its startup path constructs `ConsumerRuntime` and the existing OpenAPI/market-capture bridges; no Credential Manager provider, KiwoomTokenIssuer, TokenManager or OAuth startup/lazy wiring is present in this Runner.
- Therefore, existing auth modules are available for reuse but **automatic token acquisition is NOT integrated into Consumer Runner**.
- The Consumer Runner's absence of auth wiring does not invalidate the separately recorded 2026-11-17 bounded Writer OAuth and Shadow Consumer physical-DB handshake evidence below; those are different execution paths.

### Design boundary for next work
- Prefer lazy token acquisition on first explicitly configured REST operation over unconditional OAuth at Consumer startup, unless a concrete startup-auth requirement is separately approved. Both alternatives cause a provider network request when invoked; neither was executed in this inspection.
- Reuse existing SecretProvider, KiwoomTokenIssuer, TokenManager, RestConfig and HttpxRestTransport; do not create a parallel auth subsystem.
- Keep REST collectors/endpoints disabled unless separately authorized. Do not let Consumer startup trigger provider requests merely by constructing providers/managers.
- First implement/test only isolated Runner dependency wiring with fake SecretProvider/issuer/transport and assert zero network calls during default startup. Validate default behavior remains unchanged.
- No source files were changed and no tests, OAuth calls, credential reads, process restarts, DB operations or GitHub Actions were run in this inspection.

### Correctly separated operational evidence
- The 2026-11-17 checkpoint above records a successful bounded candidate Writer persistence run and candidate Shadow Consumer `database_identity_handshake_status=MATCH` against the same physical SQLite file at that time.
- This does not prove current 2026-11-19 live Consumer attachment or current end-to-end Provider Source-Time delivery.
- 2026-11-19 Ops Foundation READY is a separate live service-health observation; current live Consumer-to-operational-DB attachment remains the specifically listed read-only check in the 2026-11-19 Ops handoff.
- Provider Source-Time remains fail-closed / not proven for the previously examined REST endpoints. Do not substitute `received_at` or row-level HHmmss fields for authoritative Source-Time.

### Immediate next action
Perform read-only inspection of existing Consumer diagnostics and configured operational DB identity on the currently running Consumer only. If the current process does not expose sufficient identity evidence, stop and report the missing field. Do not restart Consumer, activate Poller/Market Capture, run Writer, or issue provider/API requests.
