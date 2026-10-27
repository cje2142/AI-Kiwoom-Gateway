# AI-Kiwoom-Gateway Issue #22 — New Chat Handoff V14
Date: 2026-10-27 KST
Repository: cje2142/AI-Kiwoom-Gateway
Issue: #22 — Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ
Issue status: OPEN
Recovery: NOT_DECLARED_OPERATOR_REVIEW_REQUIRED

V14 is the latest handoff for a new chat. It preserves V1–V13 and states the exact current work state, confirmed results, next single local task, safeguards and interpretation gates. Latest script content has been re-fetched from GitHub and statically checked. The script has not been executed locally in this assistant session.

## 1. Start here
1. [Latest handoff V13](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V13.md)
2. [Issue #22 record and progress notes](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
3. [Consolidated one-run PowerShell script](../scripts/Issue22-Tzdata-RepairAndKa90005-Retest-2026-10-27.ps1)
4. [Pinned pyproject.toml](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/cc4d749c024caf7a659a876cbb8f28470c81b33b/pyproject.toml)
5. [Pinned ka90005 normalizer](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/cc4d749c024caf7a659a876cbb8f28470c81b33b/04_Core/src/ai_kiwoom_gateway/normalizer/ka90005.py)

## 2. Project and task state
- Active record: Issue #22 in `cje2142/AI-Kiwoom-Gateway`; issue remains OPEN.
- Documentation branch used for this stepwise handoff: `docs/issue22-stepwise-plan-20261026`.
- Frozen/pinned application source for offline normalization review: `cc4d749c024caf7a659a876cbb8f28470c81b33b`.
- Latest isolated install + retest script commit: `2f173b4845d4f825a738a9944efb60161c37f60f`.
- GitHub content blob SHA verified by fetch: `0bc6434ffeda23965daf42b94954ca2d7bb581df`.
- Latest handoff before this one is V13; all prior V1–V13 remain preserved.
- No GitHub Actions have been used. No `main` changes or PR merge/retarget occurred. No local command from the current combined script has been run by the assistant.

## 3. Confirmed evidence and diagnosis
### Raw capture audit
The operator's one-time approved offline/read-only DB audit targeted six market rows:
- SQLite quick-check and schema passed.
- Payload integrity: 6 PASS / 0 FAIL.
- Normalization: 4 PASS / 2 FAIL.
- The two failures were the `ka90005` rows at store sequences 1 and 4.
- The four resulting events from `ka20001` and `ka10051` had `source_time_quality=MISSING` and quality gate action `DEGRADED`.
- All six observed `received_at` ages were around 88,482 seconds (~24.6 hours) when audited, failing the 300-second reference.
- Manifest was NOT_FOUND. Decision eligibility was BLOCKED; original audit process exit code was 12.

### ka90005 diagnosis
The first focused diagnostic had a multiline `python -c` quoting bug; it failed before analyzing data. A uniquely named v2 script was then run successfully:
- Source pin and source checkout clean checks passed.
- DB metadata matched the approved candidate.
- Both market request codes were endpoint-appropriate and allowlisted: `P00101` and `P10102`.
- Both payload integrity checks passed.
- Both normalizations failed with `MarketCaptureIngestionError>ZoneInfoNotFoundError>ModuleNotFoundError`.
- Temporary worker was removed. No network, DB write/copy, or Consumer/Poller action took place.

### Timezone dependency probe
The operator's read-only probe ran under:
- Python executable: `C:\Users\CJE\AppData\Local\Programs\Python\Python312\python.exe`
- Python version: `3.12.10`
- `TZDATA_MODULE_AVAILABLE=False`
- `TZDATA_DISTRIBUTION_VERSION=NOT_INSTALLED`
- `ZONEINFO_TZPATH_ENTRY_COUNT=0`
- `ASIA_SEOUL_ZONEINFO=FAIL`, chain `ZoneInfoNotFoundError>ModuleNotFoundError`.

Pinned `pyproject.toml` already declares `tzdata; platform_system == 'Windows'`. Pinned `ka90005.py` uses `ZoneInfo("Asia/Seoul")`. The local timezone-data deficiency is therefore confirmed as the blocker for the two persisted ka90005 normalizations. It is not proof of Consumer HTTP 404 root cause or integrated recovery.

## 4. Latest consolidated script — content and safety review
Script:
[Issue22-Tzdata-RepairAndKa90005-Retest-2026-10-27.ps1](../scripts/Issue22-Tzdata-RepairAndKa90005-Retest-2026-10-27.ps1)

The script's latest content was re-fetched from GitHub at the recorded commit. Static checks confirm:
- It uses the exact observed Python 3.12.10 path and stops on a version mismatch.
- It checks the exact approved DB path/size/last-write metadata and the separate source checkout's exact HEAD/clean status before setup and immediately before database access.
- It creates a new unique run folder and venv under `D:\chatgpr\Issue22-Tzdata-Verification-<runid>`; existing environments and source checkout are not modified.
- Ambient `PYTHONPATH`, `PYTHONHOME`, `PYTHONNOUSERSITE`, and `PIP_REQUIRE_VIRTUALENV` are saved/restored; Python path/home are cleared around venv creation/package installation/timezone probe.
- It installs only the `tzdata` wheel in the new venv with `--no-deps --only-binary=:all:`; no global install, project install, or unrelated dependency upgrades. Network is permitted only for this package download/install.
- If pip fails, the script prints a safe failure class (package index distribution availability, TLS/certificate, index authorization, network/proxy or unknown) without echoing raw pip output, URLs or credentials.
- It proves that the same new venv can import tzdata and resolve `ZoneInfo("Asia/Seoul")` before opening the DB.
- It rechecks DB metadata and source pin immediately before the read.
- It queries only `source_endpoint='ka90005'` using URI `mode=ro` and `PRAGMA query_only=ON`; exactly two rows are expected.
- It re-verifies payload integrity and invokes only the pinned pure normalizer.
- Sanitized timezone JSON, retest report JSON and a PowerShell transcript are written to the unique run directory. Raw payloads, payload hashes, capture/request IDs, credentials and secrets are not emitted. The transient Python worker is deleted in `finally`; the venv and run evidence folder are intentionally retained.
- No Provider/Production/OAuth calls, Consumer/Poller lifecycle actions, cursor/checkpoint/config mutation, DB writes/copies, source change, GitHub Actions, or `main`/PR operation are included.

The script was authored and statically checked, not run locally in this session. Its output should be reported as operator evidence, not assumed in advance.

## 5. One consolidated local task
Download the exact script from GitHub and save it to:
`%USERPROFILE%\Downloads\Issue22-Tzdata-RepairAndKa90005-Retest-2026-10-27.ps1`

Run once:
```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\Downloads\Issue22-Tzdata-RepairAndKa90005-Retest-2026-10-27.ps1"
```

Return the complete console output. Expected milestones:
- `VENV_CREATION=PASS`
- `TZDATA_INSTALL=PASS`
- `TZDATA_PROBE_STATUS=PASS` and `ASIA_SEOUL_ZONEINFO=PASS`
- `PRE_DB_METADATA_AND_SOURCE_PIN_RECHECK=PASS`
- `AUDIT_STATUS=TWO_ROW_RETEST_COMPLETE`
- `PAYLOAD_INTEGRITY_PASS=2`, `PAYLOAD_INTEGRITY_FAIL=0`
- ideally `NORMALIZATION_PASS=2`, `NORMALIZATION_FAIL=0`, and two sanitized row lines
- `TEMP_WORKER_CLEANUP=REMOVED`
- report/transcript paths and final `EXIT_CODE`.

If any step fails, do not rerun automatically. Preserve the unique run directory, transcript and JSON outputs. If installation fails, share the sanitized `TZDATA_INSTALL_FAILURE_CLASS` and exit code. Do not install globally, rerun the full DB audit, or start Consumer/Poller. Exit 0 only means both historical rows passed integrity and normalization under this new venv; it does not prove the historical data is fresh.

## 6. Work method and hard constraints
- Prefer GitHub-only documentation/design work for intermediate stages; consolidate unavoidable local work into one PowerShell invocation.
- Keep documentation artifacts on `docs/issue22-stepwise-plan-20261026`. Do not update `main`, merge/retarget a PR, or use GitHub Actions.
- Do not clean/reset/fetch/modify the canonical local checkout.
- Do not invoke Provider/Production/OAuth, start/stop Consumer/Poller, update cursor/checkpoint, change configuration, write/copy the DB, or clean prior evidence folders.
- Do not change P1–P10 policy. Missing/unverified `source_time` remains fail-closed; the 300-second freshness threshold is unchanged.
- Do not declare end-to-end recovery based solely on local normalization success.

## 7. Gate matrix
- Historical payload integrity: PASS 6/6.
- Historical normalization: 4/6; two ka90005 failures linked to missing timezone data.
- Current selected system Python timezone database: confirmed unavailable.
- Isolated tzdata install and two-row normalization retest: PREPARED; local execution pending.
- Four other emitted events: source_time MISSING / DEGRADED.
- Historical captures: stale versus 300-second reference.
- Manifest: NOT_FOUND.
- Consumer snapshot HTTP 404 root cause: NOT PROVEN.
- Integrated recovery: NOT PROVEN.
- Issue #22: OPEN.
- Recovery: `NOT_DECLARED_OPERATOR_REVIEW_REQUIRED`.
- Decision eligibility: BLOCKED.
