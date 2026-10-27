# AI-Kiwoom-Gateway Issue #22 — New Chat Handoff V13
Date: 2026-10-27 KST
Repository: cje2142/AI-Kiwoom-Gateway
Issue: #22 — Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ
Issue status: OPEN
Recovery: NOT_DECLARED_OPERATOR_REVIEW_REQUIRED

V13 supersedes the single local task instructions in V12 with the latest consolidated install/retest script after final static readback and a small diagnostic improvement for package-install failures. The plan is one local PowerShell invocation after downloading the script. The script is prepared in GitHub; no local execution or package install has occurred in this assistant session.

## 1. Read first
1. [Handoff V10 — confirmed local timezone dependency failure](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V10.md)
2. [Handoff V12 — consolidated isolated install and two-row retest](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V12.md)
3. [Issue #22 current record](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
4. [Final consolidated script](../scripts/Issue22-Tzdata-RepairAndKa90005-Retest-2026-10-27.ps1)
5. [Pinned pyproject.toml](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/cc4d749c024caf7a659a876cbb8f28470c81b33b/pyproject.toml)
6. [Pinned ka90005 normalizer](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/cc4d749c024caf7a659a876cbb8f28470c81b33b/04_Core/src/ai_kiwoom_gateway/normalizer/ka90005.py)

## 2. Confirmed findings
- Selected system Python is `C:\Users\CJE\AppData\Local\Programs\Python\Python312\python.exe`, Python 3.12.10.
- It has no `tzdata` package, zero ZoneInfo TZPATH entries, and cannot resolve `Asia/Seoul`.
- Pinned project manifest already declares `tzdata; platform_system == 'Windows'`.
- Both approved DB `ka90005` target rows use endpoint-appropriate market codes `P00101` and `P10102`, and payload integrity passes. The two normalizations failed due to `MarketCaptureIngestionError>ZoneInfoNotFoundError>ModuleNotFoundError`.
- The timezone-data absence is confirmed in that selected Python environment and is a direct local normalization blocker. It does not prove or explain the integrated Consumer HTTP 404 by itself.

## 3. Final consolidated script
[Issue22-Tzdata-RepairAndKa90005-Retest-2026-10-27.ps1](../scripts/Issue22-Tzdata-RepairAndKa90005-Retest-2026-10-27.ps1)

Latest script commit: `2f173b4845d4f825a738a9944efb60161c37f60f`.

The script was re-fetched from GitHub and the following static checks passed:
- no multiline Python source passed via `python -c`; a temporary worker .py file is used;
- exact observed Python path/version is checked before creating work;
- creates a new unique run folder and venv under `D:\chatgpr\Issue22-Tzdata-Verification-<runid>`;
- clears ambient `PYTHONPATH`, `PYTHONHOME`, and prevents user-site leakage during venv creation, package install, and the timezone probe; restores the original environment values in `finally`;
- installs only the declared `tzdata` package in the new venv using `pip install --no-deps --only-binary=:all: tzdata`; no global install, project install, dependency upgrade, or source change;
- if installation fails, prints an allowlisted failure class (package index availability, TLS/cert, index authorization, network/proxy, or unknown) and exit code without echoing raw pip logs/URLs/credentials;
- confirms `tzdata` availability and `ZoneInfo("Asia/Seoul")` success with that same venv interpreter before opening the DB;
- rechecks exact DB size (196,608 bytes), last-write UTC `2026-10-26T00:49:58.0890270Z`, source HEAD `cc4d749c024caf7a659a876cbb8f28470c81b33b`, and clean status immediately before DB access;
- queries only two rows with `source_endpoint='ka90005'` under URI `mode=ro` and `PRAGMA query_only=ON`;
- verifies the two payloads and reruns only the pinned pure normalizer;
- saves a sanitized timezone probe JSON, retest report JSON, and PowerShell transcript under the new run folder; no raw payloads/hashes/capture/request IDs are output;
- removes the temporary Python worker in `finally`; keeps the unique venv and results for evidence.

The script is a local work bundle, not proof of execution. It performs package download/network only for tzdata installation, plus local read-only DB access after timezone verification. No Provider/Production/OAuth, Consumer/Poller, cursor/checkpoint, configuration, main/PR, or GitHub Actions operation is present.

## 4. One local command
Download the script and save it to:
`%USERPROFILE%\Downloads\Issue22-Tzdata-RepairAndKa90005-Retest-2026-10-27.ps1`

Run once:
```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\Downloads\Issue22-Tzdata-RepairAndKa90005-Retest-2026-10-27.ps1"
```

Send the full console output. If it exits non-zero, do not rerun automatically; preserve its run folder, transcript, timezone probe JSON and retest JSON. The unique venv is intentionally retained; the temporary Python worker is deleted.

Key expected markers:
- `VENV_CREATION=PASS`
- `TZDATA_INSTALL=PASS`
- `TZDATA_PROBE_STATUS=PASS`
- `PRE_DB_METADATA_AND_SOURCE_PIN_RECHECK=PASS`
- `AUDIT_STATUS=TWO_ROW_RETEST_COMPLETE`
- payload integrity / normalization counts and two sanitized row lines
- `TEMP_WORKER_CLEANUP=REMOVED`
- `EXIT_CODE=0` only if both target rows pass payload integrity and normalization.

Exit 0 is a bounded local normalization result only. It does NOT prove freshness, source_time policy eligibility, Consumer snapshot availability, or integrated recovery.

## 5. Outstanding gates and constraints
- Historical audit: payload integrity 6/6, normalization 4/6, two ka90005 failures.
- Four other produced events remain source_time MISSING with quality action DEGRADED.
- All six historical captures are ~24.6 hours old and fail the 300-second freshness reference; manifest not found.
- Current decision eligibility: BLOCKED.
- Consumer HTTP 404 root cause/end-to-end recovery: NOT PROVEN.
- Issue #22 remains OPEN; recovery `NOT_DECLARED_OPERATOR_REVIEW_REQUIRED`.
- Do not run GitHub Actions; do not modify main or merge/retarget PR; no provider/production/OAuth request, Consumer/Poller lifecycle action, DB write/copy, cursor/checkpoint change, global package install, source modification or evidence cleanup.
