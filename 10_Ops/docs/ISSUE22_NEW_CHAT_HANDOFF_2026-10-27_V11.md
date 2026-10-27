# AI-Kiwoom-Gateway Issue #22 — New Chat Handoff V11
Date: 2026-10-27 KST
Repository: cje2142/AI-Kiwoom-Gateway
Issue: #22 — Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ
Issue status: OPEN
Recovery: NOT_DECLARED_OPERATOR_REVIEW_REQUIRED

V11 supersedes the next local action from V10 by consolidating the approved isolated dependency correction and bounded two-row normalization retest into one local PowerShell script. The script has been saved and statically reviewed through GitHub readback; it has NOT been executed locally in this session. User should download the exact file, run it once, and provide the complete console output.

## 1. Read first
1. [Handoff V9 — timezone failure confirmed](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V9.md)
2. [Handoff V10 — operator timezone probe and install approval gate](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V10.md)
3. [Issue #22 current record](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
4. [Consolidated install + two-row retest script](../scripts/Issue22-Tzdata-RepairAndKa90005-Retest-2026-10-27.ps1)
5. [Pinned pyproject.toml](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/cc4d749c024caf7a659a876cbb8f28470c81b33b/pyproject.toml)
6. [Pinned ka90005 normalizer](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/cc4d749c024caf7a659a876cbb8f28470c81b33b/04_Core/src/ai_kiwoom_gateway/normalizer/ka90005.py)

## 2. Confirmed diagnosis to date

Pinned source commit: `cc4d749c024caf7a659a876cbb8f28470c81b33b`.

Operator's selected Python:
- Executable: `C:\Users\CJE\AppData\Local\Programs\Python\Python312\python.exe`
- Version: `3.12.10`
- `tzdata` module: unavailable; distribution not installed.
- `zoneinfo.TZPATH` entries: 0.
- `ZoneInfo("Asia/Seoul")`: FAIL with `ZoneInfoNotFoundError>ModuleNotFoundError`.

The exact approved DB's only two target `ka90005` rows both had payload integrity PASS and supported endpoint-specific market codes (`P00101`, `P10102`), but normalization failed with:
`MarketCaptureIngestionError>ZoneInfoNotFoundError>ModuleNotFoundError`.

The root `pyproject.toml` declares `tzdata; platform_system == 'Windows'`. Current best-supported diagnosis: timezone data dependency is missing from the interpreter previously used, preventing the ka90005 normalizer from resolving `Asia/Seoul`. This does not by itself explain snapshot HTTP 404 or establish end-to-end recovery.

## 3. Consolidated local script

Script:
[Issue22-Tzdata-RepairAndKa90005-Retest-2026-10-27.ps1](../scripts/Issue22-Tzdata-RepairAndKa90005-Retest-2026-10-27.ps1)

Latest script content commit:
`6640a8acf800277c2d8655a9fb03814ae1db49ee`.

Static-review checklist from GitHub readback:
- Uses the exact Python 3.12.10 executable reported by the probe and stops if its version changes.
- Revalidates the fixed DB path, size 196,608 bytes, last-write UTC `2026-10-26T00:49:58.0890270Z`, and the separate source checkout's exact HEAD and clean status.
- Creates a new GUID-named run directory under `D:\chatgpr\Issue22-Tzdata-Verification-<runid>` with its own `venv`; it does not mutate the system Python, existing venvs or source checkout.
- Uses the new venv's pip with `--no-deps --only-binary=:all: tzdata`; no project install or unrelated dependency upgrade. Package download requires network. The install output is not echoed raw to avoid exposing private package-index details.
- Verifies `tzdata` and `ZoneInfo("Asia/Seoul")` using the venv interpreter before any DB connection.
- Rechecks the exact DB metadata and source pin again immediately before DB access.
- Uses a transient Python worker under `%TEMP%`; the worker is deleted in `finally`. The unique venv and sanitized run reports remain for evidence.
- Retests only the two rows with `source_endpoint='ka90005'`, URI `mode=ro`, and `PRAGMA query_only=ON`.
- Rechecks payload integrity and invokes only the pinned pure normalizer. Output/report contains row sequence, allowed market code or redaction marker, integrity/normalization status, event counts, source_time-quality counts, exception class chain and controlled reason code. It does not emit raw payloads, payload hashes or capture/request IDs.
- Records a sanitized timezone probe JSON, sanitized two-row retest JSON and console transcript under the new run directory.
- No Provider/Production/OAuth request, Consumer/Poller action, cursor/checkpoint change, config write, DB write/copy, GitHub Actions use, or main/PR operation.

Note: this script will perform a package download/install to a new venv. That isolated action is the bounded step requested by the operator. It is not a global/system Python install. If package installation fails, the script stops without touching the DB.

## 4. Single local command

Save the GitHub script to:
`%USERPROFILE%\Downloads\Issue22-Tzdata-RepairAndKa90005-Retest-2026-10-27.ps1`

Run once:
```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\Downloads\Issue22-Tzdata-RepairAndKa90005-Retest-2026-10-27.ps1"
```

Please send the full console output. Key checkpoints:
- `VENV_CREATION=PASS`
- `TZDATA_INSTALL=PASS` and `TZDATA_PROBE_STATUS=PASS`
- `PRE_DB_METADATA_AND_SOURCE_PIN_RECHECK=PASS`
- `AUDIT_STATUS=TWO_ROW_RETEST_COMPLETE`
- payload integrity / normalization totals and two sanitized row lines
- `TEMP_WORKER_CLEANUP=REMOVED`
- `EXIT_CODE=0` means the bounded retest completed with both rows integrity/normalization passing, NOT that freshness or Consumer recovery passed.

If the command exits early or returns non-zero, preserve the run folder and all outputs. Do not rerun automatically and do not install packages globally. The venv/report folder is intentionally left intact for evidence; only the transient Python worker is removed.

## 5. Current evidence gates

Before this retest:
- initial Raw DB audit exited 12: payload integrity 6/6 pass, normalization 4/6 pass, two ka90005 failures;
- four emitted market events had source_time_quality=MISSING and quality gate action DEGRADED;
- all six recorded received_at ages were roughly 88,482 seconds (~24.6 hours), failing the 300-second reference;
- manifest NOT_FOUND;
- decision eligibility BLOCKED;
- Consumer HTTP 404 root cause and integrated recovery NOT PROVEN.

A successful ka90005 normalization retest would only prove that the two persisted rows normalize under a venv containing declared timezone data. It would not make old data fresh, clear P1/P2, prove current provider source time, resolve the cadence/freshness conflict, explain historical `events_rejected=198`, or prove the Consumer endpoints recover. Those remain separate gates and require separate authorized evidence.

Issue #22 stays OPEN; recovery remains `NOT_DECLARED_OPERATOR_REVIEW_REQUIRED`. No GitHub Actions, main update, PR merge/retarget, provider/production/OAuth request, Consumer/Poller action, DB write/copy, cursor/checkpoint mutation, global package install, or source change has occurred.
